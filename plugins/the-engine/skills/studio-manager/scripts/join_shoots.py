#!/usr/bin/env python3
"""Join two or more shoots of ONE backup into one shoot folder (Nicole, Nov 23: "Joining two shoots into one,
and naming shoots after the backup: both needed for launch"; her "These are mini sessions. Keep them in one
folder.").

    python3 join_shoots.py "<backup>" --list                          this backup's shoots, by id
    python3 join_shoots.py "<backup>" --shoots s1 s2 [--name "Mini sessions"]
    python3 join_shoots.py "<backup>" --all [--name "Mini sessions"]  every shoot of the backup into one
    ...  --dry-run                                                     show the plan, touch nothing
    ...  --deep                                                        read every moved file in full afterwards

What it does: every photo and video clip of the chosen shoots goes into one folder, named for the joined shoot
the way their folders are named (the Studio File's pattern, dated by the earliest photo). The photos are numbered
left under the names they have (the camera's own, since version 12; two photos with one name never land on each
other: the later one gets "-2" before its ending). For a photographer who asked for shoot names in the chat they are
numbered on in shooting order across the whole joined shoot, each named <first word of the name>_<NNNN>_<the
camera's own name> (sort.prefix_for). A sidecar (.xmp)
travels with its photo under the same new stem. Photos and clips together become Photos and Videos inside the
folder, each numbered on its own; one kind only stays one flat folder.

The same promises as the sorter and the renamer, in code:

  - only the copy on their drive, never the card
  - the whole plan is checked before the first move: every source there, no two files landing on one name,
    nothing in the way (names are read from each folder's own listing, never a case-blind exists())
  - the log first: records/join-log.json holds every move, with each file's identity on the drive and its hash,
    before anything moves
  - moves are renames on the same drive only, never copy-and-delete; nothing is ever written over or deleted
  - every file goes first into a new folder nobody else has ("<the new name> (joining)"), so no file can land
    on another on the way; when all are in, the emptied shoot folders come down (only when truly empty; the
    computer's own hidden notes are set aside in the records, never deleted) and that folder takes its name
  - afterwards every moved file is proved the same file by its identity on the drive (inode, size, modified
    time), and read in full against its hash when identity cannot prove it. Nothing passes without one or the other
  - safe to run twice (the second run says "Already joined"); a run cut off at any point is finished by the next
    run of this script, of rename_shoot.py, or of the Name your shoots page's job, from the log
  - every record follows: index.json, groups.json, shoots.json (the joined-away shoots are kept under "joined"
    on the one that stays), names.json, the first-look picks and their small pictures, the editing queue's list
  - a post kit that points at photos in these shoots (kit_points.py) follows them (rename_shoot.tell_kits)

Not joined, and said so in plain words: shoots from two different backups (not built); a shoot that is in the
editing queue with a due date or already delivered, or that a post kit was made from (REFUSE_IF_IN_USE).

Exit codes: 0 joined (or already) · 1 stopped part way or problems (the log says how far; run again) ·
2 refused, nothing changed.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sort import safe_folder, prefix_for, sha256_of, say, Stems  # noqa: E402
from rename_shoot import on_disk, top, inside, same_text  # noqa: E402
import rename_shoot  # noqa: E402
load = rename_shoot.load     # T19 (v26 drive safety): a record that can't be read ends the run in plain words, never a crash
import studio_file  # noqa: E402
import record_file  # noqa: E402  (a record read as "there", "not there" or "can't be read"; saved whole, the version before kept)
import clips  # noqa: E402  (which files are video, the count in words, and the Photos and Videos folders)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

LOG = "join-log.json"
STAGING_TAIL = " (joining)"      # the folder the joined shoot is gathered in until it can take its name
ASIDE = "from-joined"            # in the records: the computer's own hidden notes found in an emptied shoot folder
MINI_NAME = "Mini sessions"      # her mock-up's name for a joined card nobody named
STUCK_AFTER = 2                  # a join or rename that has stopped this many times is not "run it again": the Assistant looks
REFUSE_IF_IN_USE = True          # a shoot with a due date, delivered, or with a post kit made from it is not joined
HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LOCK = HOME / "shoot-files.lock"  # one join (or one Name your shoots job) at a time on this computer
LOCK_HELD = "STUDIO_SHOOT_LOCK_HELD"   # set by the Name your shoots job for the scripts it runs: it holds the lock itself
WORK_LOCK = HOME / "shoot-files.work.lock"   # N13: held by such a script itself, for as long as IT lives (class held)
WORK_HELD = "STUDIO_SHOOT_WORK_LOCK_HELD"    # set by that script for anything it runs in turn

# Our words (drafts for Dustin and Nicole): what a refusal says. Plain, no paths.
WORDS = {
    "need_two": "Joining needs two or more shoots.",
    "no_shoot": "I can't find a shoot called {id} in that backup.",
    "not_sorted": "{name} has not been put in its folder yet, so it can't be joined.",
    "not_verified": "That backup is not fully checked yet, so nothing is joined.",
    "in_queue": ("{name} is in your editing queue with a due date. Take it out of your queue first, then join them."),
    "delivered": "{name} is marked as delivered, so it stays its own shoot. Nothing was joined.",
    "has_kit": "You already made a post kit from {name}, so it stays its own shoot. Nothing was joined.",
    "name_taken": "There is already a folder called {folder} next to these shoots. Pick another name for the joined shoot.",
    "extras": ("{folder} has things in it that I didn't put there ({names}). Move them out, or give the joined shoot "
               "another name, and I'll join them."),
    "two_same": "Two photos would get the same name ({name}), so nothing was joined.",
    "no_record": "I have no checked record for {name}, so nothing was joined.",
    "missing": "{name} is not where the backup's records say it is, so nothing was joined.",
    "busy": "I'm still working on some shoots' files. Try again when that's done.",      # (N10: a rename, a join, clips being turned upright, or shoots being put away)
    "second_copy": "A second copy of this backup is being made right now. Try this again when it's done.",
    "two_backups": "Those shoots came from two different backups. I can only join shoots from the same backup.",
    "too_long": ("The joined shoot's name would make a photo's place longer than {app} can open (260 characters, counting "
                 "the drive and every folder on the way). A shorter name fixes it."),
    "already": "Already joined: {name}. Nothing to do.",
    "left": "{folder} is still there because it has things in it that I didn't put there. Nothing in it was touched.",
    # T37 (v26 drive safety), drafts. Plain, no paths, no file names of ours (name_shoots.plain puts them on a page).
    "log_unreadable": ("I can't read my own notes about this backup's shoots being put in one folder, so nothing was "
                       "changed. Every photo is where it was. Tell the Assistant, and it will look at where the photos are."),
    "joining_there": ("A folder called {folder} is next to these shoots: an earlier join was cut off part way, and photos "
                      "may be waiting in it. Nothing was joined. Tell the Assistant, and it will look at where the photos are."),
    "from_before": ("(My notes about this backup's joins could not be read. The copy kept just before them matches where "
                    "the photos are, so I'm carrying on from that. The notes that could not be read are kept.)"),
    # D12, T36, T19 (v26 drive safety), drafts: the chat's own output, and a refusal a page may show
    "still": ("STILL NEEDS A LOOK after shoots were put in one folder ({name}): {n} could not be matched with the backup: "
              "{files}. Nothing was changed."),
    "saved_again": ("({n} had been saved again since the backup, by you or by an editing program: noted, not a problem. "
                    "What {it} holds is yours.)"),
    "refused": "The last rename of {old} ({new}) was not done, and nothing about it has changed. Ask for that rename again.",
    "not_saved": ("I couldn't save my notes on the photos' drive, so nothing was joined. The drive may be full or "
                  "unplugged. Check it, then try again."),
    "not_saved_midway": ("Joining these shoots stopped part way: I couldn't save my notes on the photos' drive. No photo was "
                         "deleted or written over. The drive may be full or unplugged. Check it, then try again, and I'll finish it."),
}


class Stop(Exception):
    """Refused before anything moved. str() is plain words for the photographer."""


def now():
    return datetime.now().isoformat(timespec="seconds")


def write_json(path, obj):
    """Whole or not at all: a scratch name of this program's own, then put in place."""
    path = Path(path)
    if path.name == LOG:
        # T37 (v26 drive safety): the join log keeps its version before beside it (join-log.prev.json), and a log
        # that is there and damaged has its bytes kept under another name before the new one goes in. The log's
        # own bytes are what they always were.
        record_file.write_whole(path, obj, prev=True, ensure_ascii=False)
        return
    if path.name == rename_shoot.LOG:       # T19: the same for the list of renames, with its own bytes
        record_file.write_whole(path, obj, prev=True)
        return
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()        # our own scratch copy, never the real file
        except OSError:
            pass
        raise


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------- the join log, read so that "can't be read" is never "no join"

