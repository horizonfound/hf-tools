#!/usr/bin/env python3
"""Rename a shoot that the sorter has already placed. Two different things, never mixed (Nicole, v35):

    python3 rename_shoot.py "<session>" --shoot s2 --name "Brittan sunset palms"
        the FOLDER takes the name. Its photos keep the names they have (FOLDER_RENAMES_FILES).
    python3 rename_shoot.py "<session>" --shoot s2 --files "Brittan"
        the FILES of that one shoot become Brittan_0001.CR2, Brittan_0002.CR2 ... in shooting order (a RAW, its
        JPEG and its sidecar share one number). The folder keeps its name. The name the camera gave each photo
        stays in the backup's records (index.json "original", the manifest, and every move in rename-log.json),
        so a photo can always be traced back to the card.
    python3 rename_shoot.py "<session>" --from-names        apply _studio/names.json to every shoot whose name differs
    ...  --dry-run                                           show the plan, touch nothing

Same promises as the sorter: only the copy on their drive, never the card;
a destination that exists stops it; renames on the same drive only; every
move written to _studio/rename-log.json before it happens; every renamed
photo re-read against the backup's hash for its original frame. The
`original` path kept in index.json is what makes this safe to do any
number of times.

A post kit that points at photos in here (kit_points.py) follows a folder's rename, and keeps a shoot's files from
being renamed while it points at them: see "post kits that POINT" below.
"""
import argparse
import json
import os
import re
import stat
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sort import safe_folder, prefix_for, sha256_of, forward_slashes, say  # noqa: E402
import clips  # noqa: E402  (spelled_on_list: the one way a name is looked up in the backup's list of files)
import record_file  # noqa: E402  (a record read as "there", "not there" or "can't be read", never guessed)
import studio_file  # noqa: E402
from sneak_peeks import TOOL as STUDIO_TOOL  # noqa: E402
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

NUMBERED = re.compile(r"^(?P<prefix>.+?)_(?P<n>\d{4})_(?P<orig>.+)$")
# Nicole, v35 (section 7, items 7 and 8): renaming a shoot's folder renames the folder, nothing else. True brings back
# "everything gets renamed to match" for a Studio File that names photos for the shoot. (For the tests only, never a
# photographer's computer: STUDIO_FOLDER_RENAMES_FILES_FOR_TESTS=1 switches it on, so the earlier way, which is
# still here behind the switch and which the second copy's follow was proved on, stays under test.)
FOLDER_RENAMES_FILES = os.environ.get("STUDIO_FOLDER_RENAMES_FILES_FOR_TESTS") == "1"
KEEP_CAMERA_NAME = False       # a files rename gives Name_0001.CR2, as her page says it. True keeps the camera's own
                               # name inside the new one (Name_0001_IMG_4471.CR2). Either way the camera's name stays
                               # in the backup's records.
FILE_BASE_MAX = 60


def file_base(name):
    """What a photographer typed for their files, as a name every drive takes: letters, numbers, dashes and
    underscores; spaces and anything else become a dash; accents folded to plain letters (a file name with an
    accent is spelled two ways by two kinds of drive). "" when nothing usable is left."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", str(name or "")) if not unicodedata.combining(c))
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", plain).strip("-_")[:FILE_BASE_MAX].strip("-_")
    return this_computer.unreserved(base) if base else ""


def files_plan(in_folder, gone, base):
    """{a photo's place now: its new stem} for a files rename: Base_0001, Base_0002 ... in shooting order, each
    folder of the shoot (Photos, Videos, or the one flat folder) numbered on its own. Files that share a stem in
    one folder (a RAW and its JPEG) are one frame and share one number. A frame that already carries this base
    and a number keeps it, and new numbers go on after the highest, so the same rename asked twice, or asked again
    after a few photos were deleted, moves nothing it has already named."""
    frames = {}
    for p in in_folder:
        if p["file"] in gone:
            continue
        cur = Path(p["file"])
        frames.setdefault((inside(cur).parent.as_posix(), cur.stem.casefold()), []).append(p)
    kept = re.compile(r"^" + re.escape(base) + r"_(\d{4,})$")
    by_folder = {}
    for (folder, _), ps in frames.items():
        by_folder.setdefault(folder, []).append(ps)
    out = {}
    for folder, groups in by_folder.items():
        groups.sort(key=lambda ps: min((p.get("taken") or "", p.get("original") or p["file"]) for p in ps))
        used = set()
        for ps in groups:
            m = kept.match(Path(ps[0]["file"]).stem)
            if m and int(m.group(1)) not in used:
                used.add(int(m.group(1)))
                for p in ps:
                    out[p["file"]] = Path(p["file"]).stem
        n = max(used, default=0)
        for ps in groups:
            if ps[0]["file"] in out:
                continue
            n += 1
            cam = Path(ps[0].get("original") or ps[0]["file"]).stem
            for p in ps:
                out[p["file"]] = f"{base}_{n:04d}" + (f"_{cam}" if KEEP_CAMERA_NAME else "")
    return out


# ---------------------------------------------------------------- the backup's own records, read and saved whole   # T19, v26 drive safety
#
# Every record here used to be saved in place, so a full drive or a stop at the wrong instant left it empty: after
# that every rename and join of the backup ended in a crash, and the readers that swallow errors took the empty
# list of renames for "nothing was ever renamed". Now each is saved whole or not at all (record_file.write_whole,
# the same bytes as ever), the list of renames keeps its version before beside it (rename-log.prev.json), and a
# record that is there and can't be read stops the run in plain words before anything moves.
LOG = "rename-log.json"
RECORD_WORDS = {   # ours, drafts: plain, never a path
    "unreadable": ("I can't read this backup's own records right now, so I stopped. No photo was deleted or written "
                   "over. Tell the Assistant, and it will take a look."),
    "log_unreadable": ("I can't read this backup's list of renames right now, so I stopped. No photo was deleted or "
                       "written over. Tell the Assistant, and it will look at where the photos are."),
    "from_before": ("(My list of this backup's renames could not be read. The copy kept just before it matches where the "
                    "photos are, so I'm carrying on from that. The list that could not be read is kept.)"),
    "not_saved": ("I couldn't save my notes on the photos' drive, so nothing was renamed. The drive may be full or "
                  "unplugged. Check it, then try again."),
    "not_saved_midway": ("The rename stopped part way: I couldn't save my notes on the photos' drive. No photo was deleted "
                         "or written over. The drive may be full or unplugged. Check it, then try again, and I'll finish it."),
}


def stop(words):
    say("STOP: " + words)
    sys.exit(2)


def load(studio, name, required=True):
    """A record of the backup, as sort.load gives it (None when it is not there and not required). One that is there
    and can't be read ends the run in plain words: never a crash, and never taken for an empty one."""
    p = Path(studio) / name
    state, obj = record_file.look(p)
    if state == "ok":
        return forward_slashes(name, obj)
    if state == "missing":
        if required:
            sys.exit(f"STOP: {p} is missing. Run the earlier steps first.")
        return None
    say(f"  ({name} can't be read: {state})")
    stop(record_file.BUSY_WORDS if state == "busy" else RECORD_WORDS["unreadable"])


def save_record(path, obj, ensure_ascii=True, prev=False, moved=True):
    """Save one of the backup's records whole, with the bytes it always had. When the drive refuses, the record is
    as it was and the run ends in plain words; whatever had moved by then is on the log, and the next run finishes it."""
    try:
        record_file.write_whole(path, obj, prev=prev, ensure_ascii=ensure_ascii)
    except OSError as e:
        say(f"  ({Path(path).name} could not be saved: {e.__class__.__name__}: {e})")
        stop(RECORD_WORDS["not_saved_midway" if moved else "not_saved"])


def save_log(log_path, log, moved=True):
    """The list of renames, its version before kept. moved=False: the save made before the first file moves."""
    save_record(log_path, log, prev=True, moved=moved)


class LogUnreadable(OSError):
    """The list of renames is there and can't be read. str() is plain words."""


_SAID_BEFORE = []


def log_agrees(session, studio, log):
    """Does the drive look the way this version of the list of renames says? The version before is one save behind, so
    it may not know of the newest rename. The files of every rename it holds as unfinished are at one of their three
    places; and every other shoot's folder is there under the name on record, holding its photos, with nothing in
    it that looks like one of them under another name. Only looks; anything odd is False."""
    try:
        session, seen = Path(session), {}

        def names(folder):
            key = str(folder)
            if key not in seen:
                seen[key] = {this_computer.name_key(n) for n in this_computer.listing(folder) or ()}
            return seen[key]

        def there(rel):
            p = session / rel
            return this_computer.name_key(p.name) in names(p.parent)

        def strangers(files, known):
            """Is there anything in these files' folders of the same kinds, under a name this version doesn't know?"""
            kinds, known = {Path(f).suffix.lower() for f in files}, {this_computer.name_key(n) for n in known}
            return any(Path(n).suffix.lower() in kinds and n not in known for d in {(session / f).parent for f in files} for n in names(d))

        # a file that is nowhere: deleted since (theirs to), or renamed by a run this version knows nothing of? Then its
        # new name is a stranger in the folder, or the whole folder is under another name.
        waiting = [e for e in log["renames"] if not _finished_whole(e)]
        for e in waiting:
            moves = [m for m in e["moves"] if not m.get("gone") and not m.get("phantom")]
            at = [next((x for x in (m["to"], (top(m["to"]) / inside(m["from"])).as_posix(), m["from"]) if there(x)), None) for m in moves]
            here = [x for x in at if x]
            if moves and not here:
                return False
            if len(here) < len(moves) and strangers(here, [Path(m[k]).name for m in e["moves"] for k in ("from", "to")]):
                return False
        busy = {e.get("shoot") for e in waiting}
        photos = [p["file"] for p in load(studio, "index.json")["photos"] if p.get("original")]
        for s in load(studio, "shoots.json")["shoots"]:
            if not s.get("folder") or s["id"] in busy:
                continue
            if not there(s["folder"]):
                return False
            mine = [f for f in photos if this_computer.name_key(Path(f).parts[0]) == this_computer.name_key(s["folder"])]
            here = [f for f in mine if there(f)]
            if mine and not here:
                return False
            if len(here) < len(mine) and strangers(here, [Path(f).name for f in mine]):
                return False
        return True
    except (OSError, KeyError, IndexError, TypeError, AttributeError, ValueError, SystemExit):
        return False


def the_log(studio, session=None, look_only=False):
    """This backup's list of renames: a dict, or None when nothing was ever renamed here. Raises LogUnreadable (plain
    words, nothing changed, the file kept) when it is there and can't be read, or is gone while a version before is
    beside it; unless `session` is given and the version before agrees with the drive: then that is handed back,
    said once, and put back as the list (look_only: not put back). The list is written BEFORE files move, so the
    version before is never used on trust (as join_shoots.the_log)."""
    path = Path(studio) / LOG
    state, obj = record_file.look(path)
    if state == "ok":
        return obj
    pstate, pobj = record_file.look(record_file.prev_path(path), wait=0.3)
    if state == "missing" and pstate == "missing":
        return None
    if state == "busy":
        raise LogUnreadable(record_file.BUSY_WORDS)
    if pstate == "ok" and session is not None and log_agrees(session, studio, pobj):
        if not look_only:
            if not _SAID_BEFORE:
                _SAID_BEFORE.append(True)
                say(RECORD_WORDS["from_before"])
            try:
                record_file.write_whole(path, pobj, prev=True)      # (the bytes that could not be read are kept beside it)
            except OSError:
                pass
        return pobj
    raise LogUnreadable(RECORD_WORDS["log_unreadable"])


def log_readable(studio):
    """False when the list of renames is there and can't be read (or is gone with a version before beside it)."""
    try:
        the_log(studio)
        return True
    except OSError:
        return False


def on_disk(p):
    """True only when a file (or folder) by exactly this name, letter for letter, is in its folder. The drive
    may ignore upper and lower case, so Path.exists() says yes to "black-sand-beach_0001.CR2" when the file on
    disk is "Black-sand-beach_0001.CR2"; this does not. A Mac's older drives (Mac OS Extended) store an
    accented letter in pieces (the é of "Côte" as e plus an accent) and list it that way, so on a Mac the two
    spellings of the same letter count as the same; a PC's drives keep a name exactly as it was written."""
    try:
        names = os.listdir(p.parent)
    except OSError:
        return False
    if p.name in names:
        return True
    if this_computer.WINDOWS:  # unproven on a real PC
        return False
    want = unicodedata.normalize("NFC", p.name)
    return any(unicodedata.normalize("NFC", n) == want for n in names)


def top(rel):
    """The shoot's own folder, from a file's place in the records: the first folder on the way. A shoot with
    photos and clips keeps them in Photos and Videos inside it (Dustin, Nov 11), so a file's own folder is not
    always the shoot's; a shoot of one kind is flat, and this is then the file's folder, as it always was."""
    return Path(Path(rel).parts[0])


def inside(rel):
    """A file's place inside its shoot's folder: "Photos/Smith_0001_IMG_1.CR3", or just its name in a flat shoot."""
    return Path(*Path(rel).parts[1:])


def same_text(a, b):
    """Two paths spelled exactly alike, letter for letter. On a PC, Python's own path comparison ignores upper
    and lower case (as the drive does), which would hide a rename that only changes the case; this never does.
    On a Mac it is the same as comparing the paths, as before."""
    return Path(a).as_posix() == Path(b).as_posix()


def studio_wrote(sidecar):
    """True for a sidecar the Studio itself wrote (the sneak-peek keyword), by its own signature."""
    try:
        return STUDIO_TOOL in sidecar.read_text(errors="replace", encoding="utf-8")
    except OSError:
        return False


def peek_picture(studio, shoot_id, file):
    """Where the first-look picture of one picked photo is (N8, v26 drive safety): sneak_peeks.preview_path when it is
    there, else a folder of the shoot's own when the picture is in it, else the one place they all used to share.
    A Path whether or not the picture has been made."""
    try:
        import sneak_peeks
        if hasattr(sneak_peeks, "preview_path"):
            return Path(sneak_peeks.preview_path(Path(studio), shoot_id, file))
    except Exception:  # noqa: BLE001  (only a small picture: the shared place, as ever)
        pass
    name = Path(str(file)).stem + ".jpg"
    if shoot_id and Path(str(shoot_id)).name == str(shoot_id):
        own = Path(studio) / "sneak-peeks" / str(shoot_id) / name
        if own.is_file():
            return own
    return Path(studio) / "sneak-peeks" / name


def kept_by_another(studio, shoot, name):
    """Does another shoot of this backup keep a first-look picture of this name in a folder of its own?"""
    try:
        return any(d.name != str(shoot) and (d / name).is_file() for d in (Path(studio) / "sneak-peeks").iterdir() if d.is_dir())
    except OSError:
        return False


def carry_picture(studio, shoot_was, shoot_now, old, to, picks=()):
    """A first-look picture follows its photo from `old` to `to` (the records' places), from wherever it is: in the
    folder all shoots share it stays there, in a shoot's own folder it goes to (or stays in) the shoot's own folder.
    When another shoot's picture already has the new name, each goes into its own shoot's folder, so no shoot is ever
    shown another's photo and none is left without its own: a name kept in one shoot's own folder makes the shared one
    doubtful for every other shoot (sneak_peeks.preview_path). picks: the first-look list, which says whose the
    picture already there is. Never over a picture; a picture that can't be moved stays."""
    pics = Path(studio) / "sneak-peeks"
    src = peek_picture(studio, shoot_was, old)
    if not on_disk(src):
        return
    name = Path(to).stem + ".jpg"
    own = pics / str(shoot_now or "") / name
    alone = src.parent != pics or (own.parent != pics and kept_by_another(studio, shoot_now, name))
    places = [own] if alone else [pics / name] + ([own] if own.parent != pics else [])
    for dst in places:
        if same_text(src, dst):
            return
        if dst.exists() and not case_twin(src, dst):
            if dst.parent == pics:
                to_its_own_shoot(studio, dst, shoot_now, picks)
            continue
        try:
            dst.parent.mkdir(exist_ok=True)
            this_computer.rename(src, dst)
        except OSError:  # only the report's small copy; the photo and its record matter, and they move on
            pass
        return


def to_its_own_shoot(studio, picture, not_this, picks):
    """The picture in the shared folder whose name another shoot's photo is about to take goes into the folder of the
    shoot it belongs to, when the first-look list says which one that is. Never over a picture; otherwise it stays."""
    key = _fold(picture.stem)
    owner = next((str(p["shoot"]) for p in picks if isinstance(p, dict) and p.get("shoot") and str(p["shoot"]) != str(not_this)
                  and _fold(Path(str(p.get("file") or "")).stem) == key and Path(str(p["shoot"])).name == str(p["shoot"])), None)
    dst = picture.parent / owner / picture.name if owner else None
    if dst is None or dst.exists():
        return
    try:
        dst.parent.mkdir(exist_ok=True)
        this_computer.rename(picture, dst)
    except OSError:     # only the report's small copy: it stays where it is
        pass


def follow_sneak_peeks(studio, new_path):
    """After a rename, the sneak-peeks list and their report previews follow the photos to their new names."""
    pj = studio / "sneak-peeks.json"
    if not pj.exists():
        return
    try:
        d = json.loads(pj.read_text(encoding="utf-8"))
    except ValueError:
        return
    changed = False
    for pk in d.get("picks", []):
        to = new_path.get(pk.get("file"))
        if not to:
            continue
        carry_picture(studio, pk.get("shoot"), pk.get("shoot"), pk["file"], to, d["picks"])
        pk["file"] = to
        changed = True
    if changed:
        save_record(pj, d, ensure_ascii=False)


def edit_files(names):
    """T13: {a photo's whole name, folded: [the files called that name plus one more ending]} from a folder's
    listing: "IMG_4472.JPG" -> ["IMG_4472.JPG.dop"]. One ending only, and never a hidden file."""
    out = {}
    for n in sorted(names):
        head, dot, ending = n.rpartition(".")
        if dot and ending and "." in head.lstrip(".") and not n.startswith("."):
            out.setdefault(_fold(head), []).append(n)
    return out


def case_twin(a, b, names=None):
    """a and b are the same path apart from upper and lower case AND one entry on the drive: the same file, and
    renaming one to the other just changes the letters. The drive is asked, never the spelling alone (D21, v26
    drive safety): on a drive that tells capitals apart, "garcia_0001.JPG" and "Garcia_0001.JPG" can be two
    files, and then one is never renamed onto the other (a rename there replaces what it lands on without a
    word). `names`: their folder's listing when the caller has it (this_computer.listing); else it is listed
    here, once. A run that asks about many files uses Listed, below, which lists each folder once."""
    if same_text(a, b) or Path(a).as_posix().lower() != Path(b).as_posix().lower():
        return False
    return this_computer.same_entry(a, b, names)


class Listed:
    """The exact names in each folder a run looks at, listed ONCE per folder per run (this_computer.listing) and
    kept in step with the run's own renames, so "are these two spellings one file?" is answered for every file
    of a capitals-only rename of 4,000 photos from one listing, not 4,000 (D21, v26 drive safety)."""

    def __init__(self):
        self.names, self.folds = {}, {}

    @staticmethod
    def fold(name):
        return this_computer.name_key(name).casefold()

    def of(self, folder):
        """This folder's names as the drive lists them (a set), or None when it can't be listed."""
        key = str(folder)
        if key not in self.names:
            names = this_computer.listing(folder)
            self.names[key] = names
            groups = {}
            for n in names or ():
                groups.setdefault(self.fold(n), set()).add(n)
            self.folds[key] = groups
        return self.names[key]

    def twin(self, a, b):
        """case_twin(a, b), from this run's one listing of their folder."""
        a, b = Path(a), Path(b)
        if same_text(a, b) or a.as_posix().lower() != b.as_posix().lower():
            return False
        names = self.of(a.parent)
        if names is None:
            return False
        group = self.folds[str(a.parent)].get(self.fold(a.name), ())
        if len(group) == 1:
            return True         # one entry on the drive answers to this name, however it is spelled
        return bool(group) and this_computer.same_entry(a, b, names)

    def moved(self, a, b):
        """This run renamed a to b: the listing it holds says so too."""
        for path, there in ((Path(a), False), (Path(b), True)):
            key = str(path.parent)
            if self.names.get(key) is None:
                continue
            group = self.folds[key].setdefault(self.fold(path.name), set())
            if there:
                self.names[key].add(path.name)
                group.add(path.name)
            else:
                self.names[key].discard(path.name)
                group.discard(path.name)


# A photo of the backup that is no longer in its shoot's folder (deleted or moved by hand since: ordinary
# culling) is theirs to have removed. It is left out of a rename and said plainly, never a reason to stop
# (Nov 23 review: one culled photo stopped the rename part way and then jammed every rename and join of that
# backup for good). Its record stays as it was. Kept here by shoot id, between the plan and the log.
GONE = {}
GONE_WORDS = ("  ({n} of this shoot's photos {is_} no longer in its folder (deleted or moved since the backup); "
              "left out, the rest {are} renamed.)")


def on_record(files):
    """Looks a file up in the backup's own list of files: under the very name asked for, else (T15, v26 drive safety)
    under the one entry that is the same name with its accents spelled another way: a Mac OS Extended drive hands
    "Séance Zoë" back in pieces, the card had it whole, and every rename and join of such a shoot was refused for
    want of a record that was there. Two entries it could be: none (never a guess)."""
    on_list = clips.spelled_on_list(files)
    return lambda name: files.get(on_list(name))


def plan_rename(session, studio, shoot_id, new_name, files_base=None):
    """The plan for one shoot. With files_base: its FILES take that name and a running number and the folder is
    left alone. Without: its FOLDER takes new_name and the files keep their names."""
    manifest = load(studio, "manifest.json")
    index = load(studio, "index.json")
    sh = load(studio, "shoots.json")
    shoot = next((s for s in sh["shoots"] if s["id"] == shoot_id), None)
    if not shoot:
        sys.exit(f"STOP: no shoot {shoot_id} in shoots.json.")
    if not shoot.get("folder"):
        sys.exit(f"STOP: {shoot_id} has not been sorted yet; run sort.py first.")
    old_folder = Path(shoot["folder"])
    if len(old_folder.parts) != 1:
        sys.exit(f"STOP: {shoot_id}'s folder is recorded as {old_folder}, which is not a shoot folder I made. Nothing renamed.")
    load(studio, "groups.json"), load(studio, "names.json", required=False)      # T19: read after the files move, so known to be readable before
    # their naming, from the Studio File: folder pattern, and whether photos keep their frame names
    naming = studio_file.load().get("naming", {})
    if studio_file.cant_read():         # T20: settings that can't be read are never "no settings"
        stop(studio_file.CANT_READ)
    keep_names = bool(files_base) or not FOLDER_RENAMES_FILES or studio_file.camera_names(naming)
    in_folder = [p for p in index["photos"] if old_folder in Path(p["file"]).parents and p.get("original")]
    shoot_date = min((p["taken"] for p in in_folder if p.get("taken")), default=None)
    new_folder = Path(safe_folder(studio_file.render(naming, new_name, shoot_date)) if naming.get("folder_pattern") and shoot_date else safe_folder(new_name))
    if files_base:
        new_folder = old_folder
    prefix = prefix_for(new_name)
    if not (session / old_folder).is_dir():
        sys.exit(f"STOP: the folder {old_folder} is not there. Nothing renamed.")
    if not same_text(new_folder, old_folder) and (session / new_folder).exists() and not case_twin(session / old_folder, session / new_folder):
        sys.exit(f"STOP: a folder named {new_folder} already exists. Nothing renamed.")

    files = manifest["files"]
    recorded = on_record(files)
    listings = {}

    def names_in(folder):
        """The names in one folder of the shoot, by their lower-case spelling (read once per folder)."""
        if folder not in listings:
            try:
                listings[folder] = {n.lower(): n for n in os.listdir(session / folder)}
            except OSError:
                listings[folder] = {}
        return listings[folder]

    moves = []
    planned_sidecars = set()   # one sidecar is planned once, however many photos share its stem (a RAW and its JPEG)
    photo_places = {_fold(p["file"]) for p in in_folder}
    edits_in = {}              # T13: each folder's edit files, by the photo they belong to (read once per folder)
    gone = GONE[shoot_id] = [p["file"] for p in in_folder if not on_disk(session / p["file"])]
    stems = files_plan(in_folder, gone, files_base) if files_base else {}
    for p in in_folder:
        cur = Path(p["file"])
        if p["file"] in gone:
            continue
        into = new_folder / inside(cur).parent   # the same place inside the shoot (Photos, Videos, or the top)
        rec = recorded(p["original"])
        if not rec or not rec.get("sha256"):
            sys.exit(f"STOP: no verified record for {p['original']}. Nothing renamed.")
        if files_base:
            # this shoot's files take the name they typed and a running number; the folder is left alone
            stem = stems[p["file"]]
            new = into / (stem + cur.suffix)
            sidecar_name = lambda ext, stem=stem: stem + ext  # noqa: E731
        elif keep_names:
            # photos keep the names they have; only the folder changes
            new = into / cur.name
            sidecar_name = lambda ext: cur.with_suffix(ext).name  # noqa: E731
        else:
            m = NUMBERED.match(cur.name)
            if not m:
                sys.exit(f"STOP: {cur.name} is not in the sorter's naming; will not guess. Nothing renamed.")
            new = into / f"{prefix}_{m['n']}_{m['orig']}"
            sidecar_name = lambda ext, m=m: f"{prefix}_{m['n']}_{Path(m['orig']).stem}{ext}"  # noqa: E731
        moves.append({"from": p["file"], "to": new.as_posix(), "original": p["original"], "sha256": rec["sha256"]})
        # the sidecar, if the sorter brought one along: once, by the record the backup verified
        # (the drive ignores upper and lower case, so .xmp and .XMP on disk are one file)
        for ext in (".xmp", ".XMP"):
            sc = cur.with_suffix(ext)
            so = Path(p["original"]).with_suffix(ext).as_posix()
            if recorded(so) and (session / sc).exists():
                if sc.as_posix().lower() in planned_sidecars:
                    break
                planned_sidecars.add(sc.as_posix().lower())
                if not recorded(so).get("sha256"):
                    sys.exit(f"STOP: no verified record for {so}. Nothing renamed.")
                moves.append({"from": sc.as_posix(), "to": (into / sidecar_name(ext)).as_posix(),
                              "original": so, "sha256": recorded(so)["sha256"]})
                break
        else:
            # a sidecar the Studio wrote itself (the sneak-peek keyword) is not in the backup's records;
            # it travels along too, checked against its own hash, so Lightroom keeps pairing it with the photo.
            # Found by name regardless of case, since an older rename could leave its case behind the photo's.
            # (Nov 23: a sidecar their own editing program wrote since the backup travels the same way, so it keeps
            # its photo's name; before, it stayed behind under the old name. Marked "theirs" in the log.)
            found = names_in(cur.parent).get((cur.stem + ".xmp").lower())
            if found:
                sc = cur.parent / found
                if (session / sc).is_file() and sc.as_posix().lower() not in planned_sidecars:
                    planned_sidecars.add(sc.as_posix().lower())
                    ours = studio_wrote(session / sc)
                    moves.append({"from": sc.as_posix(), "to": (into / sidecar_name(Path(found).suffix)).as_posix(),
                                  "original": None, "sha256": sha256_of(session / sc), **({"studio": True} if ours else {"theirs": True})})
        if new.name != cur.name:
            # T13 (v26 drive safety): what other editing programs keep beside a photo under its WHOLE name plus one
            # more ending (IMG_4472.JPG.dop, IMG_4472.CR3.xmp, IMG_4472.CR3.pp3). When the photo's own name
            # changes they take the new one with it, checked by their own hash, as the sidecars above do; left
            # behind, the program no longer finds its edit. (A rename of the folder alone changes no name: they
            # are simply in the folder that moves, and the plan and the log are what they always were.)
            if cur.parent not in edits_in:
                edits_in[cur.parent] = edit_files(names_in(cur.parent).values())
            for found in edits_in[cur.parent].get(_fold(cur.name), []):
                sc = cur.parent / found
                if _fold(sc) in photo_places or sc.as_posix().lower() in planned_sidecars or not (session / sc).is_file():
                    continue            # (one of the backup's own photos that happens to be called that is a photo)
                planned_sidecars.add(sc.as_posix().lower())
                moves.append({"from": sc.as_posix(), "to": (into / (new.name + found[len(found.rpartition(".")[0]):])).as_posix(),
                              "original": None, "sha256": sha256_of(session / sc), "theirs": True})
    if not moves:
        sys.exit(f"STOP: no sorted photos found in {old_folder}. Nothing renamed.")
    if gone:
        say(GONE_WORDS.format(n=len(gone), is_="is" if len(gone) == 1 else "are", are="are"))
    dests = [x["to"].lower() for x in moves]
    if len(set(dests)) != len(dests):
        sys.exit("STOP: two files would get the same new name. Nothing renamed.")
    # nothing may be in the way before the first move happens, so a rename never stops halfway
    listed = Listed()   # D21: each folder listed once, and every file's answer comes from that list
    for x in moves:
        to_name, from_name = Path(x["to"]).name, Path(x["from"]).name
        if to_name.lower() != from_name.lower() and to_name.lower() in names_in(Path(x["from"]).parent):
            if files_base:
                sys.exit("STOP: " + FILES_WORDS["taken"].format(name=to_name))
            sys.exit(f"STOP: {to_name} is already in {Path(x['from']).parent}. Nothing renamed.")
        if to_name != from_name and to_name.lower() == from_name.lower():
            # D21: only the capitals change. On most drives the two spellings are one file. On a drive that tells
            # capitals apart a file under the new spelling is ANOTHER file, theirs, and the rename would replace
            # it: a file in the way, found before the first move, as any other is.
            here = session / x["from"]
            if listed.of(here.parent) is not None and not listed.twin(here, here.with_name(to_name)):
                if files_base:
                    sys.exit("STOP: " + FILES_WORDS["taken"].format(name=to_name))
                sys.exit(f"STOP: {to_name} is already in {Path(x['from']).parent}. Nothing renamed.")
    if files_base:
        # ... and no photo may land beside a stranger: a file already in the folder under the new STEM that is not
        # one of this rename's own (a sidecar left behind by a photo that was culled, Smith_0001.xmp, would be
        # paired with the new Smith_0001.JPG by Lightroom). Found before the first move (review of Dec 1).
        ours = {x["from"].lower() for x in moves}
        by_stem = {}
        for folder in {Path(x["from"]).parent for x in moves}:
            for low, real in names_in(folder).items():
                by_stem.setdefault((folder.as_posix().lower(), Path(low).stem), []).append(real)
        for x in moves:
            if Path(x["to"]).name.lower() == Path(x["from"]).name.lower():
                continue
            folder = Path(x["from"]).parent
            for real in (by_stem.get((folder.as_posix().lower(), Path(x["to"]).stem.lower()), [])
                         # T13: nor beside an edit file an earlier photo left under that whole name (Smith_0001.JPG.dop)
                         + by_stem.get((folder.as_posix().lower(), Path(x["to"]).name.lower()), [])):
                if (folder / real).as_posix().lower() not in ours:
                    sys.exit("STOP: " + FILES_WORDS["taken"].format(name=real))
    if same_text(new_folder, old_folder) and all(Path(x["to"]).name == Path(x["from"]).name for x in moves):
        return shoot, old_folder, new_folder, []
    # on a PC, a place longer than File Explorer can open would stop the rename part way: found now, before anything
    # moves. Three kinds of place: the new folder; each photo's new name in it; and, since the folder takes its new
    # name first, each photo's old name inside the renamed folder, where every photo sits for a moment (a longer
    # folder with a shorter prefix can pass the first two and fail there).
    long = [x["to"] for x in moves if this_computer.path_too_long(session / x["to"])]
    if not same_text(new_folder, old_folder):
        long += [(new_folder / inside(x["from"])).as_posix() for x in moves
                 if this_computer.path_too_long(session / new_folder / inside(x["from"]))]
    if this_computer.path_too_long(session / new_folder, folder=True):
        long.insert(0, new_folder.as_posix())
    # the report's small copies of the sneak peeks take the photos' new names too (follow_sneak_peeks), inside the
    # backup's records, which sit deeper than the photos: the Assistant's own files, held to what Python can make
    if this_computer.WINDOWS:  # unproven on a real PC
        to_of = {x["from"]: x["to"] for x in moves}
        try:
            picks = json.loads((studio / "sneak-peeks.json").read_text(encoding="utf-8")).get("picks", [])
        except (OSError, ValueError):
            picks = []
        for pk in picks:
            to = to_of.get(pk.get("file"))
            pic = peek_picture(studio, pk.get("shoot"), pk.get("file")).with_name(Path(to).stem + ".jpg") if to else None
            if pic and this_computer.records_path_too_long(pic):
                long.append(pic.name)
    if long:
        say(f"  too long for this {this_computer.COMPUTER}: {long[0]}" + (f" (and {len(long) - 1} more)" if len(long) > 1 else ""))
        sys.exit(f"STOP: the new name would make a photo's place longer than {this_computer.FILES_APP} can open "
                 "(260 characters, counting the drive and every folder on the way). Nothing renamed. A shorter name fixes it.")
    return shoot, old_folder, new_folder, moves


def apply(session, studio, shoot, old_folder, new_folder, moves, new_name, dry, files_base=None):
    """Carry a plan out. files_base: a files rename (the folder and the shoot's name are left exactly as they are)."""
    if not moves:
        if files_base:
            say(f"{shoot['id']}: " + FILES_WORDS["already"].format(base=files_base))
        else:
            say(f"{shoot['id']} is already named \"{new_name}\". Nothing to do.")
        return
    if files_base:
        moves = [m for m in moves if not same_text(m["from"], m["to"])]     # a file that already has its name is left out
        say(f"{shoot['id']}: the files in {old_folder}/ take the name {files_base}   {len(moves)} files")
    else:
        say(f"{shoot['id']}: \"{shoot.get('name') or shoot.get('suggested')}\"  ->  \"{new_name}\"")
        say(f"  {old_folder}/  ->  {new_folder}/   {len(moves)} files")
    say(f"  e.g. {Path(moves[0]['from']).name}  ->  {Path(moves[0]['to']).name}")
    if dry:
        say("  Dry run. Nothing renamed.")
        return
    full = studio_file.own_disk_full()      # N16: the editing queue and Your backups could not be told, so nothing moves
    if full:
        say("STOP: " + full)
        sys.exit(2)
    log_path = studio / "rename-log.json"
    try:
        log = the_log(studio, session) or {"renames": []}       # T19: never a fresh list saved over one that can't be read
    except LogUnreadable as e:
        stop(str(e))
    entry = {"shoot": shoot["id"], "from_name": shoot.get("name"), "to_name": new_name,
             "started": datetime.now().isoformat(timespec="seconds"), "moves": moves, "verified": 0, "problems": []}
    if files_base:
        entry["files_only"], entry["file_base"] = True, files_base   # the folder and the shoot's name are not this entry's
    if GONE.get(shoot["id"]):
        entry["gone"] = list(GONE[shoot["id"]])     # photos no longer in the folder when this rename was planned
    note_kits(session, entry, {old_folder.as_posix()})    # ours (kit points): written down with the moves, before the first one
    t0 = time.time()
    # each file's identity on the drive before anything moves: a rename never rewrites bytes, so the
    # same inode, size and modified time at the new name proves it is the same file. (D12, v26 drive safety: taken
    # before the log is first written, so it is on record with the moves. Before, it was only in memory until the
    # moves were done, and a rename that was cut off had nothing to prove its files by but a full read, which a
    # photo they had edited since the backup can never pass. The finished log's bytes are what they were.)
    for m in moves:
        try:
            st = os.stat(session / m["from"])
            m["ident"] = [st.st_ino, st.st_size, st.st_mtime_ns]
        except OSError:
            m["ident"] = None
    log["renames"].append(entry)
    save_log(log_path, log, moved=False)        # on record before anything moves
    folder_moved = same_text(new_folder, old_folder)
    listed = Listed()   # D21: "is that other spelling this very file?" from one listing per folder, kept in step
    try:
        if not folder_moved:
            this_computer.rename(session / old_folder, session / new_folder)  # one atomic move of the whole folder
            folder_moved = True
        for m in moves:
            src = session / new_folder / inside(m["from"])
            dst = session / m["to"]
            if dst.exists() and not same_text(src, dst) and not listed.twin(src, dst):
                entry["problems"].append(f"{m['to']} already exists; not overwritten")
                break
            if not same_text(src, dst):
                try:
                    this_computer.rename(src, dst)  # when only the letters' case changes, this changes just that
                except FileExistsError:  # a PC refuses a name that is there (a Mac is checked just above); unproven on a real PC
                    entry["problems"].append(f"{m['to']} already exists; not overwritten")
                    break
                listed.moved(src, dst)
            m["moved"] = True
            _cut_for_tests("after-first-move")
    except this_computer.HeldOpen as e:
        if nothing_moved(session, old_folder, new_folder, moves):
            # T36: on a PC "something has it open" stops the folder before anything moved. The same words as ever
            # (close it, run it again: the same command plans the rename afresh); nothing else waits on it.
            refuse(log, log_path, entry, e.words, e)
            say(f"  the {this_computer.COMPUTER} would not rename {Path(e.src).name} ({e.cause}). Nothing was moved.")
            say(e.words)
            sys.exit(1)
        stopped(session, studio, log, log_path, entry, e, new_folder, moves, folder_moved)
    except OSError as e:
        if nothing_moved(session, old_folder, new_folder, moves):       # T36: refused, not cut off
            words = REFUSE_WORDS["files" if files_base else "folder"]
            refuse(log, log_path, entry, words, e)
            sys.exit("STOP: " + words)
        failed(session, studio, log, log_path, entry, e, new_folder, moves, folder_moved)
    save_log(log_path, log)
    say(f"  renamed in {time.time() - t0:.0f} s; checking every file is the same file it was...")
    t1 = time.time()
    hashed = 0
    for m in moves:
        dst = session / m["to"]
        if not on_disk(dst):
            entry["problems"].append(f"after the rename, {m['to']} is not there")
            continue
        same = False
        if m.get("ident") and m["ident"][0]:  # a drive that numbers no file (0) proves nothing by it
            st = os.stat(dst)
            same = [st.st_ino, st.st_size, st.st_mtime_ns] == m["ident"]
        if not same:  # could not prove it by identity: read it in full. Never a pass without one or the other.
            if not m["sha256"]:
                entry["problems"].append(f"no hash to check against: {m['to']}")
                continue
            if sha256_of(dst) != m["sha256"]:
                if not (m.get("theirs") and dst.is_file()):
                    entry["problems"].append(f"hash mismatch after the rename: {m['to']}")
                    continue
                m["saved_again"] = True   # their own sidecar, saved again by their editing program meanwhile: theirs
            hashed += 1
        entry["verified"] += 1
    entry["hashed_in_full"] = hashed
    say(f"  {entry['verified']} of {len(moves)} checked in {time.time() - t1:.0f} s" + (f" ({hashed} read in full)" if hashed else ""))

    write_records(session, studio, shoot["id"], new_folder, moves, None if files_base else new_name)
    entry["finished"] = datetime.now().isoformat(timespec="seconds")
    if not files_base:
        entry["queue_told"] = False     # R5: owed from the moment it is on record as finished (queue_told_now takes it off)
    save_log(log_path, log)
    _cut_for_tests("before-kits")
    if tell_kits(session, studio, entry):     # ours (kit points): problem or not, the files are where the records say
        save_log(log_path, log)
    if not files_base and update_queue(session, studio, shoot["id"], new_name, new_folder):     # (the same: problem or not)
        queue_told_now(log, log_path, entry)    # not told (N16): the next rename, join or register of this backup tells it
    if entry["problems"]:
        say("  PROBLEMS (every move is in rename-log.json):")
        for p in entry["problems"][:10]:
            say(f"    - {p}")
        sys.exit(1)
    if files_base:
        # how many photos and video clips took the name (their sidecars travel along and are not counted)
        say(f"  RENAMED {sum(1 for m in moves if m.get('original') and Path(m['from']).suffix.lower() != '.xmp')}")
    say("  All done.")   # a second copy follows once, after the last rename of this run (work() -> mirror_follows)


FILES_WORDS = {   # ours, drafts: what a files rename says when it changes nothing (plain, never a path)
    "taken": ("Another file in this shoot's folder is already called {name}, so nothing was renamed. "
              "Pick a different name for your files."),
    "already": "the files are already named {base}. Nothing to do.",
    "no_name": "Type a name for your files first. Letters and numbers work best.",
    # a post kit made from this shoot reads these very files, and knows each photo by its name (its reel and its
    # slides are numbers on that list): new names would empty them. So the names stay (ours, a draft).
    "has_kit": ("You already made a post kit from these photos, and it knows each one by its file name. "
                "So the file names stay as they are, and nothing was renamed."),
}

# T36 and T35 (v26 drive safety). A rename the drive refuses before anything has moved (a locked folder) used to stay
# in the log as "cut off", so every later rename or join of ANY shoot of that backup tried it again first and
# stopped on it, for good. It is now on record as REFUSED: the reason is said, once, and nothing waits on it. The
# entry is finished with no moves of its own ("moves" is empty; what was planned is kept under "refused_moves"),
# so everything that reads this log, whichever part of the Assistant or an older one, sees nothing to finish or follow.
REFUSE_WORDS = {   # ours, drafts: plain, never a path
    "folder": ("The folder would not take the new name, so nothing was renamed and every photo is where it was. "
               "If the folder or its drive is locked, unlock it and try again."),
    "files": ("The files would not take their new names, so nothing was renamed and every photo is where it was. "
              "If the folder or its drive is locked, unlock it and try again."),
    "in_way": ("There is already another folder called {folder}, so {old} keeps the name it has and nothing in it was "
               "renamed. Pick another name for it."),
    "empty": "None of the photos of {old} are in its folder now, so it keeps the name it has and nothing was renamed.",
    "not_its_folder": ("An earlier rename of {old} was cut off, and the folder called {folder} doesn't hold its photos. "
                       "Nothing was changed. Tell the Assistant, and it will look at where the photos are."),
}
REFUSED_NOW = []        # what this run dropped as refused while finishing earlier work (join_shoots.py --finish says it last)


def nothing_moved(session, old_folder, new_folder, moves):
    """True only when the drive itself shows that a rename that failed moved nothing: no move is marked, the shoot's
    folder is there under its old name, and its files are in it under their old ones. A drive that can't be
    looked at is False: that rename stays unfinished, as before."""
    if any(m.get("moved") for m in moves):
        return False
    if not same_text(new_folder, old_folder):
        return on_disk(session / old_folder) and any(on_disk(session / m["from"]) for m in moves)
    return on_disk(session / moves[0]["from"]) and not on_disk(session / moves[0]["to"])


def refuse(log, log_path, entry, words, e=None):
    """Put a rename that moved nothing on record as refused, with the reason (see REFUSE_WORDS)."""
    when = datetime.now().isoformat(timespec="seconds")
    entry["refused"] = {"when": when, "why": words, **({"detail": f"{e.__class__.__name__}: {e}"} if e else {})}
    entry["refused_moves"], entry["moves"] = entry["moves"], []
    entry["problems"], entry["verified"] = [], 0
    entry.pop("kits", None)         # (no post kit has anything to follow)
    entry["finished"] = when
    save_log(log_path, log)


def whose_folder(session, studio, entry, real, old_folder, new_folder):
    """T35. A rename was cut off and a folder by its NEW name is there. Is it this shoot's own, already moved, or
    somebody else's (made by hand, or another backup's shoot given the same name)? Never told by the name:
      "moved"    it holds at least one of this shoot's files, by its identity on the drive or read in full against
                 the backup's fingerprint (or this backup's records already say the shoot is in it, and it is not
                 under the old name)
      "in_way"   the shoot is still in its old folder, and this is another one
      "unsure"   neither can be shown: nothing may be changed on a guess"""
    rows = [m for m in real if not m.get("gone")]
    if not rows:
        return "moved"
    here_old = on_disk(session / old_folder)

    def in_new(m):
        return (session / new_folder / inside(m["from"]), session / m["to"])

    def is_it(path, m):
        try:
            st = os.stat(path)
        except OSError:
            return False
        return bool(m.get("ident") and m["ident"][0]) and [st.st_ino, st.st_size, st.st_mtime_ns] == m["ident"]

    def reads_as(path, m):
        try:
            return bool(m.get("sha256")) and path.is_file() and sha256_of(path) == m["sha256"]
        except OSError:
            return False

    # Identity first (instant). A folder is renamed in one step, so one of this shoot's own files in the new folder
    # means it moved, whatever is in a folder of the old name now (made again by hand, a photo dragged back into
    # it): asked first, or the rest of the shoot would be left out of the records.
    if any(is_it(p, m) for m in rows for p in in_new(m)):
        return "moved"
    if here_old and any(is_it(session / m["from"], m) for m in rows):
        return "in_way"
    # Reading in full only when no file has an identity that says. The bytes alone can't tell the shoot from a second
    # backup of the same card, so with matches in both the shoot is where more of its files are; as many in each: in the old one.
    if any(reads_as(p, m) for m in rows for p in in_new(m)):
        if here_old and any(reads_as(session / m["from"], m) for m in rows):
            olds = sum(1 for m in rows if on_disk(session / m["from"]))
            return "moved" if sum(1 for m in rows if any(on_disk(p) for p in in_new(m))) > olds else "in_way"
        return "moved"
    if here_old and any(reads_as(session / m["from"], m) for m in rows):
        return "in_way"
    if here_old:
        named_old = any(on_disk(session / m["from"]) for m in rows)
        return "in_way" if named_old and not any(on_disk(p) for m in rows for p in in_new(m)) else "unsure"
    try:
        recorded = next((s.get("folder") for s in load(studio, "shoots.json")["shoots"] if s["id"] == entry["shoot"]), None)
    except (Exception, SystemExit):  # noqa: BLE001
        recorded = None
    return "moved" if recorded and same_text(recorded, new_folder) else "unsure"


# A post kit made from a backed-up shoot (the editing queue's Make posts from this shoot) can leave its photos where
# they are: in the shoot's own folder (a JPEG shooter) or a folder inside it. Two things follow (review of v12):
#   the shoot's FOLDER is renamed   the kit is told where its photos went (follow_kits): only "photos_dir" in the
#                                   kit's own record changes, and only when the photos are really there
#   the shoot's FILES are renamed   refused while a kit reads those very files (FILES_WORDS["has_kit"]).
#                                   False: renamed anyway, and the kit's numbers start again. Theirs to confirm.
KIT_KEEPS_FILE_NAMES = True


def kits_of(studio):
    """Every post kit made from a shoot of this backup: [(the kit's folder, its record)]. Only read. No content
    folder, a drive unplugged, an odd record: that kit is simply not seen."""
    out = []
    try:
        import posts
        from where import locate
        h = posts.home()
        for k in (posts.kits(h) if h else []):
            d = Path(k["path"])
            try:
                rec = json.loads((d / ".kit" / "kit.json").read_text(encoding="utf-8"))
                if not isinstance(rec, dict) or not rec.get("night") or not isinstance(rec.get("shoot_id"), str):
                    continue
                if this_computer.same_place(locate(rec["night"])[1], studio):
                    out.append((d, rec))
            except (SystemExit, OSError, ValueError):
                continue
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    return out


def kit_reads(session, studio, shoot_id, moves):
    """Does a post kit made from this shoot read its photos from a folder whose files this rename would rename?"""
    folders = {(session / m["from"]).parent for m in moves if not same_text(m["from"], m["to"])}
    for _, rec in kits_of(studio):
        pd = rec.get("photos_dir")
        if rec.get("shoot_id") == shoot_id and isinstance(pd, str) and pd:
            if any(this_computer.same_place(pd, f) for f in folders):
                return True
    return False


def follow_kits(session, studio):
    """After a shoot's folder was renamed: a post kit made from that shoot, whose photos were left in the shoot's
    folder (or a folder inside it), is told the folder's new name. Only "photos_dir" in the kit's own record, under
    the kit's own lock; only when the place on record is gone, it was inside a folder this shoot used to have
    (the rename log says which), and the same place under the shoot's folder of today is there. Nothing of theirs
    is touched. Run again it changes nothing, so a rename cut off before this is put right by the next run.
    Never stops a rename: that is done."""
    try:
        kits = kits_of(studio)
        if not kits:
            return
        log = load(studio, "rename-log.json", required=False) or {}
        had = {}
        for e in log.get("renames", []):
            if e.get("files_only") or not e.get("moves"):
                continue
            had.setdefault(e.get("shoot"), set()).add(top(e["moves"][0]["from"]).as_posix().lower())
        now = {x["id"]: x.get("folder") for x in load(studio, "shoots.json")["shoots"]}
        base = Path(session).resolve()
        for kit, rec in kits:
            sid, pd = rec.get("shoot_id"), rec.get("photos_dir")
            if not isinstance(pd, str) or not pd or not now.get(sid) or sid not in had or Path(pd).is_dir():
                continue
            try:
                rel = Path(pd).resolve().relative_to(base)
            except (ValueError, OSError):
                continue
            if not rel.parts or rel.parts[0].lower() not in had[sid]:
                continue
            # (the place is spelled the way the kit's record spells it: the same folders up to the shoot's own)
            above = Path(pd).parents[len(rel.parts) - 1] if len(Path(pd).parts) > len(rel.parts) else Path(session)
            new = above / now[sid] / Path(*rel.parts[1:]) if len(rel.parts) > 1 else above / now[sid]
            if not new.is_dir():
                continue
            import kit as kit_mod

            def change(r, new=new, pd=pd):
                if r.get("photos_dir") == pd:
                    r["photos_dir"] = str(new)
                    r.setdefault("photos_dir_before", []).append(pd)
                    del r["photos_dir_before"][:-12]
            kit_mod.update_rec(kit, change)
            say("  The post kit made from this shoot now reads its photos from the renamed folder.")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"  (the post kit made from this shoot could not be told about the new folder just now: {e.__class__.__name__})")