# T37 (v26 drive safety). The join log is written BEFORE files move. Read with read_json, a log that could not be
# read came back as "no join was ever made": a half-done join was forgotten ("No join is waiting to be
# finished"), the next join was planned over it, the photos waiting in the gathering folder were called
# deleted, and the new log was saved over the old one. Now: a log that is there and can't be read stops the
# run in plain words, with the file kept. The version before (one write behind, by design) is used only when
# the drive agrees with it: see agrees().
_SAID_BEFORE = []


def others_gathering(session, studio=None):
    """The gathering folders next to these shoots that another backup's cut-off join is using, as a drive compares
    names (this_computer.name_key). Finished backups put their shoots side by side in one place, each with its own
    records in the hidden folder there, so a folder like that is often no business of this backup. Only looks; a log
    that can't be read names nothing."""
    out = set()
    try:
        from where import RECORDS
        rows = sorted((Path(session) / RECORDS).iterdir())
    except (OSError, ImportError):
        return out
    for rec in rows:
        if studio is not None and this_computer.same_place(rec, studio):
            continue
        if not on_disk(rec / LOG):
            continue
        state, log = record_file.look(rec / LOG, wait=0.3)
        for e in (log.get("joins") or []) if state == "ok" else []:
            if isinstance(e, dict) and not e.get("finished") and isinstance(e.get("staging"), str):
                out.add(this_computer.name_key(e["staging"]))
    return out


def agrees(session, log):
    """Does the drive look the way this version of the log says? Every gathering folder ("... (joining)") next
    to the shoots belongs to a join the log holds as unfinished, and every file of every unfinished join is at
    one of its three places (where it was, in the gathering folder, under its joined name) or noted as gone.
    Only looks; anything odd is False."""
    try:
        session = Path(session)
        joins = log.get("joins") or []
        waiting = {this_computer.name_key(e["staging"]) for e in joins if not e.get("finished")}    # (N15: as the drive may spell it)
        for n in os.listdir(session):
            if n.endswith(STAGING_TAIL) and this_computer.name_key(n) not in waiting and (session / n).is_dir():
                if this_computer.name_key(n) not in others_gathering(session):      # (another backup's own: nothing to do with this log)
                    return False
        for e in joins:
            if e.get("finished"):
                continue
            staging = Path(e["staging"])
            for m in e["moves"]:
                if m.get("gone"):
                    continue
                if not any(on_disk(p) for p in (session / m["from"], session / staging / inside(m["to"]), session / m["to"])):
                    return False
        return True
    except (OSError, KeyError, TypeError, AttributeError, ValueError):
        return False


def the_log(studio, session=None, look_only=False):
    """This backup's join log: a dict, or None when no join was ever made here. Raises Stop (plain words, nothing
    changed, the file kept) when the log is there and can't be read, or is gone while a version before is beside
    it, unless `session` is given and the version before agrees with the drive: then that is handed back, and
    said once. look_only (N11, a dry run): handed back and not put back as the log."""
    path = Path(studio) / LOG
    state, obj = record_file.look(path)
    if state == "ok":
        return obj
    pstate, pobj = record_file.look(record_file.prev_path(path), wait=0.3)
    if state == "missing" and pstate == "missing":
        return None
    if state == "busy":
        raise Stop(record_file.BUSY_WORDS)      # in use this instant (a PC): never the version before, never a guess
    if pstate == "ok" and session is not None and agrees(session, pobj):
        if look_only:
            return pobj
        if not _SAID_BEFORE:
            _SAID_BEFORE.append(True)
            say(WORDS["from_before"])
        try:
            # put back as the log, so the next look reads it (the bytes that could not be read are kept beside it
            # under another name by the save itself; the version before stays as it is)
            write_json(path, pobj)
        except OSError:
            pass
        return pobj
    raise Stop(WORDS["log_unreadable"])


def waiting_joins(session, studio):
    """N11: the entries of the joins that were cut off and wait for a real run to finish them. Only looks; raises
    Stop when the join log can't be read."""
    log = the_log(studio, session, look_only=True)
    joins = (log.get("joins") if isinstance(log, dict) else None) or []
    return [e for e in joins if isinstance(e, dict) and not e.get("finished")]


def log_readable(studio):
    """False when the join log is there and can't be read right now (or is gone with a version before beside it).
    Only looks."""
    try:
        the_log(studio)
        return True
    except Stop:
        return False


def fold(name):
    """A name as a drive that ignores capitals and spells accents two ways would compare it."""
    return this_computer.name_key(name).casefold()


def sorter_named(p):
    """True when a photo still has the name the sorter gives a photographer on shoot names: <First word>_<NNNN>_<the
    camera's own name>. False once its shoot's files were given a name of their own on the report."""
    m = rename_shoot.NUMBERED.match(Path(p["file"]).name)
    return bool(m) and fold(m["orig"]) == fold(Path(p["original"]).name)


def named_like(parent, name):
    """Every entry in `parent` a drive could take for `name`: read from the folder's own listing."""
    try:
        return [n for n in os.listdir(parent) if fold(n) == fold(name)]
    except OSError:
        return []


def cut_for_tests(point):
    """Tests only: stop dead at a named point, as a power cut would (nothing flushed, nothing tidied)."""
    if os.environ.get("STUDIO_JOIN_CUT_FOR_TESTS") == point:
        os._exit(70)


def shoot_name(s, names):
    return " ".join(str(names.get(s["id"]) or s.get("name") or s.get("suggested") or s["id"]).split())


def listing(studio):
    """[{id, name, folder, photos, clips}] for --list, the page and the chat."""
    sh = (read_json(Path(studio) / "shoots.json", {}) or {}).get("shoots") or []
    names = read_json(Path(studio) / "names.json", {}) or {}
    groups = {g["id"]: g for g in (read_json(Path(studio) / "groups.json", {}) or {}).get("groups") or []}
    out = []
    for s in sh:
        n_photos, n_clips = clips.count(f for g in s.get("groups", []) if g in groups for f in groups[g].get("files", []))
        out.append({"id": s["id"], "name": shoot_name(s, names), "folder": s.get("folder"), "photos": n_photos, "clips": n_clips})
    return out


# ---------------------------------------------------------------- what stands in the way

def in_use(studio, chosen, names):
    """Plain words for the first shoot that is in the editing queue with a due date, delivered, or has a post kit
    made from it; None when none is. (Dustin and Nicole's to confirm: REFUSE_IF_IN_USE.)"""
    ids = {s["id"]: shoot_name(s, names) for s in chosen}
    try:
        import edit_queue
        q, note = edit_queue.load(), rename_shoot.queue_note(edit_queue, studio)
        for x in (row for i in ids for row in rename_shoot.queue_rows(edit_queue, q, studio, i, note)):     # N43: every row of it
            if x.get("shoot") in ids:
                if x.get("status") == "finished":
                    return WORDS["delivered"].format(name=ids[x["shoot"]])
                if x.get("status", "waiting") == "waiting":
                    return WORDS["in_queue"].format(name=ids[x["shoot"]])
    except SystemExit:
        raise Stop("Your editing queue could not be read just now, so nothing was joined.")
    except Exception:  # noqa: BLE001  no queue yet
        pass
    try:
        import posts
        from where import locate
        h = posts.home()
        for k in (posts.kits(h) if h else []):
            rec = read_json(Path(k["path"]) / ".kit" / "kit.json", {}) or {}
            if rec.get("shoot_id") in ids and rec.get("night"):
                try:
                    theirs = locate(rec["night"])[1]
                except (SystemExit, OSError):
                    continue
                if this_computer.same_place(theirs, studio):
                    return WORDS["has_kit"].format(name=ids[rec["shoot_id"]])
    except Stop:
        raise
    except (Exception, SystemExit):  # noqa: BLE001  no content folder, a drive unplugged: no kit can be seen
        pass
    return None


def already_joined(studio, ids, session=None, look_only=False):
    """The finished entry of an earlier join that took in every one of these shoots, or None."""
    log = the_log(studio, session, look_only) or {}      # T37: a log that can't be read stops here (Stop), never "not joined yet"
    for e in reversed(log.get("joins", [])):
        if e.get("finished") and not e.get("problems") and len(ids) > 1 and set(ids) <= set(e.get("ids", [])):
            return e
    return None