# ---------------------------------------------------------------- post kits that POINT   # ours (kit points)
#
# A post kit made by the box points at each photo and video where it is (kit_points.py), and that can be inside a
# shoot folder of a backup: a JPEG shooter's photos, the clips, an Exports folder they made in there.
#   the shoot's FOLDER is renamed, or shoots are joined   every kit that pointed at one of those files follows it
#                  (kit_points.follow: only the very same file, by its size and first megabyte)
#   the shoot's FILES are renamed                         refused while a kit points at one of those very files
# Looked for before the first move and noted in the same log as the moves ("kits": {"waiting": true}), so a rename
# cut off before the kits were told, or a kit that could not be read at that moment, is put right by the next
# rename or join of this backup. Where no kit points into the shoot nothing is noted and nothing is different.
# Only a kit's own record is ever written, by kit_points; nothing of theirs is touched.

POINT_WORDS = {   # ours, drafts: plain, never a path
    "followed": 'The post kit "{kit}" follows its {n} to where they are now.',
    "followed_one": 'The post kit "{kit}" follows its {n} to where it is now.',
    "not_sure": ('{n} in your post kits had been saved again since you added them, so they did not follow. '
                 "Add them to the post kit again."),
    "unread": ('The Assistant can\'t read the post kit "{kit}" right now, so it may not know where its photos went. '
               "If it can't find them, open it and press Find my photos."),
    "away": ("Your post kits are on a drive that isn't plugged in, so the Assistant couldn't check whether one uses "
             "these photos. If one can't find its photos later, open it and press Find my photos."),
    "files_unread": ('The Assistant can\'t read the post kit "{kit}" right now, and it may use these photos. '
                     "So the file names stay as they are, and nothing was renamed."),
    "files_away": ("Your post kits are on a drive that isn't plugged in, and one may use these photos. "
                   "So the file names stay as they are, and nothing was renamed. Plug it in and try again."),
}


_SAID = set()


def _say_once(line):
    """A kit that can't be read is named once in a run, however many earlier renames it still has to hear about."""
    if line not in _SAID:
        _SAID.add(line)
        say("  " + line)


def _fold(rel):
    """A place as a drive that ignores capitals and spells accents two ways would compare it."""
    return unicodedata.normalize("NFC", str(rel)).casefold()


def pointing_kits():
    """([every post kit that points], were they to be seen?). False: their drive is out, or the folder can't be
    listed right now. That is never "there are none"."""
    import kit_points
    import posts
    h = posts.home()
    if h is None:
        return [], True
    content = h / posts.CONTENT_NAME
    try:
        names = sorted(os.listdir(content))
    except (FileNotFoundError, NotADirectoryError):
        return [], h.parent.is_dir()        # the drive is in and there is no such folder: no kits. Else: its drive is out
    except OSError:
        return [], False
    return [content / n for n in names if not n.startswith(".") and (content / n).is_dir() and kit_points.is_pointing(content / n)], True


def pointed_under(kit, root):
    """[(point, its place under root)] for what this kit points at inside root, by where each file should be right
    now (its drive may have come back under another letter). One whose own drive is out is nowhere, so left out."""
    from vault_points import place_now
    import kit_points
    top_ = Path(os.path.realpath(root)).parts
    out, real = [], {}
    for pt in kit_points.load(kit).values():
        now, _away = place_now(pt)
        if now is None:
            continue
        folder = str(now.parent)
        if folder not in real:
            real[folder] = Path(os.path.realpath(folder)).parts
        parts = real[folder] + (now.name,)
        if len(parts) > len(top_) and [_fold(x) for x in parts[:len(top_)]] == [_fold(x) for x in top_]:
            out.append((pt, "/".join(parts[len(top_):])))
    return out