# ---------------------------------------------------------------- the plan

def make_plan(session, studio, ids, name=None, known=()):
    """The whole join, checked, as one log entry; nothing is touched. Raises Stop in plain words. known (N11, a dry
    run only): the gathering folders of cut-off joins of OTHER shoots, which a real run would have finished by now."""
    session, studio = Path(session), Path(studio)
    manifest = load(studio, "manifest.json")
    index = load(studio, "index.json")
    groups = {g["id"]: g for g in load(studio, "groups.json")["groups"]}
    sh = load(studio, "shoots.json")["shoots"]
    names = load(studio, "names.json", required=False) or {}
    files = manifest.get("files", {})
    if manifest.get("problems") or any(not v.get("dest", {}).get("ok") for v in files.values()):
        raise Stop(WORDS["not_verified"])

    ids = list(dict.fromkeys(ids))
    by_id = {s["id"]: s for s in sh}
    for i in ids:
        if i not in by_id:
            raise Stop(WORDS["no_shoot"].format(id=i))
    chosen = [s for s in sh if s["id"] in ids]          # in the records' own order (shooting order)
    if len(chosen) < 2:
        raise Stop(WORDS["need_two"])
    # T37: a gathering folder next to the shoots means a join was cut off part way and has not been finished (a
    # join this run knows of is finished before any plan is made, so this one is unknown to the log in hand).
    # Its photos are waiting in that folder: a new plan would find them "no longer in their folder" and leave
    # them out as deleted. Nothing is planned until it is gone.
    known = {this_computer.name_key(k) for k in known}
    try:
        waiting = sorted(n for n in os.listdir(session) if n.endswith(STAGING_TAIL) and (session / n).is_dir()
                         and this_computer.name_key(n) not in known)
    except OSError:
        waiting = []
    if waiting:     # another backup's cut-off join, in the same place on the drive, is not in this one's way
        theirs = others_gathering(session, studio)
        waiting = [n for n in waiting if this_computer.name_key(n) not in theirs]
    if waiting:
        raise Stop(WORDS["joining_there"].format(folder=waiting[0]))
    for s in chosen:
        if not s.get("folder") or len(Path(s["folder"]).parts) != 1:
            raise Stop(WORDS["not_sorted"].format(name=shoot_name(s, names)))
        if not on_disk(session / s["folder"]) or not (session / s["folder"]).is_dir():
            raise Stop(WORDS["missing"].format(name=s["folder"]))
    if REFUSE_IF_IN_USE:
        why = in_use(studio, chosen, names)
        if why:
            raise Stop(why)
    try:    # a backup that is still sorting or putting these very folders away: wait until it is done
        import backup_lock
        if backup_lock.working_on(studio):
            raise Stop(backup_lock.BEING_MADE)
    except (ImportError, AttributeError):
        pass
    try:    # a join while a second copy reads the same folders could make that copy miss a photo: wait
        import second_copy
        if second_copy.status(studio, quick=True).get("state") == "copying":
            raise Stop(WORDS["second_copy"])
    except Stop:
        raise
    except Exception:  # noqa: BLE001
        pass

    kept = chosen[0]
    name = " ".join((name or shoot_name(kept, names)).split())
    naming = studio_file.load().get("naming", {})
    if studio_file.cant_read():         # T20 (v26 drive safety): settings that can't be read are never "no settings"
        raise Stop(studio_file.CANT_READ)
    keep_names = studio_file.camera_names(naming)
    recorded = rename_shoot.on_record(files)       # T15: an accent spelled the drive's way is still the same photo
    stems = Stems()      # photos that keep their names: two with one name never land on each other (sort.Stems)
    folders = [Path(s["folder"]) for s in chosen]
    photos = [p for p in index["photos"] if p.get("original") and top(p["file"]) in folders]
    # every file the chosen shoots' groups name must be one of those photos: the records and the folders agree
    known = {p["file"] for p in photos}
    for s in chosen:
        for g in s.get("groups", []):
            for f in groups.get(g, {}).get("files", []):
                if f not in known and top(f) in folders:
                    raise Stop(WORDS["no_record"].format(name=Path(f).name))
    # a photo that is no longer in its shoot's folder (deleted or moved by hand since the backup: culling) is left
    # out and said, never a reason to refuse the join; its record stays as it was
    gone = [p["file"] for p in photos if not on_disk(session / p["file"])]
    for f in folders:   # a shoot with not one of its photos left in its folder is not culling: nothing is joined
        mine = [p["file"] for p in photos if top(p["file"]) == f]
        if mine and all(x in gone for x in mine):
            raise Stop(WORDS["missing"].format(name=f))
    photos = [p for p in photos if p["file"] not in gone]
    if not photos:
        raise Stop(WORDS["missing"].format(name=folders[0]))
    photos.sort(key=lambda p: (p.get("taken") or "", p["original"]))
    kept_given = False
    if not keep_names and any(not sorter_named(p) for p in photos):
        # a photographer on shoot names (asked for in the chat) who has since given a shoot's files a name on the
        # report (File names, Rename): the join would have named every file back to <First word>_<NNNN>_<camera
        # name> without a word. The names the files have are kept instead, for all of them (review of Dec 1).
        keep_names = kept_given = True
    shoot_date = min((p["taken"] for p in photos if p.get("taken")), default=None)
    final = Path(safe_folder(studio_file.render(naming, name, shoot_date)) if naming.get("folder_pattern") and shoot_date
                 else safe_folder(name))
    staging = Path(safe_folder(final.name[:80 - len(STAGING_TAIL)].rstrip(" .") + STAGING_TAIL))
    prefix = prefix_for(name)

    stills, videos = [p for p in photos if not clips.is_clip(p)], [p for p in photos if clips.is_clip(p)]
    if stills and videos:
        placed = ([(final / clips.PHOTOS_FOLDER, n, p) for n, p in enumerate(stills, 1)]
                  + [(final / clips.VIDEOS_FOLDER, n, p) for n, p in enumerate(videos, 1)])
    else:
        placed = [(final, n, p) for n, p in enumerate(photos, 1)]

    listings = {}

    def names_in(folder):
        if folder not in listings:
            try:
                listings[folder] = os.listdir(session / folder)
            except OSError:
                listings[folder] = []
        return listings[folder]

    moves, planned_from, dests = [], set(), set()
    edits_in, photo_places = {}, {fold(p["file"]) for p in photos}     # T13: each folder's edit files, by their photo
    for into, n, p in placed:
        cur = Path(p["file"])
        orig_name = Path(p["original"]).name
        rec = recorded(p["original"])
        if not rec or not rec.get("sha256"):
            raise Stop(WORDS["no_record"].format(name=cur.name))
        if cur.name not in names_in(cur.parent) and not on_disk(session / cur):
            raise Stop(WORDS["missing"].format(name=cur.name))
        twin = False
        if keep_names:
            # the name the photo has now (the camera's own, or one they gave their files on the report); a photo of
            # another of these shoots with the same name takes the next free one: IMG_0001-2.CR2
            stem, twin = stems.take(into, cur.stem, cur.with_suffix("").as_posix())
            new = into / (stem + cur.suffix)
        else:
            new = into / f"{prefix}_{n:04d}_{orig_name}"
        cands = [(cur, new, p["original"], rec["sha256"], None)]
        # its sidecar travels with it under the same new stem: the one the backup copied, the Assistant's own, or
        # one their editing program wrote since. Found in the folder's own listing; hashed now, since an editing
        # program may have changed it after the backup.
        for found in sorted(names_in(cur.parent)):
            fp = Path(found)
            if fp.suffix.lower() == ".xmp" and fold(fp.stem) == fold(cur.stem):
                sc = cur.parent / found
                if sc.as_posix() in planned_from or not (session / sc).is_file():
                    continue
                cands.append((sc, into / f"{new.stem}{fp.suffix}", None, sha256_of(session / sc), "sidecar"))
        # T13 (v26 drive safety): and what other editing programs keep beside a photo under its whole name plus one
        # more ending (IMG_4471.JPG.dop, IMG_4471.CR3.xmp), carried the same way. Before, they were "things I
        # didn't put there": the join was refused for them, or they were left behind in the old folder.
        if cur.parent not in edits_in:
            edits_in[cur.parent] = rename_shoot.edit_files(names_in(cur.parent))
        for found in edits_in[cur.parent].get(fold(cur.name), []):
            sc = cur.parent / found
            if fold(sc.as_posix()) in photo_places or sc.as_posix() in planned_from or not (session / sc).is_file():
                continue
            cands.append((sc, into / (new.name + found[len(found.rpartition(".")[0]):]), None, sha256_of(session / sc), "sidecar"))
        for a, b, original, digest, kind in cands:
            key = fold(b.as_posix())
            if key in dests:
                raise Stop(WORDS["two_same"].format(name=b.name))
            dests.add(key)
            planned_from.add(a.as_posix())
            m = {"from": a.as_posix(), "to": b.as_posix(), "sha256": digest}
            if twin:
                m["same_name"] = True
            if original:
                m["original"] = original
            if kind:
                m["kind"] = kind
            moves.append(m)

    # nothing may be in the way: the name the joined shoot takes, and the folder it is gathered in
    # N15 (v26 drive safety): is the folder that is there one of the shoots being joined? The drive is asked, not the
    # spelling: a Mac OS Extended drive lists an accent as a letter of its own, so the first shoot's own
    # folder was taken for somebody else's and the report's button could never join it.
    here_now = this_computer.listing(session)
    planned_as = {this_computer.name_key(x): Path(x).name for x in planned_from}
    for there in named_like(session, final.name):
        if not any(there == f.name or this_computer.same_entry(session / there, session / f.name, here_now) for f in folders):
            raise Stop(WORDS["name_taken"].format(folder=there))
        # the joined shoot takes the name of one of the shoots being joined: that folder must end up empty
        extras = []
        for dirpath, dirnames, filenames in os.walk(session / there):
            here = Path(dirpath).relative_to(session)
            for fn in filenames:
                rel = (here / fn).as_posix()
                if rel in planned_from or this_computer.housekeeping_file(fn):
                    continue
                # the same file, its place spelled the way this drive spells it (N15); a drive that lists BOTH
                # spellings holds two files, and then this one is not the planned one
                planned = planned_as.get(this_computer.name_key(rel))
                if planned is None or (planned != fn and planned in filenames):
                    extras.append(rel)
        if extras:
            raise Stop(WORDS["extras"].format(folder=there, names=", ".join(Path(x).name for x in extras[:3])
                                              + (f" and {len(extras) - 3} more" if len(extras) > 3 else "")))
    if named_like(session, staging.name):
        raise Stop(WORDS["name_taken"].format(folder=named_like(session, staging.name)[0]))   # as the drive spells it
    for m in moves:
        if not (session / m["from"]).is_file():
            raise Stop(WORDS["missing"].format(name=Path(m["from"]).name))
    dev = os.stat(session).st_dev
    for f in folders:
        if os.stat(session / f).st_dev != dev:
            raise Stop("Those shoots are on two different drives, so nothing was joined.")
    long = [m["to"] for m in moves if this_computer.path_too_long(session / m["to"])
            or this_computer.path_too_long(session / staging / inside(m["to"]))]
    if long or this_computer.path_too_long(session / staging, folder=True):
        raise Stop(WORDS["too_long"].format(app=this_computer.FILES_APP))

    return {**({"kept_given_names": True} if kept_given else {}),
            "ids": [s["id"] for s in chosen], "kept": kept["id"], "name": name,
            "from_names": {s["id"]: shoot_name(s, names) for s in chosen},
            "folders": {s["id"]: s["folder"] for s in chosen},
            "shoots_before": [dict(s) for s in chosen], "names_before": {s["id"]: names.get(s["id"]) for s in chosen},
            "final": final.as_posix(), "staging": staging.as_posix(), "moves": moves,
            "photos": len(stills), "clips": len(videos), "planned": now(), "problems": [],
            **({"gone": gone} if gone else {})}