def note_kits(session, entry, folders):
    """Before the first move: does a kit point at anything in these folders of the shoot(s)? Then the entry says its
    kits are waiting to be told. A kit that can't be read, or kits that can't be seen, are waited for too."""
    if "kits" in entry:
        return
    try:
        import kit_points
        kits, seen = pointing_kits()
        tops = {_fold(f) for f in folders}
        if not seen or any(kit_points.why_unreadable(k) or any(_fold(rel.split("/")[0]) in tops for _, rel in pointed_under(k, session))
                           for k in kits):
            entry["kits"] = {"waiting": True}
    except (Exception, SystemExit):  # noqa: BLE001  (never stops a rename; looked at again after it)
        entry["kits"] = {"waiting": True}


def tell_kits(session, studio, entry):
    """The files of this entry (a rename's or a join's) are where they are going: every kit that pointed at one of
    them is told. Each file is looked up in the backup's own records (where it is NOW, whatever was renamed since).
    Run again it changes nothing. Never stops a rename: that is done. True when the entry changed."""
    if not (entry.get("kits") or {}).get("waiting"):
        return False
    try:
        import kit_points
        kits, seen = pointing_kits()
        if not seen:
            _say_once(POINT_WORDS["away"])
            return False
        session, studio = Path(session), Path(studio)
        now_at = {p.get("original"): p["file"] for p in load(studio, "index.json")["photos"] if p.get("original")}
        moves = [m for m in entry.get("moves", []) if not m.get("phantom")]
        files, folders = {}, {}
        for m in moves:
            to = now_at.get(m.get("original")) or m["to"]
            files[_fold(m["from"])] = to
            if entry.get("staging"):        # a join cut off while the files were gathered: pointed at in there
                files.setdefault(_fold((Path(entry["staging"]) / inside(m["to"])).as_posix()), to)
        if entry.get("shoot") and moves:    # a whole folder was renamed: what else they keep in it went along
            here = next((s.get("folder") for s in load(studio, "shoots.json")["shoots"] if s["id"] == entry["shoot"]), None)
            folders[_fold(top(moves[0]["from"]))] = [f for f in (here, top(moves[0]["to"]).as_posix()) if f]
        pairs, unread = [], []
        for kit in kits:
            if kit_points.why_unreadable(kit):
                unread.append(kit)
                continue
            for pt, rel in pointed_under(kit, session):
                head, _, rest = rel.partition("/")
                places = [files[_fold(rel)]] if _fold(rel) in files else [f"{f}/{rest}" for f in folders.get(_fold(head), []) if rest]
                if not places or kit_points.where(kit, pt)["state"] in ("here", "away"):
                    continue
                to = next((x for x in places if on_disk(session / x)), None)
                if to and (pt["place"], str(session / to)) not in pairs:
                    pairs.append((pt["place"], str(session / to)))
        got = kit_points.follow(pairs) if pairs else {"kits": {}, "unread": [], "n": 0}
        unread += [k for k in kits if k.name in got["unread"] and k not in unread]
        for name, n in got["kits"].items():
            shown = kit_points.shoot_name(next(k for k in kits if k.name == name))
            say("  " + POINT_WORDS["followed_one" if n == 1 else "followed"].format(kit=shown, n="file" if n == 1 else f"{n:,} files"))
        for kit in unread:
            _say_once(POINT_WORDS["unread"].format(kit=kit_points.shoot_name(kit)))
        left = sum(1 for a, _ in pairs for k in kits if k not in unread and any(this_computer.same_place(p["place"], a) for p in kit_points.load(k).values()))
        if left:
            say("  " + POINT_WORDS["not_sure"].format(n="1 file" if left == 1 else f"{left:,} files"))
        had = dict((entry["kits"].get("followed") or {}))
        for name, n in got["kits"].items():
            had[name] = had.get(name, 0) + n
        entry["kits"] = {"waiting": bool(unread), "followed": had}
        return True
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"  (the post kits that use these photos could not be told just now: {e.__class__.__name__})")
        return False


def told_later(session, studio):
    """Kits still waiting to be told about an earlier rename or join of this backup (it was cut off right after the
    files moved, the kit could not be read, the kits' drive was out): told now, oldest first."""
    from join_shoots import LOG, read_json, write_json
    rows = []
    for name, key in (("rename-log.json", "renames"), (LOG, "joins")):
        log = read_json(Path(studio) / name)
        for e in (log.get(key) or [] if isinstance(log, dict) else []):
            if isinstance(e, dict) and e.get("finished") and isinstance(e.get("kits"), dict) and e["kits"].get("waiting"):
                rows.append((str(e.get("started") or ""), len(rows), name, log, e))
    for _, _, name, log, e in sorted(rows, key=lambda x: x[:2]):
        if tell_kits(session, studio, e):
            write_json(Path(studio) / name, log)
    queue_told_later(session, studio)       # N16: the same for the editing queue's list


def pointed_files(session, moves):
    """Why these files keep their names: a post kit points at one of the very files this rename would rename, or one
    can't be read right now (it may). The words, or None when they may be renamed."""
    import kit_points
    names = {_fold(m["from"]) for m in moves if not same_text(m["from"], m["to"])}
    if not names:
        return None
    kits, seen = pointing_kits()
    if not seen:
        return POINT_WORDS["files_away"]
    unread = None
    for kit in kits:
        if any(_fold(rel) in names for _, rel in pointed_under(kit, session)):
            return FILES_WORDS["has_kit"]
        if unread is None and kit_points.why_unreadable(kit):
            unread = kit
    return POINT_WORDS["files_unread"].format(kit=kit_points.shoot_name(unread)) if unread else None


def _cut_for_tests(where):
    """For the tests only (never a photographer's computer): STUDIO_RENAME_CUT_FOR_TESTS="<where>|<a marker file>"
    ends this run on the spot at that point, once (the marker is made first; a run that finds it carries on), as
    a kill or the power going would."""
    spec = os.environ.get("STUDIO_RENAME_CUT_FOR_TESTS") or ""
    at, _, marker = spec.partition("|")
    if at == where and marker and not os.path.exists(marker):
        Path(marker).write_text("stopped here once", encoding="utf-8")
        os._exit(9)


def now_named(studio, rel):
    """Where the file the records once called `rel` is now: followed through every later rename (rename-log.json)
    and join (join-log.json) of this backup, in the order they were made. `rel` itself when no log moved it."""
    steps = []
    for name, key in (("rename-log.json", "renames"), ("join-log.json", "joins")):
        try:
            entries = (record_file.read(Path(studio) / name)[0] or {}).get(key) or []      # (one save behind is near enough to follow a name)
        except OSError:
            entries = []
        for e in entries:
            if isinstance(e, dict):
                steps.append((str(e.get("started") or e.get("planned") or ""),
                              {m.get("from"): m.get("to") for m in e.get("moves") or [] if isinstance(m, dict) and m.get("from") and m.get("to")}))
    cur = rel
    for _, moves in sorted(steps, key=lambda x: x[0]):
        cur = moves.get(cur, cur)
    return cur


def follow_second(studio):
    """A second copy of this backup on another drive is brought in line with the new name. One way of doing it,
    mirror_follows (below): it renames there too, or notes that it is waiting for that drive. The rename here is
    done either way."""
    mirror_follows(studio)


def change_queue(edit_queue, change):
    """One change to the editing queue's list (N42, v26 drive safety): read, changed and saved as one step under the
    list's own lock (edit_queue.update, which rewrites the page after it), so a press on the queue page at the same
    moment is not lost. Without that function, as before. change(q) hands back record_file.SAME for "no change".
    What can't be saved is raised."""
    if hasattr(edit_queue, "update"):
        edit_queue.update(change)
        return
    q = edit_queue.load()
    if change(q) is not record_file.SAME:
        edit_queue.save(q)
        edit_queue.write_page(q)


def queue_note(edit_queue, studio):
    """Which drive this backup is on, as the editing queue's rows keep it (edit_queue.note_for), or None. Asked before
    the list's lock is taken: it asks the computer about the drive."""
    try:
        return edit_queue.note_for(studio)
    except Exception:  # noqa: BLE001  (it only helps find rows from when the drive had another name)
        return None


def queue_rows(edit_queue, q, studio, shoot_id, note=None):
    """Every row of one shoot in the editing queue's list (N43, v26 drive safety; edit_queue.rows_of): an older list
    can hold one backup twice, its place typed with other capitals, and the second row kept the old name and a folder
    that is no longer there. Without that function, the one row that is spelled the same, as before."""
    if hasattr(edit_queue, "rows_of"):
        return list(edit_queue.rows_of(q, studio, shoot_id, note))
    return [x for x in q["shoots"] if x.get("shoot") == shoot_id and this_computer.same_place(x.get("studio") or "", studio)][:1]


def update_queue(session, studio, shoot_id, new_name, new_folder):
    """The editing queue (and Your backups, which reads the same list) shows the new name and folder too. True when
    it does, or has no row for this shoot; False when it could not be told (N16: the Assistant's own folder on the
    computer can't be saved to just now). The rename is done either way."""
    try:
        import edit_queue
        note = queue_note(edit_queue, studio)

        def change(q):
            rows = queue_rows(edit_queue, q, studio, shoot_id, note)
            for x in rows:
                x["name"], x["folder"] = new_name, str(session / new_folder)
            return None if rows else record_file.SAME
        change_queue(edit_queue, change)
        return True
    except (Exception, SystemExit):  # noqa: BLE001  the queue is a convenience; the rename is done
        return False


def queue_told_now(log, log_path, entry):
    """The editing queue has just heard of this rename: the note that it was owed comes off its log (R5). When that can't be
    saved the note stays, and the queue is told the same thing once more another time, which changes nothing."""
    entry.pop("queue_told", None)
    try:
        save_log(log_path, log)
    except OSError:
        pass


def queue_told_later(session, studio):
    """N16 (v26 drive safety). Renames and joins of this backup that were done while the editing queue's list could
    not be saved are noted in their logs ("queue_told": false). Told now, oldest first; every row then takes the
    name and the folder the backup's records hold TODAY, whatever was renamed since. Called by every later
    rename or join of the backup, and for edit_queue.py register to call. Nothing on the drive but the two logs
    is written; nothing at all when nothing is waiting. Never raises. True when something was told."""
    try:
        import join_shoots
        session, studio = Path(session), Path(studio)
        rows, logs = [], []
        for name, key in (("rename-log.json", "renames"), (join_shoots.LOG, "joins")):
            log = join_shoots.read_json(studio / name)
            here = [e for e in (log.get(key) or [] if isinstance(log, dict) else [])
                    if isinstance(e, dict) and e.get("finished") and e.get("queue_told") is False]
            if here:
                logs.append((studio / name, log))
                rows += [(str(e.get("started") or ""), len(rows) + i, key, e) for i, e in enumerate(here)]
        if not rows:
            return False
        shoots = {s["id"]: s for s in load(studio, "shoots.json")["shoots"]}
        for _, _, key, e in sorted(rows, key=lambda x: x[:2]):
            if key == "joins" and not join_shoots.update_queue(session, studio, e):
                return False                # still can't be saved: the notes stay, and the next run tries again
            s = shoots.get(e["kept"] if key == "joins" else e["shoot"])     # (joined away since: the join's own line does it)
            if s and s.get("folder") and s.get("name") and not update_queue(session, studio, s["id"], s["name"], Path(s["folder"])):
                return False
            e["queue_told"] = True
        for path, log in logs:
            join_shoots.write_json(path, log)
        return True
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def where_they_are(session, new_folder, moves):
    """Every file's true path after a rename: its new name if that move happened, else its old name
    inside the renamed folder. Records must say where files are, never where they were meant to be."""
    out = {}
    for m in moves:
        if m.get("moved") or on_disk(session / m["to"]):
            out[m["from"]] = m["to"]
        else:
            out[m["from"]] = (new_folder / inside(m["from"])).as_posix()
    return out


def write_records(session, studio, shoot_id, new_folder, moves, new_name=None):
    """The index, the groups, the sneak peeks and the shoot's folder follow the files to where they are now.
    With a new_name the rename is done: the shoot takes the name. Without one, a rename stopped part way
    (only once the folder itself has its new name): every file is recorded where it really is, and the shoot
    keeps its old name until the next run finishes the job."""
    new_path = where_they_are(session, new_folder, moves)
    # a rename that stopped part way recorded some photos in the renamed folder under their old names
    for m in moves:
        between = (new_folder / inside(m["from"])).as_posix()
        if between != m["from"]:
            new_path.setdefault(between, new_path[m["from"]])
    index = load(studio, "index.json")
    for p in index["photos"]:
        p["file"] = new_path.get(p["file"], p["file"])
    save_record(studio / "index.json", index)
    g = load(studio, "groups.json")
    for grp in g["groups"]:
        grp["files"] = [new_path.get(f, f) for f in grp["files"]]
    save_record(studio / "groups.json", g)
    follow_sneak_peeks(studio, new_path)
    sh = load(studio, "shoots.json")
    for s in sh["shoots"]:
        if s["id"] == shoot_id:
            s["folder"] = new_folder.as_posix()
            if new_name is not None:
                s["name"] = new_name
    save_record(studio / "shoots.json", sh)
    if new_name is not None:
        names = load(studio, "names.json", required=False) or {}
        names[shoot_id] = new_name
        save_record(studio / "names.json", names, ensure_ascii=False)


def stopped(session, studio, log, log_path, entry, e, new_folder, moves, folder_moved):
    """A PC would not rename the folder or a photo because another program had something in it open
    (this_computer.HeldOpen). The log keeps every move and which ones happened; the entry stays unfinished, so
    the next run of this script finishes it before anything else. Never a problem in the log: it is not one."""
    entry.setdefault("stops", []).append({"when": datetime.now().isoformat(timespec="seconds"),
                                          "file": e.src, "detail": str(e)})
    save_log(log_path, log)
    if folder_moved:
        write_records(session, studio, entry["shoot"], new_folder, moves)
    say(f"  stopped part way: the {this_computer.COMPUTER} would not rename {Path(e.src).name} ({e.cause}). "
        "Every move so far is in rename-log.json.")
    say(e.words)
    sys.exit(1)


FAILED = ("STOP: the rename stopped part way on something unexpected. Nothing is lost: every photo is still in the "
          "shoot's folder, and the backup's records say where each one is now.")


def failed(session, studio, log, log_path, entry, e, new_folder, moves, folder_moved):
    """A move failed for a reason that is not "another program has it open" and not "something is already there"
    (the drive went away, a name the drive will not take). Stop loudly, never guess (rule 2): the details go in the
    log, the records are written where the files really are (if the folder had already moved, so nothing names a
    folder that is gone), and the entry stays unfinished, so nothing settles and the next run tries to finish it."""
    entry.setdefault("stops", []).append({"when": datetime.now().isoformat(timespec="seconds"), "unexpected": True,
                                          "file": getattr(e, "filename", None), "detail": f"{e.__class__.__name__}: {e}"})
    save_log(log_path, log)
    if folder_moved:
        write_records(session, studio, entry["shoot"], new_folder, moves)
    say(f"  stopped part way: {e.__class__.__name__}: {e}. Every move so far is in rename-log.json.")
    sys.exit(FAILED)


def resolve_phantoms(session, entry):
    """A phantom is a move an older version planned twice for one sidecar (it saw .xmp and .XMP as two
    files on a drive that ignores case). It never stood for a file of its own, but the old run may have
    written problems about it. A phantom is resolved only with proof: its real twin (same name, any case)
    was moved and checked, exactly one file by that name is on the drive, and that file's hash matches
    the backup's. Then the proof goes in the log and the problems that name only that phantom are
    dropped. Anything short of that and the problems stay. Returns True if the entry changed."""
    moves = entry.get("moves", [])
    phantoms = [m for m in moves if m.get("phantom") and not m.get("resolved")]
    if not phantoms:
        return False
    changed = False
    for ph in phantoms:
        twin = next((m for m in moves if not m.get("phantom") and m["to"].lower() == ph["to"].lower()), None)
        if not twin or not twin.get("moved") or not twin.get("checked") or not twin.get("sha256"):
            continue
        dst = session / twin["to"]
        try:
            on_disk = [n for n in os.listdir(dst.parent) if n.lower() == dst.name.lower()]
        except OSError:
            continue
        if on_disk != [dst.name] or sha256_of(dst) != twin["sha256"]:
            continue
        ph["resolved"] = {"when": datetime.now().isoformat(timespec="seconds"),
                          "why": "the same file as its twin on a drive that ignores case; never a file of its own",
                          "twin": twin["to"], "sha256_matched": twin["sha256"]}
        before = len(entry.get("problems", []))
        entry["problems"] = [p for p in entry.get("problems", []) if ph["to"] not in p]
        entry.setdefault("phantoms_resolved", []).append(
            {"phantom": ph["to"], "twin": twin["to"], "problems_cleared": before - len(entry["problems"]),
             "when": ph["resolved"]["when"]})
        changed = True
    return changed


def finish_unfinished(session, studio):
    """A rename that was cut off (power, a closed pipe, a file in the way) leaves its log entry without
    'finished', or with moves not marked moved. Every move is in that entry, so finish it: move what is
    still waiting under its old name (never over anything), verify every file, update the records.
    Runs before anything new."""
    log_path = studio / "rename-log.json"
    try:
        log = the_log(studio, session)
    except LogUnreadable as e:      # T19: a rename may be half done and not known of: nothing is started on a guess
        stop(str(e))
    if log is None:
        return
    stood = []      # D12: finished renames that still have a failed check on record
    for entry in log.get("renames", []):
        moves = entry["moves"]
        # a move planned twice for one file (an older version saw .xmp and .XMP as two files) is a phantom
        lower_to = [m["to"].lower() for m in moves]
        for m in moves:
            if not m.get("sha256") and lower_to.count(m["to"].lower()) > 1:
                m["phantom"] = True
        real = [m for m in moves if not m.get("phantom")]
        pending = [m for m in real if not m.get("moved") and not m.get("gone")]
        if entry.get("finished") and not pending:
            if resolve_phantoms(session, entry):
                save_log(log_path, log)
                say(f"Cleared {len(entry['phantoms_resolved'])} sidecar(s) the old renamer counted twice "
                    f"({entry.get('to_name')}); each real one matched the backup.")
            if any(failed_file(q) for q in entry.get("problems") or []):
                stood.append(entry)
            continue
        if moves:       # T19: records that can't be read stop it here, before anything more is moved
            for name in ("index.json", "groups.json", "shoots.json"):
                load(studio, name)
        say(f"Finishing a rename that was cut off: {entry.get('from_name')} -> {entry.get('to_name')}")
        new_folder = top(real[0]["to"]) if real else None
        old_folder = top(real[0]["from"]) if real else None
        # the old run's own notes about what it had not got to yet, and about phantoms, are not problems
        phantom_names = [m["to"] for m in moves if m.get("phantom")]
        entry["problems"] = [p for p in entry.get("problems", [])
                             if not p.startswith("after the rename, ") and not any(ph in p for ph in phantom_names)]
        entry["verified"] = 0
        if new_folder:
            note_kits(session, entry, {new_folder.as_posix(), old_folder.as_posix()})    # ours (kit points)
        folder_moved = bool(new_folder) and (same_text(new_folder, old_folder) or on_disk(session / new_folder))
        if new_folder:
            # T35, T36: is there anything here to finish, and is the folder of the new name this shoot's own?
            why = None
            if folder_moved and not same_text(new_folder, old_folder):
                why = {"in_way": "in_way", "unsure": "not_its_folder"}.get(whose_folder(session, studio, entry, real, old_folder, new_folder))
            elif not folder_moved and on_disk(session / old_folder):
                if (session / new_folder).exists() and not case_twin(session / old_folder, session / new_folder):
                    why = "in_way"
            if why is None:
                rows = [m for m in real if not m.get("gone")]
                at = [old_folder] if not folder_moved else [new_folder]
                if rows and all(on_disk(session / f) for f in at) and not any(
                        on_disk(p) for m in rows for p in (session / m["to"], session / at[0] / inside(m["from"]))):
                    # a finish that would call every photo of the shoot deleted is no finish
                    why = "not_its_folder" if folder_moved else "empty"
            if why:
                words = REFUSE_WORDS[why].format(folder=new_folder, old=entry.get("from_name") or old_folder)
                if why != "not_its_folder" and not any(m.get("moved") for m in real):
                    refuse(log, log_path, entry, words)     # nothing of it ever moved: dropped, said, and this run carries on
                    REFUSED_NOW.append(words)
                    say("  " + words)
                    continue
                entry.setdefault("stops", []).append({"when": datetime.now().isoformat(timespec="seconds"), "detail": words})
                save_log(log_path, log)
                sys.exit("STOP: " + words)
        listed = Listed()   # D21: one listing per folder for the moves still to make
        try:
            if new_folder and not folder_moved and on_disk(session / old_folder):
                # it stopped before the folder itself could take the new name (on a PC, something had a photo
                # in it open): the folder goes first, exactly as the first run would have done it (another folder
                # already under that name was found just above)
                this_computer.rename(session / old_folder, session / new_folder)
                folder_moved = True
            for m in real:
                dst = session / m["to"]
                src = session / new_folder / inside(m["from"])
                if not m.get("moved") and on_disk(src) and not same_text(src, dst) and (not dst.exists() or listed.twin(src, dst)):
                    this_computer.rename(src, dst)
                    listed.moved(src, dst)
                    m["moved"] = True
        except OSError as e:        # (this_computer.HeldOpen is one)
            if nothing_moved(session, old_folder, new_folder, real):    # T36: refused again (or by an older version): dropped
                words = REFUSE_WORDS["files" if entry.get("files_only") else "folder"]
                refuse(log, log_path, entry, words, e)
                REFUSED_NOW.append(words)
                say("  " + words)
                continue
            if isinstance(e, this_computer.HeldOpen):
                stopped(session, studio, log, log_path, entry, e, new_folder, real, folder_moved)
            failed(session, studio, log, log_path, entry, e, new_folder, real, folder_moved)
        for m in real:
            dst = session / m["to"]
            src = session / new_folder / inside(m["from"])
            if on_disk(dst) and not (on_disk(src) and not same_text(src, dst)):
                m["moved"] = True
                if proved_now(dst, m):      # D12: by its identity on the drive when the log has it, else read in full
                    entry["verified"] += 1
                    m["checked"] = True
                elif m.get("theirs") and dst.is_file():
                    # their own sidecar (never the backup's): its hash was taken at the plan only to prove the
                    # move, and their editing program saved it again before this run finished the rename. It is
                    # beside its photo under its new name; what it holds is theirs. Noted, never a problem.
                    entry["verified"] += 1
                    m["checked"] = m["saved_again"] = True
                elif saved_since(studio, m, dst):
                    # D12: one of the backup's own files, saved again since the backup (an edited JPEG, a DNG
                    # Lightroom writes into). It is under its new name; what it holds is theirs. A note, never a
                    # problem: a rename that is NOT cut off has always passed such a file.
                    entry["verified"] += 1
                    m["checked"] = m["saved_again"] = True
                else:
                    entry["problems"].append(f"could not verify {m['to']}")
            elif on_disk(src) and on_disk(dst):
                entry["problems"].append(f"{m['to']} is in the way of {src.name}; both left as they are")
            elif on_disk(src):
                entry["problems"].append(f"never moved: {m['from']}")
            elif folder_moved and (session / new_folder).is_dir() and on_disk(session / new_folder):
                # The shoot's folder is there under its new name and this file is in it under neither its old
                # name nor its new one: it was deleted or moved by hand (culled) before or during the rename.
                # Theirs to remove: noted, never a problem, and never again a reason to stop every rename and
                # join of this backup (Nov 23 review).
                m["gone"] = True
                if m["from"] not in entry.setdefault("gone", []):
                    entry["gone"].append(m["from"])
            else:
                entry["problems"].append(f"missing: {m['from']}")
        checked = {m["to"] for m in real if m.get("checked")}
        tail = " already exists; not overwritten"
        entry["problems"] = [q for q in entry["problems"] if not (q.endswith(tail) and q[:-len(tail)] in checked)]
        # what an earlier try at finishing could not do, and this one did: a file that was missing then and is now
        # under its new name and matches its hash is no longer a problem (only with that proof, as above)
        mended = ({f"missing: {m['from']}" for m in real if m.get("checked")} | {f"never moved: {m['from']}" for m in real if m.get("checked")}
                  | {f"could not verify {m['to']}" for m in real if m.get("checked")})
        # ... and so is "something was in the way of it", once what was in the way has gone and the file is under
        # its new name, matching its hash
        mended |= {f"{m['to']} is in the way of {Path(inside(m['from'])).name}; both left as they are" for m in real if m.get("checked")}
        entry["problems"] = [q for q in entry["problems"] if q not in mended]
        culled = {f"missing: {m['from']}" for m in real if m.get("gone")}
        entry["problems"] = [q for q in entry["problems"] if q not in culled]
        if culled:
            say(GONE_WORDS.format(n=len(culled), is_="is" if len(culled) == 1 else "are", are="were"))
        save_log(log_path, log)
        if new_folder:
            # (a files rename never names the shoot: its folder and its name are not that entry's)
            write_records(session, studio, entry["shoot"], new_folder, real, None if entry.get("files_only") else entry["to_name"])
        else:
            names = load(studio, "names.json", required=False) or {}
            names[entry["shoot"]] = entry["to_name"]
            save_record(studio / "names.json", names, ensure_ascii=False)
        resolve_phantoms(session, entry)
        entry["finished"] = datetime.now().isoformat(timespec="seconds") + " (finished on a later run)"
        its_name = bool(new_folder) and not entry.get("files_only")
        if its_name:
            entry["queue_told"] = False     # R5
        save_log(log_path, log)
        if tell_kits(session, studio, entry):     # ours (kit points)
            save_log(log_path, log)
        # it is on record as done, and its files are where the records say, problem or not: the queue follows (N16: whatever
        # cut it off; R5: before, one file that could not be matched left the queue at the old name and folder for good)
        if its_name and update_queue(session, studio, entry["shoot"], entry["to_name"], new_folder):
            queue_told_now(log, log_path, entry)
        say(f"  {entry['verified']} of {len(real)} verified" + (f"; problems: {entry['problems'][:5]}" if entry["problems"] else ""))
        again = sum(1 for m in real if m.get("saved_again") and m.get("original") and not m.get("theirs"))
        if again:
            say("  " + STAND_WORDS["saved_again"].format(n=_files(again), name=_entry_name(entry), it="it" if again == 1 else "each"))
        if entry["problems"]:
            if any(failed_file(q) for q in entry["problems"]):
                say("  " + standing_words(standing_of(entry)))      # D12: in plain words, and again on every later run
            sys.exit(1)
        follow_second(studio)
    if stood:
        settle_standing(session, studio, log, log_path, stood)