# ---------------------------------------------------------------- carrying it out (the first run and every later one)

def proved(path, m, deep=False):
    """(is it the very file the plan named, was it read in full). Identity first: a rename on one drive never
    rewrites a byte, so the same inode, size and modified time is the same file. Read in full against its hash
    when identity cannot say (a drive that numbers no file, a drive that renumbered it), or with deep."""
    try:
        st = os.stat(path)
    except OSError:
        return False, False
    ident = m.get("ident")
    if not deep and ident and ident[0] and [st.st_ino, st.st_size, st.st_mtime_ns] == ident:
        return True, False
    if not m.get("sha256"):
        return False, False          # no hash to check against: must never pass silently
    try:
        return sha256_of(path) == m["sha256"], True
    except OSError:
        return False, False


def where_now(session, entry):
    """{a file's place before the join (and its place in the gathering folder): where it really is now}."""
    staging = Path(entry["staging"])
    named = bool(entry.get("named"))
    out = {}
    for m in entry["moves"]:
        between = (staging / inside(m["to"])).as_posix()
        if m.get("gone"):
            here = m["from"]         # T18: deleted or moved by hand since the plan; its record stays as it was
        elif named:
            here = m["to"]
        elif on_disk(session / between):
            here = between
        else:
            here = m["from"]
        out[m["from"]] = here
        out.setdefault(between, here)
    return out


def write_places(studio, new_path):
    """The index and the groups say where every file is now (never where it was meant to go)."""
    index = load(studio, "index.json")
    for p in index["photos"]:
        p["file"] = new_path.get(p["file"], p["file"])
    write_json(studio / "index.json", index)
    g = load(studio, "groups.json")
    for grp in g["groups"]:
        grp["files"] = [new_path.get(f, f) for f in grp["files"]]
    write_json(studio / "groups.json", g)


def follow_picks(studio, entry, new_path):
    """The first-look picks (the six photos a shoot shows) and their small pictures follow the photos; the picks
    of a joined-away shoot become the joined shoot's, taken in turn so the six shown come from every shoot."""
    pj = studio / "sneak-peeks.json"
    d = read_json(pj)
    if not isinstance(d, dict):
        return
    gone = set(entry["ids"]) - {entry["kept"]}
    for pk in d.get("picks", []):
        to = new_path.get(pk.get("file"))
        if to and to != pk["file"]:
            rename_shoot.carry_picture(studio, pk.get("shoot"), entry["kept"], pk["file"], to, d["picks"])      # N8
            pk["file"] = to
        if pk.get("shoot") in gone:
            pk["shoot_was"], pk["shoot"] = pk["shoot"], entry["kept"]
            if "n" in pk:            # its number was a place on the joined-away shoot's own pages
                pk["n_was"] = pk.pop("n")
    picks = d.get("picks", [])
    mine = [p for p in picks if p.get("shoot") == entry["kept"]]
    if any(p.get("shoot_was") for p in mine):
        rows, order = {}, []
        for p in mine:
            k = p.get("shoot_was") or entry["kept"]
            if k not in rows:
                rows[k] = []
                order.append(k)
            rows[k].append(p)
        turn = []
        while any(rows.values()):
            for k in order:
                if rows[k]:
                    turn.append(rows[k].pop(0))
        it = iter(turn)
        d["picks"] = [next(it) if p.get("shoot") == entry["kept"] else p for p in picks]
    write_json(pj, d)


def write_records(session, studio, entry):
    """Every record follows the files. Built from what the log wrote down before the join (never from what the
    records say now), so writing them twice gives the same records."""
    new_path = where_now(session, entry)
    write_places(studio, new_path)
    follow_picks(studio, entry, new_path)
    groups = {g["id"]: g for g in load(studio, "groups.json")["groups"]}
    before = {s["id"]: s for s in entry["shoots_before"]}
    kept_before = before[entry["kept"]]
    gone = [i for i in entry["ids"] if i != entry["kept"]]
    sh = load(studio, "shoots.json")
    out = []
    for s in sh["shoots"]:
        if s["id"] in gone:
            continue
        if s["id"] == entry["kept"]:
            s = dict(kept_before)
            gs = [g for i in entry["ids"] for g in before[i].get("groups", [])]
            s["groups"] = sorted(dict.fromkeys(gs), key=lambda g: (groups.get(g, {}).get("start") or "", g))
            s["name"], s["folder"] = entry["name"], entry["final"]
            if "photos" in kept_before:
                s["photos"] = sum(int(before[i].get("photos") or 0) for i in entry["ids"])
            s["joined"] = list(kept_before.get("joined") or []) + [
                {"id": i, "name": entry["from_names"].get(i), "folder": entry["folders"].get(i),
                 "groups": before[i].get("groups", []), "recap": before[i].get("recap"), "when": entry.get("started")}
                for i in gone]
        out.append(s)
    sh["shoots"] = out
    write_json(studio / "shoots.json", sh)
    names = load(studio, "names.json", required=False) or {}
    names[entry["kept"]] = entry["name"]
    for i in gone:
        names.pop(i, None)          # what each was called is in the log and under "joined" on the shoot that stays
    write_json(studio / "names.json", names)


def update_queue(session, studio, entry):
    """The editing queue's list: the shoot that stays shows the joined shoot; the joined-away shoots' lines are
    kept under "joined" in the same file, out of every list. False when the list could not be saved (N16); the
    join is done either way."""
    try:
        import edit_queue
        gone = set(entry["ids"]) - {entry["kept"]}
        note = rename_shoot.queue_note(edit_queue, studio)

        def change(q):
            changed, stay = False, []
            its = [x for i in entry["ids"] for x in rename_shoot.queue_rows(edit_queue, q, studio, i, note)]     # N43
            for x in q["shoots"]:
                mine = any(x is y for y in its)
                if mine and x.get("shoot") == entry["kept"]:
                    x["name"], x["folder"] = entry["name"], str(session / entry["final"])
                    x["count"], x["clips"] = entry.get("photos", x.get("count")), entry.get("clips", x.get("clips", 0))
                    changed = True
                elif mine and x.get("shoot") in gone:
                    q.setdefault("joined", []).append(dict(x, joined_into=entry["kept"], joined_at=now()))
                    changed = True
                    continue
                stay.append(x)
            if not changed:
                return record_file.SAME
            q["shoots"] = stay
            return None
        rename_shoot.change_queue(edit_queue, change)       # N42: one step, under the list's own lock
        return True
    except (Exception, SystemExit):  # noqa: BLE001  the queue is a convenience; the join is done
        return False


def after(session, studio, second=True):
    """The report shows the joined shoot, and a second copy on another drive is brought in line (lane B)."""
    try:
        subprocess.run([sys.executable, str(HERE / "report_page.py"), str(studio)],
                       capture_output=True, encoding="utf-8", errors="replace", timeout=300,
                       **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))
    except (OSError, subprocess.SubprocessError):
        pass
    if second:
        follow_second(studio)


def follow_second(studio):
    try:
        import second_copy
        second_copy.follow(str(studio))
    except (ImportError, AttributeError):
        pass
    except (Exception, SystemExit) as e:  # noqa: BLE001  the second copy is its own job; the join is done
        say(f"  (the second copy could not be brought in line just now: {e.__class__.__name__})")


# T18 (v26 drive safety). A photo deleted or moved by hand AFTER the join was planned (the photographer culling
# while a cut-off join waits to be finished) used to stop the join for good: "missing", on every press, with
# the shoots stuck half in the gathering folder. It is theirs to remove, as it is when the plan is made (there
# such a photo is left out and said) and as rename's finishing pass treats it: noted in the log, left out,
# never a problem. Never a guess: see culled().
GONE_SINCE = ("  ({n} of these shoots' files {is_} no longer in {their} folder (deleted or moved since the join "
              "was planned); left out, the rest are joined.)")


def culled(session, entry, m, seen=None):
    """True when this move's file can be called deleted or moved by hand: it is under none of its names (where
    it was, in the gathering folder, in the joined folder), the folder it would be in is there on the drive,
    and at least one other file of the shoot it came from IS at one of its places. So a whole shoot that is
    nowhere (a folder renamed or moved by hand, a drive that is not answering) is never called culled: that
    stops the join, as it always has."""
    session, staging = Path(session), Path(entry["staging"])

    def places(x):
        return (session / x["from"], session / staging / inside(x["to"]), session / x["to"])

    if any(on_disk(p) for p in places(m)):
        return False
    # The folder it was last in: the joined one; the gathering folder, once the log says it was moved there (by then
    # its old folder may have come down); else its old one. A file never moved whose old folder is gone is not here.
    home = (session / m["to"]).parent if entry.get("named") else (session / m["from"]).parent
    if not entry.get("named") and m.get("moved"):
        home = session / staging / inside(m["to"]).parent
    if not (on_disk(home) and home.is_dir()):
        return False
    shoot = top(m["from"])
    seen = seen if seen is not None else {}
    if shoot not in seen:
        seen[shoot] = any(x is not m and not x.get("gone") and top(x["from"]) == shoot and any(on_disk(p) for p in places(x))
                          for x in entry["moves"])
    return bool(seen[shoot])


def note_culled(entry, m):
    m["gone"] = True
    if m["from"] not in entry.setdefault("gone", []):
        entry["gone"].append(m["from"])


def stop_part_way(session, studio, log, log_path, entry, words, detail=None):
    entry.setdefault("stops", []).append({"when": now(), "detail": detail or words})
    write_json(log_path, log)
    try:
        write_places(studio, where_now(session, entry))     # the records say where each file really is
    except (OSError, SystemExit):
        pass
    say(f"  stopped part way: {words} Every move so far is in {LOG}; nothing is lost. Run this again to finish it.")
    sys.exit(1)


def take_down(session, studio, entry):
    """The shoot folders the photos left: the computer's own hidden notes are set aside in the records (never
    deleted), then each folder comes down only if it is truly empty (rmdir refuses anything else)."""
    import settle       # here, not at the top: settle asks this file about joins
    left = []
    for folder in dict.fromkeys(entry["folders"].values()):
        root = session / folder
        if not on_disk(root):
            continue
        for d in sorted([p for p in root.rglob("*") if p.is_dir()] + [root], key=lambda p: -len(p.parts)):
            try:
                entries = list(d.iterdir())
            except OSError:
                continue
            if entries and all(x.is_file() and this_computer.housekeeping_file(x.name) for x in entries):
                for x in entries:
                    dst = studio / ASIDE / x.relative_to(session)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    k = 1
                    while named_like(dst.parent, dst.name):
                        # an earlier join set a note of this name aside from a folder of this name (the Mac
                        # writes a new one whenever they open the folder): that one is kept, and this one goes
                        # beside it under the next free name. Never written over, never left in the way.
                        k += 1
                        dst = dst.with_name(f"{x.name} ({k})")
                    this_computer.rename(x, dst)
                    entry.setdefault("aside", []).append(x.relative_to(session).as_posix())
            try:
                settle.rmdir_any_spelling(d)        # (T15) an accented one too, on exFAT
            except this_computer.HeldOpen:
                raise
            except OSError:
                pass
        if on_disk(root):
            left.append(folder)
    entry["left"] = left