# ---------------------------------------------------------------- a failed check stays in sight   # D12, v26 drive safety
#
# A rename ends by proving every file is the file it was. A file that fails that proof leaves a line in the log
# ("could not verify ...", "hash mismatch after the rename: ..."). Before, the line was said once, to whoever ran
# that one command, and the entry was marked finished: the next press said "Nothing to do" (the page: "All set"),
# while a second copy was refused for good with "part way through being renamed", which was not true and which
# nothing could clear. Now:
#   - the line STANDS: standing(studio) lists it, every later rename or join of the backup says it again, and the
#     Name your shoots page says it in place of "All set";
#   - every later run looks at the file once more, changing nothing on the drive: proved (its identity, or a full
#     read against the backup's fingerprint), it is cleared; saved again since the backup (their own edit: its
#     modified time is no longer what the backup's records hold), it becomes a note; no longer in its
#     shoot's folder (deleted or moved by hand since), a note too. What was cleared, when and how is kept in the
#     entry under "stood". Anything short of that and the line stays.

# the log's lines for a failed check, as (what comes before the file's place, what comes after it)
CHECK_FAILED = (("could not verify ", ""), ("hash mismatch after the rename: ", ""), ("no hash to check against: ", ""),
                ("after the rename, ", " is not there"))


def failed_file(problem):
    """The place of the file a failed check in the log names, or None when the line is about something else."""
    if isinstance(problem, str):
        for before, after in CHECK_FAILED:
            if problem.startswith(before) and problem.endswith(after):
                return problem[len(before):len(problem) - len(after)] or None
    return None


STAND_WORDS = {   # ours, drafts. "page" lines are for a page: plain, a file's own name at most, never a path
    "page_one": ("After a rename, 1 file could not be matched with the backup. "
                 "Tell the Assistant and it will take a look."),
    "page": ("After a rename, {n} files could not be matched with the backup. "
             "Tell the Assistant and it will take a look."),
    "unreadable": ("The Assistant can't read this backup's list of renames right now, so it can't tell whether "
                   "one of them still needs a look."),
    "file": "{file} could not be matched with the backup when it was checked after {name} was renamed.",
    "other": "The rename of {name} ended with something that still needs a look.",
    "still": "STILL NEEDS A LOOK after an earlier rename ({name}): {n} could not be matched with the backup: {files}. Nothing was changed.",
    "wait_join": "(an earlier rename still has a file to look at again; that waits until the join that was cut off is finished)",
    "now_ok": "A file an earlier rename could not check ({name}) checks out now: {n}.",
    "saved_again": ("({n} of {name} had been saved again since the backup, by you or by an editing program: noted, "
                    "not a problem. What {it} holds is yours.)"),
    "gone_since": "({n} that an earlier rename of {name} could not check {is_} no longer in the folder (deleted or moved since): noted.)",
    "none": "Nothing from an earlier rename of this backup still needs a look.",
}


def _files(n):
    return "1 file" if n == 1 else f"{n:,} files"


def _entry_name(entry):
    return str((entry.get("file_base") if entry.get("files_only") else entry.get("to_name")) or entry.get("shoot") or "")


def proved_now(path, m):
    """How the file at `path` is known to be the very file this move named: "identity" (the number the drive gives
    it, its size and its modified time are what the rename wrote down before its first move; a rename on one
    drive never rewrites a byte), "read" (read in full, and it matches the backup's fingerprint), or None.
    Never a pass without one or the other. A log from before identities were written first has none: read in full,
    as before."""
    ident = m.get("ident")
    if isinstance(ident, list) and len(ident) == 3 and ident[0]:    # a drive that numbers no file (0) proves nothing by it
        try:
            st = os.stat(path)
        except OSError:
            return None
        if [st.st_ino, st.st_size, st.st_mtime_ns] == ident:
            return "identity"
    try:
        if m.get("sha256") and sha256_of(path) == m["sha256"]:
            return "read"
    except OSError:
        pass
    return None


_SORTED_AT = {}


def sorted_at(studio):
    """{a file's place on the card: the modified time its copy had when the sorter placed it}, from the backup's
    own sort log. Only read, once per run; {} when it can't be."""
    key = str(studio)
    if key not in _SORTED_AT:
        out = {}
        try:
            for m in (load(Path(studio), "sort-log.json", required=False) or {}).get("moves") or []:
                i = m.get("ident") if isinstance(m, dict) else None
                if m and m.get("from") and isinstance(i, list) and len(i) == 3 and isinstance(i[2], int):
                    out[m["from"]] = i[2]
        except (OSError, ValueError, AttributeError, SystemExit):
            pass
        _SORTED_AT[key] = out
    return _SORTED_AT[key]


def time_moved(was_ns, now_ns):
    """Is a file's modified time truly another one? A whole number of hours apart (to within two seconds, up to
    about a day) is how some drives (FAT) show the very same time after the clocks change or in another time
    zone: that is no sign anybody saved the file."""
    apart = abs(int(now_ns) - int(was_ns)) / 1e9
    if apart == 0:
        return False
    if 1800 <= apart <= 26 * 3600 and abs(apart - round(apart / 3600) * 3600) <= 2:
        return False
    return True


def saved_since(studio, m, path):
    """True when the file now under this name is one of the backup's own and shows it was SAVED AGAIN since the
    backup copied it: an ordinary file, not empty, whose modified time is no longer the one the backup's records
    hold for it (when it was sorted, or when the rename wrote its moves down). That is their own edit, or their
    editing program's: theirs, and a note. A file with the very time the records hold whose contents do not match
    (other bytes, or cut short) is NOT this: nobody saved it, so it stays a problem. No time to go by: False."""
    if not m.get("original"):
        return False
    try:
        st = os.stat(path)
    except OSError:
        return False
    if not stat.S_ISREG(st.st_mode) or st.st_size <= 0:
        return False
    ident = m.get("ident")
    known = [sorted_at(studio).get(m["original"]), ident[2] if isinstance(ident, list) and len(ident) == 3 else None]
    return any(isinstance(when, int) and not isinstance(when, bool) and time_moved(when, st.st_mtime_ns) for when in known)


def _finished_whole(entry):
    """A rename that is finished with every move made (or its photo noted as gone): nothing for a later run to move."""
    moves = [m for m in entry.get("moves") or [] if isinstance(m, dict)]
    tos = [str(m.get("to", "")).lower() for m in moves]
    real = [m for m in moves     # a move an old version planned twice for one sidecar is no move
            if not m.get("phantom") and not (not m.get("sha256") and tos.count(str(m.get("to", "")).lower()) > 1)]
    return bool(entry.get("finished")) and all(m.get("moved") or m.get("gone") for m in real)


def standing_of(entry):
    """The rows of standing() for one log entry."""
    rows, name = [], _entry_name(entry)
    for q in entry.get("problems") or []:
        if not isinstance(q, str):
            continue
        to = failed_file(q)
        rows.append({"shoot": entry.get("shoot"), "name": name, "file": to, "problem": q,
                     "words": (STAND_WORDS["file"].format(file=Path(to).name, name=name) if to
                               else STAND_WORDS["other"].format(name=name))})
    return rows


def standing(studio):
    """What still stands from a rename of this backup that finished with a problem (D12): a list, [] when nothing
    does. One row per problem: {"shoot": the shoot's id, "name": the name that rename gave, "file": the file's
    place as the log has it (None when the problem names no file), "problem": the log's own line, "words": a plain
    line with the file's name and no path}. A rename that still has moves to make is NOT here (that is "half
    done": join_shoots.half_done). Only reads; never raises. A list of renames that is there and can't be read is
    one row with "unreadable": True: can't tell is never "nothing stands"."""
    try:
        state, log = record_file.look(Path(studio) / "rename-log.json")
    except Exception:  # noqa: BLE001
        state, log = "damaged", None
    if state == "missing" and not record_file.prev_path(Path(studio) / LOG).exists():
        return []
    if state != "ok":
        return [{"unreadable": True, "shoot": None, "name": None, "file": None, "problem": "the rename log can't be read",
                 "words": STAND_WORDS["unreadable"]}]
    rows = []
    for e in log.get("renames") or []:
        if isinstance(e, dict) and e.get("problems") and _finished_whole(e):
            rows += standing_of(e)
    return rows