def carry_out(session, studio, log, log_path, entry, deep=False):
    """Do the join the entry describes, from wherever it stands: the same steps on the first run and on a run
    that finishes a cut-off one. Each step looks at the drive, not at what an earlier run hoped."""
    session, studio = Path(session), Path(studio)
    final, staging, moves = Path(entry["final"]), Path(entry["staging"]), entry["moves"]
    st, fin = session / staging, session / final
    entry["problems"] = []
    newly_gone = []      # T18: files found deleted or moved by hand during this run
    rename_shoot.note_kits(session, entry, set(entry["folders"].values()) | {staging.as_posix()})    # ours (kit points): before the first move
    if not entry.get("started"):
        # each file's identity on the drive, on record before anything moves
        for m in moves:
            try:
                s = os.stat(session / m["from"])
                m["ident"] = [s.st_ino, s.st_size, s.st_mtime_ns]
                if os.environ.get("STUDIO_JOIN_NO_IDENT_FOR_TESTS"):   # tests only: a drive that numbers no file
                    m["ident"][0] = 0
            except OSError:
                m["ident"] = None
        entry["started"] = now()
        write_json(log_path, log)
    cut_for_tests("after-log")

    if not entry.get("named") and not on_disk(st):
        # No gathering folder: either nothing has happened yet, or the folder already took its name and the
        # power went before the log could say so. Told apart by where the files are: named, every file is under
        # its new name and none is left under an old one (an old name that is also some file's new name says
        # nothing, so it is not asked). Whether each is the very file it should be is proved below, never here.
        # T18 (v26 drive safety): with a file missing, one that IS proved at its new place says the same (the folder
        # takes its name in one step); and a photo they deleted while the join waited never stops it (culled).
        new_names = {m["to"] for m in moves}
        olds = [m for m in moves if m["from"] not in new_names]
        all_there, asked = all(on_disk(session / m["to"]) for m in moves), {}
        if olds and not any(on_disk(session / m["from"]) for m in olds) and (
                all_there or any(on_disk(session / m["to"]) and proved(session / m["to"], m)[0] for m in olds)):
            entry["named"] = True
            write_json(log_path, log)
        elif any(not on_disk(session / m["from"]) and not m.get("gone") and not culled(session, entry, m, asked) for m in moves):
            entry["problems"].append("some photos are not where the log says they were, and the joined folder is not whole; nothing more was moved")
            write_json(log_path, log)
            say(f"  PROBLEMS: {entry['problems'][0]}")
            sys.exit(1)

    try:
        if not entry.get("named"):
            if not on_disk(st):
                if named_like(session, staging.name):
                    stop_part_way(session, studio, log, log_path, entry, f"a folder called {staging.name} is in the way.")
                st.mkdir()
            if os.stat(st).st_dev != os.stat(session).st_dev:
                stop_part_way(session, studio, log, log_path, entry, "the folders are on two different drives; refusing to copy and delete.")
            done = 0
            seen = {}
            for m in moves:
                a, b = session / m["from"], st / inside(m["to"])
                if on_disk(b):
                    m["moved"] = True           # an earlier run got this far; the check below proves it
                    done += 1
                    continue
                if not on_disk(a):
                    if m.get("gone") or culled(session, entry, m, seen):
                        if not m.get("gone"):       # T18: theirs to remove; noted, left out, the join carries on
                            note_culled(entry, m)
                            newly_gone.append(m["from"])
                        continue
                    entry["problems"].append(f"missing: {m['from']}")
                    break
                if m.pop("gone", None):             # put back since an earlier run noted it gone: it is joined after all
                    entry["gone"] = [g for g in entry.get("gone", []) if g != m["from"]]
                if named_like(b.parent, b.name):
                    entry["problems"].append(f"{b.name} is already there; not overwritten")
                    break
                b.parent.mkdir(parents=True, exist_ok=True)
                if os.stat(a).st_dev != os.stat(b.parent).st_dev:
                    entry["problems"].append(f"{m['from']}: on a different drive; refusing to copy and delete")
                    break
                try:
                    this_computer.rename(a, b)
                except FileExistsError:     # a PC refuses a name that is there; unproven on a real PC
                    entry["problems"].append(f"{b.name} is already there; not overwritten")
                    break
                m["moved"] = True
                done += 1
                if done % 200 == 0:
                    write_json(log_path, log)
                    say(f"  {done} of {len(moves)} moved")
                cut_for_tests(f"moves:{done}")
            write_json(log_path, log)
            if entry["problems"]:
                stop_part_way(session, studio, log, log_path, entry, entry["problems"][-1] + ".")
            cut_for_tests("before-take-down")
            take_down(session, studio, entry)
            write_json(log_path, log)
            cut_for_tests("before-name")
            if named_like(session, final.name):
                stop_part_way(session, studio, log, log_path, entry,
                              f"{final.name} still has something in it, so the joined shoot is waiting in \"{staging.name}\".")
            this_computer.rename(st, fin)
            cut_for_tests("after-name")
            entry["named"] = True
            write_json(log_path, log)
    except this_computer.HeldOpen as e:
        stop_part_way(session, studio, log, log_path, entry,
                      f"the {this_computer.COMPUTER} would not move {Path(e.src).name} ({e.cause}). " + e.words, str(e))
    except OSError as e:
        stop_part_way(session, studio, log, log_path, entry, f"{e.__class__.__name__}.", f"{e.__class__.__name__}: {e}")

    # every file: there under exactly its name, and the same file it was
    checked = hashed = 0
    seen = {}
    for m in moves:
        dst = session / m["to"]
        if m.get("gone") and not on_disk(dst):
            continue                    # T18: noted as deleted or moved by hand; nothing to check, never a problem
        if not on_disk(dst):
            if culled(session, entry, m, seen):     # T18: gone from the joined folder before the check got to it
                note_culled(entry, m)
                newly_gone.append(m["from"])
                continue
            entry["problems"].append(f"after the join, {m['to']} is not there")
            continue
        if m.pop("gone", None):
            entry["gone"] = [g for g in entry.get("gone", []) if g != m["from"]]
        same, read = proved(dst, m, deep=deep)
        if not same and m.get("kind") == "sidecar" and not m.get("original") and dst.is_file():
            # Their own sidecar (not one the backup copied): its hash was only taken at the plan to prove the
            # move, and their editing program may save it again at any moment (a join cut off, an edit, then
            # the finish). It is under exactly its new name beside its photo, so it is where it belongs; what it
            # holds now is theirs. Noted in the log, never a problem.
            if not m.get("saved_again"):
                m["saved_again"] = now()
            same, read = True, False
        if not same and rename_shoot.saved_since(studio, m, dst):
            # D12 (v26 drive safety): one of the backup's own files, saved again by them while the join waited (an edited
            # JPEG): under its new name, and what it holds is theirs. A note, never a problem, as a rename has it.
            if not m.get("saved_again"):
                m["saved_again"] = now()
            same, read = True, False
        if not same:
            entry["problems"].append(f"not the same file after the join: {m['to']}" if m.get("sha256")
                                     else f"no hash to check against: {m['to']}")
            continue
        m["checked"] = True
        checked += 1
        hashed += 1 if read else 0
    entry["verified"], entry["hashed_in_full"] = checked, hashed
    write_json(log_path, log)
    cut_for_tests("before-records")
    write_records(session, studio, entry)
    cut_for_tests("after-records")
    entry["finished"] = now()
    entry["queue_told"] = False             # R5: owed from the moment it is on record as finished
    write_json(log_path, log)
    cut_for_tests("before-kits")
    if rename_shoot.tell_kits(session, studio, entry):     # ours (kit points): the kits that point at these files follow them
        write_json(log_path, log)
    left_out = sum(1 for m in moves if m.get("gone"))     # T18 (0 on an ordinary join: the line is what it was)
    say(f"  {checked} of {len(moves) - left_out} files checked" + (f" ({hashed} read in full)" if hashed else ""))
    if newly_gone:
        n = len(newly_gone)
        say(GONE_SINCE.format(n=n, is_="is" if n == 1 else "are", their="its" if n == 1 else "their"))
    edited = sum(1 for m in moves if m.get("saved_again") and m.get("original"))       # D12
    if edited:
        say("  " + WORDS["saved_again"].format(n=rename_shoot._files(edited), it="it" if edited == 1 else "each"))
    again = sum(1 for m in moves if m.get("saved_again") and not m.get("original"))
    if again:
        say(f"  ({again} sidecar{'s were' if again != 1 else ' was'} saved again by an editing program since the plan; "
            f"{'each is' if again != 1 else 'it is'} beside its photo under its new name)")
    # The files are where the records now say, problem or not, so everything that shows the shoots follows them:
    # the editing queue's list and the report. (Before, a problem at the check left both showing the joined-away
    # shoots, with folders that were gone, for good.)
    if update_queue(session, studio, entry):
        entry.pop("queue_told", None)       # (not told, N16: the note stays, and the next rename, join or register of this backup tells it)
        try:
            write_json(log_path, log)
        except OSError:
            pass                            # the join is done; the note stays, and the queue is told the same once more another time
    if entry["problems"]:
        after(session, studio, second=False)   # the second copy is not brought in line with a join that has a problem
        say(f"  PROBLEMS (every move is in {LOG}):")
        for p in entry["problems"][:10]:
            say(f"    - {p}")
        sys.exit(1)
    for folder in entry.get("left") or []:
        say("  " + WORDS["left"].format(folder=folder))
    after(session, studio)
    return True


def look_again(session, studio, log, log_path, entry):
    """A join that ended with a problem at its check: look at its files once more, changing nothing on the drive. Only
    when every file is where the backup's records say it is now and is proved the same file (or is one they saved
    again, or deleted) is the problem cleared and the join's last steps done. Otherwise everything is left exactly
    as it is: no record is written from this entry, and the problem stays on record.
    D12 (v26 drive safety): looked for where the records have it NOW, since a later rename may have moved the shoot on."""
    session, studio = Path(session), Path(studio)
    try:
        now_at = {p.get("original"): p["file"] for p in load(studio, "index.json")["photos"] if p.get("original") and p.get("file")}
        folder = next((s.get("folder") for s in load(studio, "shoots.json")["shoots"] if s["id"] == entry["kept"]), None)
    except (Exception, SystemExit):  # noqa: BLE001  (the records can't be read: nothing is judged on a guess)
        return False
    at = {}
    for m in entry.get("moves", []):
        here = next((x for x in (now_at.get(m.get("original")), m["to"]) if x and on_disk(session / x)), None)
        if here is None:                        # (a sidecar is on no list: followed through the later renames)
            rel = rename_shoot.now_named(studio, m["from"])
            here = rel if on_disk(session / rel) else None
        at[m["from"]] = here
    gone, again = [], []
    for m in entry.get("moves", []):
        here = at[m["from"]]
        if here is None:
            # T18: a file that is no longer in the joined folder (deleted or moved by hand since) is theirs to
            # remove: noted, never the reason this join's problem stands for good. Never a whole shoot of them.
            if m.get("gone") or culled(session, entry, m) or any(
                    at[x["from"]] and x is not m and top(x["from"]) == top(m["from"]) and top(at[x["from"]]) == Path(folder or "") for x in entry["moves"]):
                gone.append(m)
                continue
            return False
        same, _ = proved(session / here, m)
        if not same and rename_shoot.saved_since(studio, m, session / here):
            again.append(m)                     # D12: their own edit since the backup
        elif not same and not (m.get("kind") == "sidecar" and not m.get("original") and (session / here).is_file()):
            return False
    for m in entry["moves"]:
        if any(m is g for g in gone):
            if not m.get("gone"):
                m["gone_since"] = True          # it was there when the join ended; only this later look misses it (settle.keep_card)
            note_culled(entry, m)
        else:
            m.pop("gone", None)
            m.pop("gone_since", None)
            m["checked"] = True
            if any(m is x for x in again) and not m.get("saved_again"):
                m["saved_again"] = now()
    if "gone" in entry:
        entry["gone"] = [g for g in entry["gone"] if not any(x["from"] == g and not x.get("gone") for x in entry["moves"])]
        if not entry["gone"]:
            del entry["gone"]
    entry["problems_were"], entry["problems"] = entry.get("problems"), []
    entry["verified"], entry["looked_again"] = len(entry["moves"]) - len(gone), now()
    write_json(log_path, log)
    say(f"A join that ended with a problem checks out now: {entry.get('name')}")
    if again:
        say("  " + WORDS["saved_again"].format(n=rename_shoot._files(len(again)), it="it" if len(again) == 1 else "each"))
    # the editing queue is told only while the shoot still is what this join made it: a later rename told it a newer name
    if same_text(folder or "", entry["final"]) and not update_queue(session, studio, entry):
        entry["queue_told"] = False         # N16
        write_json(log_path, log)
    after(session, studio)
    return True