def standing_words(rows):
    """One plain line for a page from standing()'s rows ("" for none): never a path, never "nothing is lost"."""
    rows = [r for r in rows or [] if isinstance(r, dict)]
    if not rows:
        return ""
    if any(r.get("unreadable") for r in rows):
        return STAND_WORDS["unreadable"]
    return STAND_WORDS["page_one"] if len(rows) == 1 else STAND_WORDS["page"].format(n=f"{len(rows):,}")


def look_again(session, studio, entry):
    """One finished rename with a failed check on record: each such file is looked at once more, where the
    backup's records say it is NOW (a later rename or join may have moved it on). Nothing on the drive is changed
    and no record but this log entry. Returns {"proved": n, "saved_again": n, "gone": n} for what was settled."""
    got = {"proved": 0, "saved_again": 0, "gone": 0}
    try:
        now_at = {p.get("original"): p["file"] for p in load(studio, "index.json")["photos"] if p.get("original") and p.get("file")}
    except (Exception, SystemExit):  # noqa: BLE001  (the list of photos can't be read: nothing is judged from a guess)
        return got
    by_to = {m.get("to"): m for m in entry.get("moves") or [] if isinstance(m, dict) and not m.get("phantom")}
    for q in list(entry.get("problems") or []):
        to = failed_file(q)
        m = by_to.get(to) if to else None
        if not m:
            continue
        places = [now_at.get(m["original"])] if m.get("original") else [now_named(studio, m["from"]), to]
        places = [x for x in places if x] or [to]
        here = next((x for x in places if on_disk(session / x)), None)
        if here is None:
            home = session / top(places[0])
            if not (on_disk(home) and home.is_dir()):
                continue                    # its shoot's folder can't be seen either: nothing is concluded from that
            how = "no longer there"         # deleted or moved by hand since: theirs to have removed (as GONE is)
            m["gone_since"] = True
            got["gone"] += 1
        else:
            how = proved_now(session / here, m)
            if how:
                m["checked"] = True
                got["proved"] += 1
            elif saved_since(studio, m, session / here):
                how = "saved again since the backup"
                m["checked"] = m["saved_again"] = True
                got["saved_again"] += 1
            else:
                continue
            entry["verified"] = int(entry.get("verified") or 0) + 1
        entry["problems"].remove(q)
        entry.setdefault("stood", []).append({"problem": q, "settled": datetime.now().isoformat(timespec="seconds"), "how": how})
    return got


def settle_standing(session, studio, log, log_path, stood):
    """After everything cut off has been finished: look again at each finished rename that has a failed check on
    record, and say, every time, what still stands. Never stops the run it is part of: every file is where the
    records say, so what was asked for can go ahead (as a join that ended with a problem is treated)."""
    try:
        import join_shoots
        mid_join = any(isinstance(e, dict) and not e.get("finished")
                       for e in (join_shoots.read_json(Path(studio) / join_shoots.LOG, {}) or {}).get("joins") or [])
        if not join_shoots.log_readable(studio):
            mid_join = True                 # T37: a join log that can't be read is never "no join is half done"
    except (Exception, SystemExit):  # noqa: BLE001
        mid_join = True
    cleared = False
    for entry in stood:
        name = _entry_name(entry)
        if mid_join:
            # a join that was cut off has files on their way: the records may not say where each one is yet
            say("  " + STAND_WORDS["wait_join"])
        else:
            got = look_again(session, studio, entry)
            if sum(got.values()):
                save_log(log_path, log)
                if got["proved"]:
                    say(STAND_WORDS["now_ok"].format(name=name, n=_files(got["proved"])))
                if got["saved_again"]:
                    say("  " + STAND_WORDS["saved_again"].format(n=_files(got["saved_again"]), name=name,
                                                               it="it" if got["saved_again"] == 1 else "each"))
                if got["gone"]:
                    say("  " + STAND_WORDS["gone_since"].format(n=_files(got["gone"]), name=name, is_="is" if got["gone"] == 1 else "are"))
                cleared = cleared or not entry.get("problems")
        left = [r for r in standing_of(entry) if r.get("file")]
        if left:
            names = ", ".join(Path(r["file"]).name for r in left[:5]) + (f" and {len(left) - 5} more" if len(left) > 5 else "")
            say(STAND_WORDS["still"].format(name=name, n=_files(len(left)), files=names))
    if cleared:
        follow_second(studio)       # a second copy that looks like the shoots was not brought in line while it stood


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--shoot", help="shoot id from shoots.json, e.g. s2")
    ap.add_argument("--name", help="the new name for the shoot's folder")
    ap.add_argument("--files", help="rename this one shoot's FILES instead: <this>_0001, <this>_0002 ... (the folder keeps its name)")
    ap.add_argument("--from-names", action="store_true", help="apply _studio/names.json to every shoot whose name differs")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--standing", action="store_true",
                    help="only list what an earlier rename could not check and still needs a look (changes nothing)")
    a = ap.parse_args()
    from where import locate
    session, studio = locate(a.session)  # the folder the shoots sit in, and the records (before or after the night settles)
    if a.standing:      # D12: a look, nothing else (no lock, nothing finished, nothing written)
        rows = standing(studio)
        for r in rows:
            say(r["words"] + (f"   [{r['file']}]" if r.get("file") else ""))
        if not rows:
            say(STAND_WORDS["none"])
        sys.exit(1 if rows else 0)
    try:
        import join_shoots
    except ImportError:
        join_shoots = None
    if join_shoots is None:
        return work(a, session, studio, None)
    # One rename or join at a time on this computer (Nov 23: the Name your shoots page, the report's Rename and the
    # chat can all ask at once, and two at work on one backup would write over each other's log). A rename waits
    # its turn for up to RENAME_WAIT seconds; the job that started this one may hold the lock for it.
    with join_shoots.held(wait=RENAME_WAIT) as got:
        if not got:
            sys.exit("STOP: " + join_shoots.WORDS["busy"])
        session, studio = locate(a.session)     # (looked for again: a settle this waited for may just have moved the records)
        return work(a, session, studio, join_shoots)


RENAME_WAIT = float(os.environ.get("STUDIO_RENAME_WAIT_FOR_TESTS") or 120)   # seconds a rename waits its turn


def being_made(studio):
    """The plain line when this backup is still being made, or its second copy is being made right now (so a
    rename waits: nothing is moved under a copy that is reading these folders); None when a rename may go ahead."""
    try:
        import backup_lock
        if backup_lock.working_on(studio):
            return backup_lock.BEING_MADE
    except (ImportError, AttributeError):
        pass
    try:
        import second_copy
        if second_copy.status(studio, quick=True).get("state") == "copying":    # (quick: no look at the second drive's files)
            return "A second copy of this backup is being made right now. Try this again when it's done."
    except (ImportError, AttributeError):
        pass
    except Exception:  # noqa: BLE001  (a second copy that cannot be asked about never stops a rename)
        pass
    return None


# N11 (v26 drive safety). "--dry-run: show the plan, touch nothing" first finished whatever had been cut off, for
# real: files moved and records changed in a run that promised to touch nothing. A dry run now only says that something is
# waiting and shows the plan; for a shoot that is itself part of what is waiting there is no true plan yet.
WAIT_WORDS = {      # ours, drafts (the chat's own output; no page shows them)
    "rename": "A rename that was cut off is waiting ({name}). A real run finishes it first; this is only a look, so it was left as it is.",
    "join": "A join that was cut off is waiting ({name}). A real run finishes it first; this is only a look, so it was left as it is.",
    "midway": "{name} is part of what was cut off, so its plan can't be shown until that is finished. Nothing was changed.",
}


def waiting_first(session, studio):
    """For a dry run: say what a real run would finish first, and touch nothing. Returns (the ids of the shoots that are
    part of it, the entries of the cut-off joins). Raises OSError, in plain words, when the notes can't be read
    (never "nothing is waiting" on a guess)."""
    import join_shoots
    log = the_log(studio, session, look_only=True)      # (raises LogUnreadable, an OSError with the plain line)
    renames = [e for e in (log or {}).get("renames") or [] if isinstance(e, dict) and not _finished_whole(e)]
    try:
        joins = join_shoots.waiting_joins(session, studio)
    except join_shoots.Stop as e:       # (join_shoots.py run by itself has a Stop of its own: an OSError is one for both)
        raise OSError(str(e))
    for e in renames:
        say(WAIT_WORDS["rename"].format(name=_entry_name(e)))
    for e in joins:
        say(WAIT_WORDS["join"].format(name=e.get("name")))
    line = standing_words(standing(studio))     # D12: what still stands from an earlier rename is said here too
    if line:
        say(line)
    return {e.get("shoot") for e in renames} | {i for e in joins for i in e.get("ids") or []}, joins


def work(a, session, studio, join_shoots):
    why = being_made(studio)            # (N11: asked of a dry run too: its plan would be of folders still changing)
    if why:
        say("STOP: " + why)
        sys.exit(2)
    midway = set()                      # N11: the shoots a dry run can't plan, being part of something cut off
    if a.dry_run:
        try:
            midway = waiting_first(session, studio)[0]
        except OSError as e:
            say(f"STOP: {e}")
            sys.exit(2)
    else:
        finish_unfinished(session, studio)
    if join_shoots is not None and not a.dry_run:   # a join of two shoots that was cut off is finished first too, from its own log
        try:
            join_shoots.finish_unfinished(session, studio)
        except join_shoots.Stop as e:   # T37: the join log can't be read; a join may be half done, so nothing is renamed
            say(f"STOP: {e}")
            sys.exit(2)
    if not a.dry_run:
        follow_kits(session, studio)   # (a rename cut off after its files moved and before the kit was told)
        told_later(session, studio)    # ours (kit points): the same, for a kit that points

    jobs = []
    if a.from_names:
        names = load(studio, "names.json", required=False) or {}
        sh = load(studio, "shoots.json")
        for s in sh["shoots"]:
            want = (names.get(s["id"]) or "").strip()
            if want and want != (s.get("name") or ""):
                jobs.append((s["id"], want))
        if not jobs:
            say("Every shoot already has the name the photographer gave it. Nothing to do.")
            return
    elif a.shoot and a.files is not None and not a.name:
        base = file_base(a.files)
        if not base:
            say("STOP: " + FILES_WORDS["no_name"])
            sys.exit(2)
        sh = next((s for s in load(studio, "shoots.json")["shoots"] if s["id"] == a.shoot), None) or {}
        keep = sh.get("name") or sh.get("suggested") or a.shoot
        if a.shoot in midway:
            say("STOP: " + WAIT_WORDS["midway"].format(name=keep))
            sys.exit(2)
        shoot, old_folder, new_folder, moves = plan_rename(session, studio, a.shoot, keep, files_base=base)
        if KIT_KEEPS_FILE_NAMES and moves and kit_reads(session, studio, a.shoot, moves):
            say("STOP: " + FILES_WORDS["has_kit"])
            sys.exit(2)
        why = pointed_files(session, moves) if KIT_KEEPS_FILE_NAMES and moves else None    # ours (kit points)
        if why:
            say("STOP: " + why)
            sys.exit(2)
        apply(session, studio, shoot, old_folder, new_folder, moves, keep, a.dry_run, files_base=base)
        if not a.dry_run:
            mirror_follows(studio)
        return
    elif a.shoot and a.name:
        jobs.append((a.shoot, " ".join(a.name.split())))
    else:
        sys.exit("usage: --shoot <id> --name <name>, or --shoot <id> --files <name>, or --from-names")

    skipped = False
    for shoot_id, new_name in jobs:
        if shoot_id in midway:
            sh = next((s for s in load(studio, "shoots.json")["shoots"] if s["id"] == shoot_id), None) or {}
            say("STOP: " + WAIT_WORDS["midway"].format(name=sh.get("name") or sh.get("suggested") or shoot_id))
            skipped = True
            continue
        shoot, old_folder, new_folder, moves = plan_rename(session, studio, shoot_id, new_name)
        apply(session, studio, shoot, old_folder, new_folder, moves, new_name, a.dry_run)
    if skipped:
        sys.exit(2)
    if not a.dry_run:
        follow_kits(session, studio)
        mirror_follows(studio)


def mirror_follows(studio):
    """A second copy that looks like the photo drive (Nicole, Nov 23) takes the same new folder and names
    (second_copy.follow: renames on the second drive only, logged first, every file proved the same). With that
    drive not plugged in it is noted as waiting, and done when a command next sees the drive. A backup with no
    second copy, or one of the earlier kind (the card's layout), is left alone. Never stops a rename: it is done."""
    try:
        import second_copy
        got = second_copy.follow(str(studio))
        if got.get("words"):
            say("  " + got["words"])
    except (ImportError, AttributeError):
        pass
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"  (the second copy could not be brought in line just now: {e.__class__.__name__})")


if __name__ == "__main__":
    main()