def still_standing(entry):
    """D12: the plain line for a join that finished with a problem that still stands: said on every run that looks."""
    names = []
    for q in map(str, entry.get("problems") or []):
        m = next((m for m in entry.get("moves") or [] if q.endswith((": " + m["to"], f", {m['to']} is not there"))), None)
        names.append(Path(m["to"]).name if m else q)
    names = list(dict.fromkeys(names))
    return WORDS["still"].format(name=entry.get("name"), n=rename_shoot._files(len(names)),
                                 files=", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else ""))


def unproved(studio):
    """How many files the newest finished join could not prove at its end (they are not the files the backup took, or not
    there): for the page's line. 0 when none, or when it can't be told."""
    try:
        joins = [e for e in (the_log(studio) or {}).get("joins") or [] if isinstance(e, dict)]
    except (Stop, OSError, AttributeError):
        return 0
    if not joins or not joins[-1].get("finished"):
        return 0
    return len({str(q) for q in joins[-1].get("problems") or []})


def not_saved(e, midway=True):
    """T19: the drive would not take the join's own notes (full, or pulled): said in plain words, never a Python error.
    Whatever moved is where the last saved notes and the drive say, and the next run finishes it."""
    say(f"  ({e.__class__.__name__}: {e})")
    say("STOP: " + WORDS["not_saved_midway" if midway else "not_saved"])
    sys.exit(1 if midway else 2)


def finish_unfinished(session, studio):
    """A join that was cut off (the power, a file held open on a PC) left its entry without 'finished'. Every
    move is in that entry, so finish it before anything new. Returns True when one was finished."""
    log_path = Path(studio) / LOG
    log = the_log(studio, session)          # T37: raises Stop when the log is there and can't be read
    if not isinstance(log, dict):
        return False
    did = False
    for entry in log.get("joins", []):
        if entry.get("finished") and not entry.get("problems"):
            continue
        if entry.get("finished"):
            # It ended with a problem at its check. Looked at again on every later run: when the check now
            # passes (a drive that misread once, a file put back) the problem is cleared and the join's last
            # steps are done; when it does not, the problem stays on record (so nothing settles) and this run
            # carries on with what it was asked, since every file is where the records say.
            try:
                if look_again(session, studio, log, log_path, entry):
                    did = True
                else:
                    say(still_standing(entry))      # D12: never an exit 1 with nothing said
            except OSError as e:
                not_saved(e)
            continue
        say(f"Finishing a join that was cut off: {entry.get('name')}")
        try:
            carry_out(session, studio, log, log_path, entry)
        except OSError as e:
            not_saved(e)
        did = True
    return did


def _next_to(studio):
    """The folder this backup's shoots sit in, or None when it can't be told."""
    try:
        from where import locate
        return locate(studio)[0]
    except (OSError, SystemExit):
        return None


def half_done(studio):
    """What the next run would have to finish before anything new, for the Name your shoots page:
    "half" (a join or a rename was cut off and the next run finishes it), "stuck" (it has stopped on a problem,
    or twice over, so running it again is not the answer: the Assistant has to look), or None."""
    studio = Path(studio)
    out = None
    try:
        joins = the_log(studio) or {}
    except Stop:
        return "stuck"          # T37: a join log that can't be read is never "nothing is half done"
    try:                        # T19: nor is a list of renames that can't be (its version before, when the drive agrees with it)
        renames = rename_shoot.the_log(studio, _next_to(studio), look_only=True) or {}
    except OSError:
        return "stuck"
    for e in joins.get("joins", []):
        if not isinstance(e, dict) or e.get("finished"):
            continue                                   # finished with a problem does not stand in a later run's way
        if e.get("problems") or len(e.get("stops") or []) >= STUCK_AFTER:
            return "stuck"
        out = "half"
    for e in renames.get("renames", []):
        if not isinstance(e, dict):
            continue
        tos = [str(m.get("to", "")).lower() for m in e.get("moves", [])]
        real = [m for m in e.get("moves", [])     # a move an old version planned twice for one sidecar is no move
                if not m.get("phantom") and not (not m.get("sha256") and tos.count(str(m.get("to", "")).lower()) > 1)]
        if e.get("finished") and all(m.get("moved") or m.get("gone") for m in real):     # (gone: a photo they deleted; noted, not waited for)
            continue
        if e.get("problems") or len(e.get("stops") or []) >= STUCK_AFTER:
            return "stuck"
        out = "half"
    return out


def refused_last(studio):
    """T36: a plain line for each shoot whose newest rename was refused with nothing moved (something had its folder
    open, a locked folder) and which does not have the name that was asked for. Nothing is waiting for it, so a run that
    only finishes things has nothing to do; but it was not done either, and --finish must not sound as if it was."""
    try:
        renames = (rename_shoot.the_log(studio, look_only=True) or {}).get("renames") or []
        shoots = {s["id"]: s for s in load(Path(studio), "shoots.json")["shoots"]}
    except (OSError, KeyError, TypeError, SystemExit):
        return []
    newest = {e.get("shoot"): e for e in renames if isinstance(e, dict)}
    for j in (read_json(Path(studio) / LOG, {}) or {}).get("joins", []):        # joined since: that came after it
        for i in j.get("ids") or []:
            if str(j.get("started") or "") >= str(((newest.get(i) or {}).get("refused") or {}).get("when") or "~"):
                newest.pop(i, None)
    return [WORDS["refused"].format(old=e.get("from_name") or shoots[i].get("name") or i, new=rename_shoot._entry_name(e))
            for i, e in newest.items() if i in shoots and e.get("refused")
            and (e.get("files_only") or shoots[i].get("name") != e.get("to_name"))]


def unfinished(studio):
    """True when this backup has a join that has not finished, or finished with problems (settle waits for it).
    True as well when the join log is there and can't be read (T37): never "no join is waiting" on a guess."""
    if not log_readable(studio):
        return True
    log = read_json(Path(studio) / LOG, {}) or {}
    return any(not e.get("finished") or e.get("problems") for e in log.get("joins", []))


def _lock(lock_file, until):
    """(the open file, True) with the lock taken; (None, True) when there is no such lock to be had here (carry on
    without one, as before); (None, False) when something else kept it past `until`."""
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        f = open(lock_file, "ab")
    except OSError:
        return None, True
    while True:
        got = this_computer.try_lock(f)
        if got:
            return f, True
        if got is None or time.time() > until:
            f.close()
            return None, got is None
        time.sleep(0.05)


def _let_go(f):
    if f is not None:
        try:
            this_computer.unlock(f)
        except OSError:
            pass
        f.close()


def work_outlived():
    """N13: is a rename or join that the Name your shoots job started still at work right now (whether or not that
    job is)? Told by the lock the script holds itself. Only looks."""
    if not WORK_LOCK.exists():
        return False
    try:
        f = open(WORK_LOCK, "ab")
    except OSError:
        return False
    try:
        got = this_computer.try_lock(f)
        if got:
            this_computer.unlock(f)
        return got is False
    finally:
        f.close()


class held:
    """Hold the one lock for the length of the work, unless the job that started us holds it already. Waits up
    to `wait` seconds for whoever has it; False from the with-line when they kept it longer.

    N13 (v26 drive safety): the naming job holds the lock FOR the script it runs, and the computer lets go of it the
    moment that job dies, though its script may still be at work: a second rename then ran beside the first
    and wrote over its log. So a script run that way holds a second lock file of its own for as long as it lives,
    and whoever takes the one lock also waits until no such script is left. (Two files, not one handed over: a
    PC's locks belong to one program and can't be passed on.)"""
    def __init__(self, wait=2.0):
        self.wait = wait

    def __enter__(self):
        self.f, self.mine = None, False
        until = time.time() + self.wait
        if os.environ.get(LOCK_HELD):
            if os.environ.get(WORK_HELD):
                return True                  # run by a script that holds it already
            self.f, ok = _lock(WORK_LOCK, until)
            if ok:
                self.mine = True
                os.environ[WORK_HELD] = "1"
            return ok
        self.f, ok = _lock(LOCK, until)
        if ok and WORK_LOCK.exists():
            work, ok = _lock(WORK_LOCK, until)
            _let_go(work)                    # only asked: with the one lock in hand, nobody new can start such a script
            if not ok:
                _let_go(self.f)
                self.f = None
        return ok

    def __exit__(self, *exc):
        if self.mine:
            os.environ.pop(WORK_HELD, None)
        _let_go(self.f)
        self.f = None
        return False


def join(session, studio, ids, name=None, dry=False, deep=False):
    """Plan and carry out one join. Raises Stop (nothing changed); exits 1 through carry_out on a stop part way."""
    session, studio = Path(session), Path(studio)
    waiting = []
    if dry:         # N11: a dry run touches nothing: what a real run would finish first is said, and left as it is
        try:
            midway, waiting = rename_shoot.waiting_first(session, studio)
        except OSError as e:
            raise Stop(str(e))
        for s in listing(studio):
            if s["id"] in ids and s["id"] in midway:
                raise Stop(rename_shoot.WAIT_WORDS["midway"].format(name=s["name"]))
    else:
        rename_shoot.finish_unfinished(session, studio)
        finish_unfinished(session, studio)
        rename_shoot.told_later(session, studio)    # ours (kit points): kits an earlier run could not tell
    done = already_joined(studio, ids, session, look_only=dry)
    if done and (not name or " ".join(name.split()) == done.get("name")):
        say(WORDS["already"].format(name=done.get("name")))
        return done
    entry = make_plan(session, studio, ids, name, known=[e["staging"] for e in waiting if e.get("staging")])
    say(f"Joining {len(entry['ids'])} shoots into \"{entry['name']}\":")
    for i in entry["ids"]:
        say(f"  {i}  {entry['from_names'][i]}   ({entry['folders'][i]})")
    say(f"  ->  {entry['final']}/   {clips.words(entry['photos'], entry['clips'])}, {len(entry['moves'])} files")
    first = entry["moves"][0]
    say(f"  e.g. {first['from']}  ->  {first['to']}")
    if entry.get("kept_given_names"):
        say("  (files that were given a name of their own keep it, so every file keeps the name it has now)")
    if entry.get("gone"):
        n = len(entry["gone"])
        say(f"  ({n} of these shoots' photos {'is' if n == 1 else 'are'} no longer in {'its' if n == 1 else 'their'} folder "
            "(deleted or moved since the backup); left out, the rest are joined.)")
    if dry:
        say("  Dry run. Nothing joined.")
        return entry
    full = studio_file.own_disk_full()      # N16: the editing queue and Your backups could not be told, so nothing moves
    if full:
        raise Stop(full)
    log_path = studio / LOG
    log = the_log(studio, session) or {"joins": []}     # T37: never a fresh log saved over one that can't be read
    log["joins"].append(entry)
    try:
        write_json(log_path, log)           # on record before anything moves
    except OSError as e:
        not_saved(e, midway=False)
    try:
        carry_out(session, studio, log, log_path, entry, deep=deep)
    except OSError as e:
        not_saved(e)
    say("  Joined.")
    return entry


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("backup", help="the backup: its folder, its records, or where it was")
    ap.add_argument("--list", action="store_true", help="this backup's shoots, by id")
    ap.add_argument("--shoots", nargs="+", help="the ids of the shoots to join, e.g. s1 s2")
    ap.add_argument("--all", action="store_true", help="every shoot of this backup into one")
    ap.add_argument("--name", help="what the joined shoot is called (the first shoot's name when left out)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--deep", action="store_true", help="read every moved file in full instead of the identity check")
    ap.add_argument("--finish", action="store_true", help="only finish a join that was cut off")
    a = ap.parse_args()
    from where import locate
    session, studio = locate(a.backup)
    if a.list:
        for s in listing(studio):
            say(f"{s['id']} | {s['name']} | {s['folder'] or 'not in a folder yet'} | {clips.words(s['photos'], s['clips'])}")
        return
    with held(wait=rename_shoot.RENAME_WAIT) as got:    # (N10: its turn, as a rename waits it: clips of another backup may be being turned)
        if not got:
            say("STOP: " + WORDS["busy"])
            sys.exit(2)
        session, studio = locate(a.backup)      # (looked for again: a settle this waited for may just have moved the records)
        if a.finish and a.dry_run:      # N11: only a look at what is waiting
            try:
                waits = rename_shoot.waiting_first(session, studio)[0]
            except OSError as e:
                say(f"STOP: {e}")
                sys.exit(2)
            if waits:
                sys.exit(1)
            say("No join is waiting to be finished.")
            return
        if a.finish:
            was = half_done(studio)
            rename_shoot.finish_unfinished(session, studio)
            try:
                finished_one = finish_unfinished(session, studio)
            except Stop as e:               # T37: the join log can't be read: said plainly, nothing changed
                say(f"STOP: {e}")
                sys.exit(2)
            not_done = refused_last(studio) if was is None and not finished_one and not unfinished(studio) else []
            if not finished_one and not unfinished(studio) and not not_done:
                say("No join is waiting to be finished.")
            rename_shoot.told_later(session, studio)    # ours (kit points)
            if unfinished(studio):
                sys.exit(1)                  # one that ended with a problem is still on record
            if rename_shoot.REFUSED_NOW:     # T36: a rename that could not be done was dropped: said, once, last
                say("STOP: " + rename_shoot.REFUSED_NOW[-1])
                sys.exit(1)
            if not_done:                     # T36: nothing waits, but the last rename asked for was refused: never "all done"
                say("STOP: " + " ".join(not_done))
                sys.exit(1)
            return
        ids = a.shoots or []
        if a.all:
            ids = [s["id"] for s in listing(studio)]
            if len(ids) == 1:
                if not a.dry_run:
                    rename_shoot.finish_unfinished(session, studio)
                try:
                    if a.dry_run:           # N11
                        rename_shoot.waiting_first(session, studio)
                    else:
                        finish_unfinished(session, studio)
                    log = the_log(studio, session, look_only=a.dry_run) or {}
                except (Stop, OSError) as e:           # T37
                    say(f"STOP: {e}")
                    sys.exit(2)
                if not a.dry_run:
                    rename_shoot.told_later(session, studio)    # ours (kit points)
                done = any(e.get("finished") and e.get("kept") == ids[0] for e in log.get("joins", []))
                say(WORDS["already"].format(name=listing(studio)[0]["name"]) if done else "This backup has one shoot. Nothing to join.")
                return
        if not ids:
            sys.exit("usage: --shoots <id> <id> [...] [--name <name>], or --all, or --list")
        try:
            join(session, studio, ids, a.name, dry=a.dry_run, deep=a.deep)
        except Stop as e:
            say(f"STOP: {e}")
            sys.exit(2)


if __name__ == "__main__":
    main()
