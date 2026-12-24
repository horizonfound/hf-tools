#!/usr/bin/env python3
"""The Studio Manager, safety core: copy a card (or any folder) to the session drive, optionally to a second place,
check every file against the original, and write the morning report. Never deletes. Never moves. Stops on trouble.

  python3 backup.py --source "/path/to/card" --dest "/path/to/Sessions drive" --name "Johnson family beach"
                    [--second "/path/on a second drive"] [--date 2026-10-23] [--dry-run]

Writes <dest>/<date> <name>/ with the files in their original folders, plus _studio/manifest.json and
_studio/morning-report.md. A second copy goes to <second>/<date> <name>/ with its own check.
Safe to run again: files already copied and verified are skipped, nothing is overwritten.
"""
import argparse, errno, hashlib, json, os, shutil, subprocess, sys, time
from datetime import datetime
from pathlib import Path
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import record_file  # noqa: E402  (a record is saved whole or not at all, and "can't read it" is never "nothing there")
import clips  # noqa: E402  (only for the words: "212 photos and 6 clips", never "photos or clips")
this_computer.utf8_output()

CHUNK = 8 * 1024 * 1024
MEDIA = {".jpg", ".jpeg", ".heic", ".heif", ".png", ".tif", ".tiff", ".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf",
         ".rw2", ".mov", ".mp4", ".m4v", ".mxf", ".wav"} | set(this_computer.MORE_RAW)   # T3: the raw kinds that were missing
SKIP_DIRS = {".fseventsd", ".Spotlight-V100", ".Trashes", ".TemporaryItems", "System Volume Information", "$RECYCLE.BIN", "_studio"}

# v26 drive safety (D7). False: the read-back after each copy is the ordinary read, as it always was (the Mac may
# answer it from its own memory; one flush of the whole drive before the verdict is what stands behind "safe").
# True: every copy is written and read back past the computer's memory (this_computer.read_past_memory), with a
# full flush of the drive between the two, so the read-back really comes from the drive. Switching it on is Dustin
# and Nicole's call, because of what it costs. Measured Dec 23, 2026 on Dustin's Mac, on pretend drives (disk images
# mounted inside a scratch folder; never a real drive), copying 40 files of 50 MB (2.1 GB):
#   a slow pretend drive (an AES-256 encrypted ExFAT image, about 35 MB a second, like an older USB hard drive):
#       switch off: copy and check 61 s.   switch on: 100 s (about 1.65 times as long).
#   a fast one (plain ExFAT and HFS+ images on the Mac's own disk, 800 to 900 MB a second):
#       switch off: 2.2 to 2.6 s.          switch on: 3.0 to 3.2 s (about 1.3 times as long).
#   the one flush before the verdict: 0.00 to 0.02 s in all six runs (each file was already written down as it
#   was copied, so little is left to flush). A real USB drive with a cache of its own may take longer; not measured.
# With the switch on, 19 bytes changed underneath the drive between the write and the read-back were caught on
# FAT, ExFAT and HFS+ images; with it off they were not (the proof: copy-core a2).
READ_BACK_FROM_DRIVE = False
# N1: dot folders a computer or a cloud program keeps for itself, and the Assistant's own. Like SKIP_DIRS they are left
# out, and never named to anyone: they are not the photographer's. (Any dot folder whose name starts ".Trash" too.)
OWN_DOT_DIRS = {".DocumentRevisions-V100", ".PKInstallSandboxManager", ".PKInstallSandboxManager-SystemSoftware",
                ".MobileBackups", ".vol", ".AppleDouble", ".AppleDB", ".AppleDesktop", ".dropbox.cache",
                # what a cloud or backup program keeps at the top of a drive (Backblaze, Dropbox, Google Drive, Syncthing, Synology)
                ".bzvol", ".dropbox", ".tmp.driveupload", ".tmp.drivedownload", ".stfolder", ".SynologyWorkingDirectory",
                ".studio", ".kit"}
OWN_FILES = {".DS_Store", ".localized", "Thumbs.db", "desktop.ini"}    # files a computer leaves in any folder it shows
REREAD_SAVE = 5.0     # seconds between saves of the list while files are only being read again (nothing is lost by one missed) (D16)
KEEP_EVERY = 60.0     # seconds between the patient saves of the list of files that also keep the version before (T19)
SAME_TIME = 2.0       # seconds: two file times this close are one time (a FAT card keeps times to 2 seconds) (D16)

# Lines of ours, all drafts (v26 drive safety). {drive}, {folder}, {n}, {names} are filled in where they are said.
OUR_WORDS = {
    "cant_read": ("This backup's own list of files can't be read right now, so I haven't copied anything more into "
                  "its folder. Nothing on the card or the drive was changed. Tell the Assistant."),
    "cant_save": ("I couldn't save this backup's own records on the drive just now, so it is not finished. "
                  "Nothing on the card was changed. Check the drive is plugged in and has room, then run it again: "
                  "it picks up where it left off."),
    "from_prev": ("(This backup's list of files could not be read, so I am carrying on from the copy of it saved just "
                  "before. Anything copied since is compared with the card, never copied over.)"),
    "carrying_on": ("  (carrying on a copy that was cut off: what was already copied is read once more and compared "
                    "with its record)"),
    "flushing": "Making sure everything is written to {drive}...",
    "recopied": ("{n} cop{ies} left by the earlier, cut-off run no longer read back as what was copied, though {its} date{s} "
                 "had not changed. I set {them} aside (nothing is deleted) and copied the card's own file{s} again: {names}"),
    "bad_left": ("{rel}: the copy on the drive no longer matches what was copied, and the original could not be read "
                 "whole just now, so I left the copy where it is."),
    "no_read_back": ("{rel}: the copy on the drive could not be read back just now, so it is not counted as checked. "
                     "I left it where it is."),
    "kept_aside": ("What the earlier run left of {n} file{s} no longer read back as what was copied, so it is set aside with "
                   "this backup's records (nothing is deleted). The original{s} {has} not been copied in {its} place yet: {names}"),
    "unlisted_card": "I couldn't read the folder {folder} on the card, so nothing in it was copied.",
    "unlisted_folder": "I couldn't read the folder {folder} inside it, so nothing in it was copied.",
    "unlisted_head_card": "Keep the card: not everything on it could be read",
    "unlisted_head_folder": "Not everything in the folder could be read",
    "unlisted_top": "I couldn't read {what} at all (the computer would not list it). Nothing was copied.",
    "not_here": ("{n} file{s} in this folder {is_} only in iCloud, not on this computer, so {they} could not be copied: "
                 "{names}. Let {them} download first (open the folder in iCloud Drive and wait until the cloud mark is "
                 "gone), then back the folder up again under a new name: the whole folder is copied again."),
    "not_here_head": "Not everything in the folder is on this computer",
    "gone_card": "{n} file{s} that would not copy {is_} no longer on the card, so {it} {is_} not part of this backup: {names}",
    "gone_folder": ("{n} file{s} that would not copy {is_} no longer in the folder, so {it} {is_} not part of this backup: "
                    "{names}"),
    "differs": "{rel} already exists at the destination and is different. Not overwritten; check it by hand.",
    "moved_aside": ("{n} file{s} already on the drive {was} different from the card's, so I moved {them} out of the way, as "
                    "you asked, and used the card's own: {names}. Nothing was deleted: what was there is kept in the "
                    "set-aside folder with this backup's records."),
    "too_big": ("{drive} is formatted in a way that can't hold a file over 4 GB, and one {what} {where} is {size}. "
                "Pick another drive."),
    "left_out": ("{n} folder{s} inside it {was} left out: {names}. Hidden folders, and links to folders kept somewhere "
                 "else, are not followed. If there are photos in {them} you want backed up, back {them} up on {own} own."),
    "left_out_all": "**Everything else in it, {files} ({size}), has been safely backed up and verified.**",
    "dead_links": "{n} link{s} in it point{v} to something that isn't there, so there was nothing to copy: {names}",
    "gone_kept": "What the earlier, failed copy left of {them} is kept with the backup's records (nothing is deleted).",
}


def hide(folder):
    """Hide the Studio's own folder in Finder (Mac) or Explorer (Windows). The name stays
    `_studio`, so every script and the report's links keep working; it is just not in their way."""
    this_computer.hide(folder)


def say(msg):
    """Print, but never let a closed pipe (someone ran us through `head`) stop the copy, the check of every file,
    the manifest or the report (the Oct 24 rule). Before Nov 6 a closed pipe stopped the backup part way, on a Mac
    too. What would have been printed goes nowhere from then on, as in sort.py, so the exit code (0 safe,
    1 problems, 2 stop, 3 paused, which night.py reads) is the backup's own and never Python's 120."""
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        # A PC only (as kit.py's say): Windows reports a reader that has gone away as "invalid argument" (EINVAL),
        # not as a broken pipe. A Mac raises anything else, as before. unproven on a real PC
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def sha256_of(path, past_memory=False, beat=None):
    """The fingerprint of a file's bytes. past_memory (D7, only with READ_BACK_FROM_DRIVE): the computer is asked
    not to answer this read from its own memory, so it really comes from the drive (a Mac only).
    beat (T4): called after every block that really came back, so whoever is watching knows a long read is moving."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if past_memory:
            this_computer.read_past_memory(f)
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
            if beat is not None:
                beat()
    return h.hexdigest()


def _units(name):
    """How long a name is the way a drive counts it (255 is the most Mac and Windows drives take)."""
    return len(str(name).encode("utf-16-le", "surrogatepass")) // 2


def short_scratch(dst):
    """The short scratch name for a photo whose own name leaves no room for ours (N5): always the same one for the same
    photo, and it still ends .studio-partial, which is what the home page's progress looks for."""
    dst = Path(dst)
    mark = hashlib.sha256(dst.name.encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return dst.with_name(f"copying-{mark}.studio-partial")


def open_scratch(dst):
    """(the scratch file a copy is written to, opened) for dst. The photo's name plus ".studio-partial", as always; only
    when that is longer than the drive takes, a short name of ours (N5: a photo whose name had 241 to 255 characters
    could never be copied, though the drive takes the name itself)."""
    tmp = dst.with_name(dst.name + ".studio-partial")
    # unproven on a real PC: there the whole path may be what is too long, with our ending and not without it
    if _units(tmp.name) > 255 or (this_computer.path_too_long(tmp) and not this_computer.path_too_long(dst)):
        tmp = short_scratch(dst)
        return tmp, open(tmp, "wb")
    try:
        return tmp, open(tmp, "wb")
    except OSError as e:
        if e.errno != errno.ENAMETOOLONG:      # (a drive that counts another way: some network drives count bytes)
            raise
    tmp = short_scratch(dst)
    return tmp, open(tmp, "wb")


def aside_name(name, ending=""):
    """name + ending, with the name cut short when the two together are longer than a drive takes."""
    while _units(name + ending) > 255:
        stem, dot, ext = name.rpartition(".")
        if not dot or not stem or len(ext) > 20:
            name = name[:-1]
        else:
            name = stem[:-1] + dot + ext
    return name + ending


def copy_with_hash(src, dst, beat=None):
    """Copy src to dst, hashing the bytes as they are read, then re-read dst from disk and hash that too.
    With READ_BACK_FROM_DRIVE (off; see the note at the top) the copy is written past the computer's memory, the
    drive is told to write everything down, and the read-back is asked for from the drive itself.
    The copy gets the card file's times and nothing else of it (T2, T28): not the camera's Protect mark, which made a
    locked copy that could never be sorted, and no other mark, since one the drive refuses ("archive" switched off)
    used to stop a copy that was whole.
    beat (T4): called as the read-back goes along (sha256_of)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    with open(src, "rb") as fi:
        tmp, scratch = open_scratch(dst)
        with scratch as fo:
            if READ_BACK_FROM_DRIVE:
                this_computer.read_past_memory(fo)   # what is written is not kept in memory to answer the read-back
            for block in iter(lambda: fi.read(CHUNK), b""):
                h.update(block)
                fo.write(block)
            fo.flush()
            os.fsync(fo.fileno())
    # The file only gets its real name once every byte is on disk. On a PC the virus checker often has a file
    # open just after it is written, so the rename waits a moment there rather than stopping the copy.
    this_computer.replace(tmp, dst)
    this_computer.copy_times(src, dst)
    if READ_BACK_FROM_DRIVE:
        this_computer.flush_drive(dst)           # the drive's own cache too, before anything is read back
        return h.hexdigest(), sha256_of(dst, past_memory=True, beat=beat)
    return h.hexdigest(), sha256_of(dst, beat=beat)


def cloud_stub_name(fn):
    """The photo's own name when fn is the hidden stand-in an older macOS keeps for a file that is only in iCloud
    (".IMG_9005.JPG.icloud" -> "IMG_9005.JPG"), else None. Such a stand-in cannot be read as the photo."""
    if fn.startswith(".") and fn.endswith(".icloud") and len(fn) > len("..icloud"):
        return fn[1:-len(".icloud")]
    return None


def could_be_theirs(parent, name):
    """N1: is this folder one the backup leaves out (a link to a folder, or a hidden folder) that could hold files of the
    photographer's? Never the computer's own, never the Assistant's, never one with nothing in it."""
    if name in SKIP_DIRS or name in OWN_DOT_DIRS or name.startswith(".Trash"):
        return False
    path = os.path.join(parent, name)
    if not (name.startswith(".") or os.path.islink(path)):
        return False
    try:
        with os.scandir(path) as inside:
            return any(x.name not in OWN_FILES and not x.name.startswith("._") for x in inside)
    except OSError:
        return True          # it won't be looked into: it may hold anything


def points_nowhere(path):
    """A link whose file is not there (N1). A real file that can't be read is not one."""
    try:
        if not os.path.islink(path):
            return False
        os.stat(path)
        return False
    except FileNotFoundError:
        return True
    except OSError as e:
        return e.errno == errno.ELOOP          # a link that only leads back to itself


def old_junction(path):
    """D6, a PC only: one of the signposts Windows keeps in Documents and other folders for old programs ("My Pictures",
    "My Music"), which only points at a folder kept elsewhere and always refuses to be listed. Not a folder that could
    not be read. unproven on a real PC"""
    if not this_computer.WINDOWS:
        return False
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) == 0xA0000003      # IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def inventory_full(root, cloud=False):
    """Everything inventory() tells, plus what it could NOT tell (v26 drive safety), as a dict:
      "files"     [(path, size)], every file worth copying, in the order they are copied (as inventory()).
      "skipped"   how many hidden system files (._ sidecars, .DS_Store) were left behind on purpose.
      "unlisted"  the folders the computer would not list, as the source names them ("DCIM/101CANON"; "." is the
                  top itself). Nothing inside such a folder is in "files": it was never seen (D6). The folders
                  skipped on purpose (dot folders, the computer's own) are never listed at all, so a locked
                  .Trashes or .Spotlight-V100 on a card never shows up here.
      "not_here"  with cloud=True only (a folder being backed up, never a memory card): the photos whose only
                  trace is a ".<name>.icloud" stand-in, by the name the photo would have ("Exports/IMG_9005.JPG").
                  They are not counted as hidden system files and are not copied (D13). With cloud=False such a
                  file is a hidden file like any other, exactly as before.
      "left_out"  the folders left out on purpose that could hold files of theirs (N1): links to a folder somewhere else
                  (never followed) and hidden folders of their own, each only when there is something in it. The
                  computer's own housekeeping folders and the Assistant's are never named. With cloud=True only, too:
                  a memory card is never asked.
      "dead_links" links that point at nothing. There is nothing to copy, so they are not in "files" (N1: before, each
                  one was "could not read" on every run, for ever).
      "complete"  True when every folder was listed without an error."""
    root = Path(root)
    files, unlisted, not_here, left_out, dead_links = [], [], [], [], []
    skipped = 0

    def could_not_list(e):
        where = getattr(e, "filename", None)
        try:
            rel = Path(where).relative_to(root).as_posix() if where else "?"
        except (ValueError, TypeError):
            rel = str(where)
        if where and old_junction(where):
            return
        if rel not in unlisted:
            unlisted.append(rel)

    for dirpath, dirnames, filenames in os.walk(root, onerror=could_not_list):
        for d in dirnames if cloud else ():
            if could_be_theirs(dirpath, d):
                left_out.append((Path(dirpath) / d).relative_to(root).as_posix())
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.startswith("."):
                real = cloud_stub_name(fn) if cloud else None
                if real:
                    not_here.append((Path(dirpath) / real).relative_to(root).as_posix())
                else:
                    skipped += 1
                continue
            if fn.endswith(".studio-partial"):
                continue
            p = Path(dirpath) / fn
            try:
                files.append((p, p.stat().st_size))
            except OSError:
                if points_nowhere(p):
                    dead_links.append(p.relative_to(root).as_posix())
                    continue
                files.append((p, -1))
    files.sort(key=lambda t: str(t[0]).lower())
    return {"files": files, "skipped": skipped, "unlisted": sorted(unlisted), "not_here": sorted(not_here),
            "left_out": sorted(left_out), "dead_links": sorted(dead_links), "complete": not unlisted}


def inventory(root):
    """Every file worth copying, plus a count of the hidden Mac system files
    (._ sidecars, .DS_Store) left behind on purpose, so the report's numbers
    match what they see in Finder. (The two-value form of inventory_full, for its other callers.)"""
    got = inventory_full(root)
    return got["files"], got["skipped"]


def free_bytes(path):
    return this_computer.free_bytes(path)


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


def biggest_does_not_fit(files, place, folder=False):
    """T32: plain words when the drive at `place` can't hold the biggest of these files at all (a drive formatted FAT32
    takes no file of 4 GB or more), else None. files: [(anything with a path in it, size)]. The drive is only asked about its
    format when there is a file that big, so an ordinary card costs nothing."""
    name, size = max(files, key=lambda t: t[1], default=("", 0))
    if size <= this_computer.FAT_FILE_LIMIT:
        return None
    limit = this_computer.file_limit(place)
    if limit is None or size <= limit:
        return None
    size_words = f"{size / 1e9:.1f}"
    return OUR_WORDS["too_big"].format(
        drive=this_computer.drive_called(place) or "That drive", what="clip" if clips.is_clip(str(name)) else "file",
        where="in this folder" if folder else "on this card", size=(size_words[:-2] if size_words.endswith(".0") else size_words) + " GB")


def media_info(path):
    """Camera, lens, date for photos; duration for video. Best effort, never fatal."""
    ext = path.suffix.lower()
    out = {}
    try:
        if ext in (".mov", ".mp4", ".m4v", ".mxf"):
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=creation_time",
                                "-of", "json", str(path)], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
            d = json.loads(r.stdout or "{}").get("format", {})
            if d.get("duration"):
                out["seconds"] = round(float(d["duration"]), 1)
            if d.get("tags", {}).get("creation_time"):
                out["taken"] = d["tags"]["creation_time"]
        elif ext in MEDIA and shutil.which("identify"):
            r = subprocess.run(["identify", "-format", "%[EXIF:DateTimeOriginal]|%[EXIF:Model]|%[EXIF:LensModel]|%wx%h",
                                str(path) + "[0]"], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
            parts = (r.stdout.strip().split("|") + ["", "", "", ""])[:4]
            if parts[0]:
                out["taken"] = parts[0]
            if parts[1]:
                out["camera"] = parts[1]
            if parts[2]:
                out["lens"] = parts[2]
            if parts[3]:
                out["size"] = parts[3]
    except Exception:
        pass
    return out


DIFFERS = "exists and differs"   # the record of a file that was already at the destination and is not the card's


def identity(path):
    """[size, modified time, file number] of what is at path now, or None when nothing is there. Kept with a
    failed copy, so a later run can tell its own half-done file from one somebody put there since."""
    try:
        st = os.stat(path)
        return [st.st_size, st.st_mtime_ns, st.st_ino]
    except OSError:
        return None


def ours_to_redo(rec, dst):
    """True only when what is at dst is the backup's own failed copy (a copy that broke off, or one whose check
    failed), which may be written again. Anything else at dst (a file that was there before, or one the backup
    copied and checked that has changed since) is compared and never written over.

    Nov 6 review: a second run used to read the saved "exists and differs" record as "we have been here before"
    and copy the card's file over the one that was there, then report everything safe."""
    if not rec or rec.get("ok") or rec.get("note") == DIFFERS:
        return False
    if "left" in rec:            # written since Nov 6: exactly what the failed copy left behind (None: nothing)
        return rec["left"] is not None and rec["left"] == identity(dst)
    return True                  # an older record of a failed copy: only ever the backup's own file


def can_read(path):
    """Can the first byte of this file be read right now? (Reading a file that is only in iCloud asks for it.)"""
    try:
        with open(path, "rb") as f:
            f.read(1)
        return True
    except OSError:
        return False


def same_time(a, b):
    """Are two files' modified times one time? Within SAME_TIME seconds: a FAT card keeps times to 2 seconds, and
    a drive may round the time the copy was given."""
    try:
        return abs(os.stat(a).st_mtime - os.stat(b).st_mtime) <= SAME_TIME
    except OSError:
        return False


def set_aside_mismatch(dst, dest_root, rel):
    """Move one of the backup's OWN copies that no longer reads as its record out of the way, into
    <dest>/_studio/set-aside/<its path>.studio-mismatch (a rename on the same drive; never deleted, never over a
    file: a name already taken gets .2, .3...). The place it was put, as the records spell it (under _studio), or
    None when it could not be moved, and then it is where it was. A copy an older version made locked (T2: it took
    the camera's Protect mark along) is unlocked first, or it could not be moved."""
    base = Path(dest_root) / "_studio" / "set-aside" / rel
    try:
        this_computer.clear_lock_mark(dst)
        base.parent.mkdir(parents=True, exist_ok=True)
        for n in range(1, 100):
            there = base.with_name(aside_name(base.name, ("" if n == 1 else f".{n}") + ".studio-mismatch"))
            if this_computer.rename_new(str(dst), str(there)):
                return there.relative_to(Path(dest_root) / "_studio").as_posix()
    except OSError:
        return None
    return None


def set_aside_theirs(dst, dest_root, rel, note):
    """T30, only after their yes (--set-aside-differing): move a file that is NOT the backup's own (it was there before,
    or they saved it again since) out of the way, into <dest>/_studio/set-aside/<its path>, so the card's file can be
    copied. A rename on the same drive: never deleted, never over a file (a name already taken there gets .2, .3...
    before its ending, so it still opens). note(place) is called BEFORE the move, so a stop in between leaves a
    record of where it was going. After the move the file is proved to be the same one: by its identity on the drive,
    or, on a drive that numbers a file afresh when it is renamed, by reading it. True when it is out of the way;
    False: nothing moved, and it is where it was."""
    base = Path(dest_root) / "_studio" / "set-aside" / rel
    there = None
    try:
        if os.path.islink(dst) or not Path(dst).is_file():
            return False
        before, print_before = identity(dst), sha256_of(dst)
        base.parent.mkdir(parents=True, exist_ok=True)
        for n in range(1, 100):
            there = base.with_name(base.name if n == 1 else aside_name(base.stem, f".{n}{base.suffix}"))
            if os.path.lexists(there):
                continue
            note(there.relative_to(Path(dest_root) / "_studio").as_posix())
            if not this_computer.rename_new(str(dst), str(there)):
                continue
            if identity(there) == before or sha256_of(there) == print_before:
                return True
            this_computer.rename_new(str(there), str(dst))       # not the file that was moved: put back, and say so
            return False
    except OSError:
        return there is not None and os.path.lexists(there) and not os.path.lexists(dst)
    return False


def reads_the_same(dst, fingerprint, beat=None):
    """D16: does this copy still read as its record? True, False, or None when the drive would not give it back (asked
    twice): an error is not a mismatch, and a good copy is never called damaged because of one."""
    for last in (False, True):
        try:
            return sha256_of(dst, beat=beat) == fingerprint
        except OSError:
            if last:
                return None
            time.sleep(0.2)


def original_whole(src, entry, beat=None):
    """D16: can the original be read to its end right now, and is it the very file that was copied? Asked before a copy
    on the drive is moved out of the way: it may be the only one there is."""
    try:
        return sha256_of(src, beat=beat) == (entry.get("card_sha256") or entry.get("sha256"))
    except OSError:
        return False


def another_files_copy(manifest, key, label, dst, dest_root):
    """T30: is what sits at dst this backup's own checked copy of ANOTHER file, whose name differs only in capitals or
    in how an accent is spelled (two files in the folder, one name to the drive)? Then it is not a stranger's."""
    fold = this_computer.name_key(key).casefold()
    for k, e in manifest["files"].items():
        if k == key or not (e.get(label) or {}).get("ok") or this_computer.name_key(k).casefold() != fold:
            continue
        try:
            if os.path.samefile(Path(dest_root) / k, dst):
                return True
        except OSError:
            continue
    return False


def note_protected(src, entry):
    """T2: a photo protected in the camera is locked on the card. The copy is not (a locked copy can't be sorted), so
    the mark is kept on record: "locked": true on its entry. Every other entry is what it always was."""
    if this_computer.locked_mark(src):
        entry["locked"] = True


def let_go_of_gone(manifest, src, dest, files, complete):
    """T29: a file that would not copy, and that has since been taken off the card, moves from the list of files to
    manifest["no_longer_on_card"] ({name: its entry}), so the copy, the sorter and the report all count the same
    files. Before, the copy said all safe and the sorter refused for good over the one unchecked entry.

    Only when the card listed completely this time (`complete`; `files` is that whole listing), and the file is
    really not there when it is asked for by name: a card that answered badly for a moment never has a file marked
    as gone. What the failed copy left under the photo's own name (the backup's own file, never one of theirs), and
    its scratch file, are set aside, since they may be all there is of that photo; if they can't be, or what is
    there is theirs, the entry stays where it is and nothing changes. A file that is back on the card leaves the
    list again."""
    src, dest = Path(src), Path(dest)
    try:
        if not complete or not src.is_dir():
            return
    except OSError:
        return
    on_card = {p.relative_to(src).as_posix() for p, _ in files}
    gone = {k: e for k, e in (manifest.get("no_longer_on_card") or {}).items() if k not in on_card}
    for key, entry in list(manifest["files"].items()):
        rec = entry.get("dest") or {}        # none at all: the card would not even say how big the file was
        if key in on_card or rec.get("ok") or (entry.get("second") or {}).get("ok") or os.path.lexists(src / key):
            continue
        dst = dest / key
        if rec.get("set_aside"):         # D16: an earlier copy of it is kept already; the report says so
            entry["set_aside"] = rec["set_aside"]
        if rec.get("doubt") and entry.get("sha256") and reads_the_same(dst, entry["sha256"]):
            rec.clear()                  # D16: it only would not read back that time. It is the photo, whole, in its place
            rec.update({"ok": True, "reread": datetime.now().isoformat(timespec="seconds")})
            continue
        if os.path.lexists(dst):
            aside = set_aside_mismatch(dst, dest, key) if ours_to_redo(rec, dst) else None
            if aside is None:
                continue
            entry.setdefault("set_aside", aside)
        scratch = dst.with_name(dst.name + ".studio-partial")      # a copy that broke off half way through the file
        try:
            if not scratch.is_file():
                scratch = short_scratch(dst)       # N5: the short one, for a very long name
        except OSError:
            scratch = short_scratch(dst)
        if scratch.is_file():
            aside = set_aside_mismatch(scratch, dest, key + ".studio-partial")
            if aside and "set_aside" not in entry:
                entry["set_aside"] = aside
        gone[key] = manifest["files"].pop(key)
    if gone:
        manifest["no_longer_on_card"] = gone
    else:
        manifest.pop("no_longer_on_card", None)


def move_theirs(manifest, key, label, dst, dest_root, rel, save):
    """set_aside_theirs, with its place on record in manifest["moved_aside"] before the file moves (T30)."""
    rows = [r for r in manifest.get("moved_aside") or []       # a row whose move never happened goes
            if not (r.get("file") == key and r.get("copy") == label
                    and not os.path.lexists(Path(dest_root) / "_studio" / str(r.get("set_aside"))))]
    row = {"file": key, "copy": label, "set_aside": None, "when": datetime.now().isoformat(timespec="seconds")}

    def note(place):
        row["set_aside"] = place
        manifest["moved_aside"] = rows + [row]
        if save:
            save()

    if set_aside_theirs(dst, dest_root, rel, note):
        return True
    if rows:
        manifest["moved_aside"] = rows
    else:
        manifest.pop("moved_aside", None)
    return False


def run_copy(label, files, src_root, dest_root, manifest, dry, save=None, budget=None, carrying_on=False, cloud=False,
             set_aside=False):
    """Copy every file into dest_root, verify, and record. Returns a list of problems (strings).
    `save()` is called after every file so progress survives an interruption; `budget` (seconds) makes the run
    stop cleanly after that long, to be continued by running the same command again.

    carrying_on (D16): this run carries on a copy that was cut off, or that ended with problems. A file the records
    already have as copied and checked is then READ AGAIN and compared with its recorded fingerprint before it is
    counted (its size alone is no proof: a drive that lost power can leave a file of the right size and the wrong
    bytes), and its record is marked "reread" so the next retry does not read it again. One that no longer reads
    the same: if its time is still the card file's and it has not grown, it is the backup's own bad copy: it is set
    aside (set_aside_mismatch) and the card's file is copied afresh, and manifest["recopied"] names it once that copy
    has passed its check. It is only ever moved when the card's file has just been read whole and is the one that was
    copied; otherwise, and when the drive will not give the copy back, it stays where it is, on record as in doubt
    ("doubt": not counted, looked at again next time). If its time differs, or it is bigger than the card's file,
    it is theirs (saved again since): left where it is, "exists and differs", exactly as before.
    A finished backup run a second time (carrying_on False) skips every file on its size, as it always has.

    cloud (D13): what is backed up is a folder, not a card. A file the computer says is only in iCloud is read
    like any other (reading it makes the Mac fetch it); only when that read fails is it named in
    manifest["not_here"] instead of stopping the copy.

    set_aside (T30, after their yes): a file an EARLIER run already reported as "exists and differs" is moved into the
    backup's set-aside folder (set_aside_theirs) and the card's file is copied in its place; manifest["moved_aside"] names
    it. One that is only found now is reported, as always: they have not been asked about it yet."""
    problems = []
    t_start = time.time()
    saved_at = time.monotonic()
    done = 0
    total = len(files)
    t0 = time.time()
    pause = 0.0
    try:   # for the tests only: a wait after each file, so a copy of small pretend photos can be cut off part way
        pause = float(os.environ.get("STUDIO_BACKUP_PAUSE_FOR_TESTS") or 0)
    except ValueError:
        pass
    # v41 (Nicole, Dec 14: "it should just be going like 100, 101"): a backup started from the home page
    # (backup_job.py names the file) is told file by file in a small file of its own, never in the printed lines,
    # so the chat's backup prints exactly what it always did. Best effort: a file that can't be written never
    # stops the copy.
    progress = Progress(os.environ.get("STUDIO_BACKUP_PROGRESS") if label == "dest" else None, total)
    beat = progress.beat if progress.path is not None else None     # T4: a long read is told to the page's job too
    for p, size in files:
        progress.tell(done)
        rel = p.relative_to(src_root)
        key = rel.as_posix()  # one spelling in the records on a Mac and a PC, so a drive can move between them
        entry = manifest["files"].setdefault(key, {"size": size})
        dst = dest_root / rel
        if size < 0:
            problems.append(f"Could not read {rel} on the source. Left alone.")
            continue
        if dry:
            done += 1
            continue
        # already copied and verified on a previous run: check size, trust the recorded hash, skip
        rec = entry.get(label)
        whole = bool(rec and rec.get("ok") and dst.exists() and dst.stat().st_size == size)
        if whole and not (carrying_on and not rec.get("reread") and entry.get("sha256")):
            done += 1
            continue
        if carrying_on and rec and (rec.get("ok") or rec.get("doubt")) and dst.exists() and entry.get("sha256"):
            # D16: carrying on after a cut-off. Read it once more before it is counted. (One of another size is
            # not read: it can't be the same. It is still asked whose it is, just below.)
            there = dst.stat().st_size
            same = reads_the_same(dst, entry["sha256"], beat) if there == size else False
            if same:
                if rec.get("doubt"):
                    entry[label] = rec = {"ok": True}
                rec["reread"] = datetime.now().isoformat(timespec="seconds")
                done += 1
                if save and time.monotonic() - saved_at > REREAD_SAVE:
                    save()
                    saved_at = time.monotonic()
                if done % 25 == 0 or done == total or size > 200 * 1024 * 1024:
                    say(f"  {label}: {done}/{total} files, {time.time() - t0:.0f} s")
                if budget and time.time() - t_start > budget:
                    problems.append("PAUSED")
                    break
                continue
            ours = same_time(dst, p) and there <= size
            if (same is None and not ours) or (ours and not original_whole(p, entry, beat)):
                problems.append(OUR_WORDS["no_read_back" if same is None else "bad_left"].format(rel=rel))
                entry[label] = {"ok": False, "note": "in doubt: it was not moved", "doubt": True, "left": identity(dst)}
                continue
            aside = set_aside_mismatch(dst, dest_root, rel) if ours else None
            if aside is None:
                # theirs (saved again since the copy), or it could not be moved: never written over, as before
                problems.append(OUR_WORDS["differs"].format(rel=rel))
                entry[label] = {"ok": False, "note": DIFFERS}
                continue
            entry[label] = rec = {"ok": False, "note": "set aside: it no longer read as its record", "left": None, "set_aside": aside}
            if save:
                save()
            say(f"  {rel}: the copy from the earlier run no longer matched; set aside, copying the card's file again")
        kept = {"set_aside": rec["set_aside"]} if rec and rec.get("set_aside") else {}   # carried until the new copy is checked
        if dst.exists() and not ours_to_redo(rec, dst):
            # something is already there that is not our own failed copy: never overwrite, compare instead,
            # on every run, so it stays at the top of the report until someone has looked at it
            try:
                if dst.stat().st_size == size and sha256_of(dst, beat=beat) == (entry.get("sha256") or sha256_of(p, beat=beat)):
                    entry["sha256"] = entry.get("sha256") or sha256_of(p, beat=beat)
                    entry[label] = {"ok": True, "note": "already there, identical"}
                    note_protected(p, entry)
                    done += 1
                    continue
            except OSError:
                pass
            told_before = bool(rec) and rec.get("note") == DIFFERS
            if not (set_aside and told_before and can_read(p) and not another_files_copy(manifest, key, label, dst, dest_root)
                    and move_theirs(manifest, key, label, dst, dest_root, rel, save)):
                problems.append(OUR_WORDS["differs"].format(rel=rel))
                entry[label] = {"ok": False, "note": DIFFERS}
                continue
            entry[label] = {"ok": False, "note": "set aside, as they asked", "left": None}
            say(f"  {rel}: the different file on the drive is set aside, as you asked; copying the card's own")
        this_computer.clear_lock_mark(dst)   # only ever our own failed copy by now, or nothing at all (T2)
        try:
            src_hash, dst_hash = copy_with_hash(p, dst, beat=beat)
        except OSError as e:
            if cloud and not dst.exists() and this_computer.cloud_only(p) and not can_read(p):
                # D13: a file that is only in iCloud and would not come down. Named, never a failed backup.
                manifest["files"].pop(key, None)
                if key not in manifest.setdefault("not_here", []):
                    manifest["not_here"].append(key)
                continue
            problems.append(f"{rel} would not copy ({e.__class__.__name__}: {e}). Stopped this copy.")
            entry[label] = {"ok": False, "note": str(e), "left": identity(dst), **kept}
            break
        if label == "dest" and "turned" in entry:
            # a clip an earlier step turned upright in this very copy, copied afresh: it is as the card has it again,
            # so the records no longer say it is turned
            entry.pop("turned", None)
            entry.pop("card_sha256", None)
        if entry.get("card_sha256") != src_hash:     # (a second copy of a turned clip: the first copy's own fingerprint stays)
            entry["sha256"] = src_hash
        if src_hash != dst_hash:
            problems.append(f"{rel} copied but the check failed (the copy does not match the original). Stopped.")
            entry[label] = {"ok": False, "note": "hash mismatch", "left": identity(dst), **kept}
            break
        entry[label] = {"ok": True}
        if kept:         # D16: said only now that the card's own file is on the drive again, and checked
            manifest.setdefault("recopied", []).append({"file": key, "copy": label, "set_aside": kept["set_aside"],
                                                        "when": datetime.now().isoformat(timespec="seconds")})
        note_protected(p, entry)
        done += 1
        progress.copied(size, rel.as_posix(), done)
        if save:
            save()
        if pause:
            time.sleep(pause)
        if done % 25 == 0 or done == total or size > 200 * 1024 * 1024:
            say(f"  {label}: {done}/{total} files, {time.time() - t0:.0f} s")
        if budget and time.time() - t_start > budget:
            problems.append("PAUSED")
            break
    progress.tell(done, final=True)
    return problems


class Progress:
    """How far the copy is, for the home page's Backing up panel (v41): {"done", "total", "copied", "secs",
    "last", "at"}. "n", "copied" and "secs" are the files and bytes this run really copied and the time that took, so the time
    left is never thrown off by files skipped as already done. "last" is the last file copied AND checked (its
    place in the backup, as the records spell it), for its small preview. Written whole (a temporary file put in
    its place), at most about three times a second. No path given: does nothing.
    "beat" (T4) goes up every few seconds while a file is being read back: reading one very large clip back from a
    slow drive moves none of the other numbers, and the page's job took that for a drive that had stopped."""

    BEAT_EVERY = 3.0      # seconds

    def __init__(self, path, total):
        self.path = Path(path) if path else None
        self.total = total
        self.copied_bytes = self.n = self.beats = self.done = 0
        self.secs = 0.0
        self.last = None
        self.t0 = time.time()
        self.wrote = 0.0

    def tell(self, done, final=False):
        if self.path is not None:
            self._write(done, final, 1.0)

    def copied(self, size, rel, done):
        if self.path is None:
            return
        self.copied_bytes += max(0, size)
        self.n += 1
        self.secs = time.time() - self.t0
        self.last = rel
        self._write(done, False, 0.3)

    def beat(self):
        """T4: some of a file has just been read (sha256_of). Told at most every BEAT_EVERY seconds."""
        if self.path is None or time.time() - self.wrote < self.BEAT_EVERY:
            return
        self.beats += 1
        self._write(self.done, False, 0)

    def _write(self, done, final, every):
        self.done = done
        now = time.time()
        if not final and now - self.wrote < every:
            return
        self.wrote = now
        info = {"done": done, "total": self.total, "n": self.n, "copied": self.copied_bytes, "secs": round(self.secs, 2),
                "last": self.last, "final": bool(final), "at": round(now, 2), "beat": self.beats}
        try:
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(info), encoding="utf-8")
            # ours (v41 fix): ONE try, never this_computer.replace's patient three seconds. On a PC a program that
            # has the file open right then (the job reading it, a virus checker) makes the replace refuse, and the
            # patient way made the COPY wait about three seconds for every photo while that lasted. This write is
            # simply skipped instead; the next one, a moment later, tells the page.
            this_computer.replace(tmp, self.path, tries=1)
        except Exception:  # noqa: BLE001  (the panel is a nicety; the copy never waits on it)
            pass


def not_this_card(manifest, src, files, name):
    """None when the backup these records describe was made from this card; otherwise plain words saying it was
    not. Every file the records say was copied must still be on the card at the size it had, and the three
    smallest photos among them must still read the same, byte for byte (about a second). A card with photos
    added since passes only when that backup was cut off part way (it carries on and copies them); after a
    finished backup, which may already be sorted into shoots, the card gets a backup of its own.

    Nov 6 review: two cards backed up on the same day under the same name land in one folder (with no name given,
    both are "<weekday> card"). When the first card's backup had not finished, the second card was taken for it:
    nothing of the second card was copied, and the report said the photos were safe, so the second card could have
    been formatted with its photos on it alone."""
    if manifest.get("sample"):
        files = list(files)[:manifest["sample"].get("kept", 0)]   # a sample backup only ever holds its sample
    copied = {k: e for k, e in (manifest.get("files") or {}).items()
              if any((e.get(label) or {}).get("ok") for label in ("dest", "second"))}
    if not copied:
        return None
    on_card = {p.relative_to(src).as_posix(): (p, s) for p, s in files}
    off = [k for k, e in copied.items() if k not in on_card or on_card[k][1] != e.get("size")]
    if not off:
        hashed = [k for k in copied if copied[k].get("sha256")]
        photos = [k for k in hashed if Path(k).suffix.lower() in MEDIA] or hashed
        for k in sorted(photos, key=lambda k: (copied[k].get("size") or 0, k))[:3]:
            try:
                # T41: the card's own fingerprint. A clip turned upright in the backup copy has a new one there, and
                # the card's is kept beside it.
                if sha256_of(on_card[k][0]) != (copied[k].get("card_sha256") or copied[k]["sha256"]):
                    off.append(k)
            except OSError:
                off.append(k)
    folder = manifest.get("session") or "that folder"
    if manifest.get("source_kind") == "folder":      # no memory card was read: the same two answers, about a folder
        again = f"Give this backup its own name, like \"{name.strip()} 2\", and run it again."
        if off:
            return (f"The folder \"{folder}\" on the drive already holds a backup made from a different folder (or from this "
                    f"one before photos in it were deleted or changed). So photos from two places never get mixed up, I won't "
                    f"put this one in there. {again}")
        if manifest.get("finished") and not manifest.get("problems") and any(k not in manifest["files"] for k in on_card):
            return (f"The folder \"{folder}\" on the drive already holds a finished backup of this folder, without the files "
                    f"that are in it now. So nothing gets mixed up, I won't add to it. {again} Everything in the folder is copied there.")
        return None
    again = f"Give this card its own name, like \"{name.strip()} 2\", and run it again."
    if off:
        return (f"The folder \"{folder}\" on the drive already holds a backup made from a different memory card (or from this "
                f"card before photos on it were deleted or changed). So photos from two cards never get mixed up, I won't put "
                f"this card in there. {again}")
    # The same card with photos taken since. A backup that was cut off part way just carries on and copies them;
    # one that had finished may already be sorted into shoots, so the new photos get a backup of their own.
    if manifest.get("finished") and not manifest.get("problems") and any(k not in manifest["files"] for k in on_card):
        when = ("made when not everything on it could be read" if manifest.get("unlisted")
                else "from before its newest photos were taken")
        return (f"The folder \"{folder}\" on the drive already holds a finished backup of this card, {when}"
                f". So nothing gets mixed up, I won't add to it. {again} Everything on the card is copied there.")
    return None


def source_kind(src):
    """"card" when what is being backed up is the top of a memory card (a folder a camera makes sits there), else
    "folder". Kept in the manifest (source_kind), so the report of a folder never talks about a memory card,
    least of all "safe to format" (Nov 23 review). A backup made before this has no such line and reads as a card."""
    try:
        import studio_file
        return "card" if studio_file.looks_like_card(src) else "folder"
    except ImportError:
        try:
            return "card" if (Path(src) / "DCIM").is_dir() else "folder"
        except OSError:
            return "card"


def whole_records(records):
    """True when the records in this folder describe a whole backup: every file copied and checked, no problems,
    no folder of the card left unread (D6) and no file left in iCloud (D13), and no sample marker left, or one
    that covered the whole card (asked for more files than the card held), which is dropped here. A sample of
    part of a card stays a sample: False. Records that can't be read: False."""
    mp = Path(records) / "manifest.json"
    # T19: read patiently (a list being saved at this instant is waited for); a list that is there and can't be
    # read is never a whole backup, and the version before never stands in for it here: "whole" is what puts a
    # card in the card list.
    state, manifest = record_file.look(mp)
    if state != "ok":
        return False
    files = manifest.get("files") or {}
    ok = bool(files) and not manifest.get("problems") and all((v.get("dest") or {}).get("ok") for v in files.values())
    if not ok:
        return False
    if manifest.get("unlisted") or manifest.get("not_here"):
        return False     # D6, D13: part of the card (or folder) was never read, so what was copied is not all of it
    smp = manifest.get("sample")
    if smp:
        if smp.get("kept", 0) < smp.get("of", 0):
            return False
        manifest.pop("sample")
        record_file.write_whole(mp, manifest, prev=True)
    return True


def not_copied(manifest, src, files, sampling=True):
    """The files on this card that the records do not have as copied and checked: on the drive, and in the second
    copy when there is one. Empty when the backup of this card is whole."""
    have = manifest.get("files") or {}
    if sampling and manifest.get("sample"):
        files = list(files)[:manifest["sample"].get("kept", 0)]   # a sample backup is whole once its sample is
    labels = ("dest", "second") if manifest.get("second") else ("dest",)
    return [k for k in (p.relative_to(src).as_posix() for p, _ in files)
            if not all(((have.get(k) or {}).get(label) or {}).get("ok") for label in labels)]


def _nearest(path):
    """The folder itself, or the nearest folder above it that is there."""
    p = Path(path)
    for q in (p, *p.parents):
        try:
            if q.exists():
                return q
        except OSError:
            continue
    return None


def _top_of_drive(path):
    p = Path(path)
    while p != p.parent and not os.path.ismount(str(p)):
        p = p.parent
    return p


def _own_disk(path):
    """True when a folder is on the computer's own disk, which is never formatted like a card."""
    if this_computer.WINDOWS:
        # unproven on a real PC: the drive Windows itself is on (C: nearly always)
        return os.path.splitdrive(str(path))[0].upper() == (os.environ.get("SystemDrive") or "C:").upper()
    return this_computer.drive_words(path) is None   # a Mac puts every other drive under /Volumes


def _drive_label(path):
    if this_computer.WINDOWS:
        letter = os.path.splitdrive(str(path))[0]
        if letter:
            return letter.upper()
    return this_computer.drive_words(path) or _top_of_drive(path).name or str(_top_of_drive(path))


def onto_itself(src, target, what):
    """Plain words when a copy would land on the drive it is copied from: the memory card itself, the same
    external drive, or inside the folder being copied. None when it goes somewhere else (or the place is not
    there at all, which is said elsewhere). `what` is "the backup" or "the second copy".

    Nov 6 review: on a PC the Studio File keeps the photo drive as a letter (E:\\), and Windows hands letters out
    in the order things are plugged in, so another day the card itself can be E:. The card was then copied onto
    itself, the check passed (both copies were on the card) and the report said it was safe to format. A Mac
    names the drive in the path, so there this only happens when the card itself was picked as the drive.
    The computer's own disk is allowed (a folder there backed up to a folder there): it is never formatted."""
    try:
        s = Path(src).expanduser().resolve()
        t = _nearest(Path(target).expanduser())
        if t is None:
            return None
        t = t.resolve()
        key = lambda p: os.path.normcase(str(p))   # on a PC, "E:\Card" and "e:\card" are one folder; a Mac: as is
        if any(key(q) == key(s) for q in (t, *t.parents)):
            return f"{what.capitalize()} would go inside the very folder being backed up. Pick a folder outside it."
        if os.stat(s).st_dev != os.stat(t).st_dev:
            return None
        card = (_top_of_drive(s) / "DCIM").is_dir()
        if not card and _own_disk(s):
            return None
        label = _drive_label(s)
    except (OSError, ValueError, RuntimeError):
        return None   # a card or drive that cannot be read is stopped by the checks beside this one
    hint = (" Is your photo drive plugged in? On a PC a drive can get a different letter from one day to the next."
            if this_computer.WINDOWS else " Pick the drive the photos should go to.")
    if card:
        return (f"{what.capitalize()} would go onto the memory card itself ({label}). I won't copy a card onto itself: "
                f"once the card is formatted, both copies would be gone.{hint}")
    return (f"{what.capitalize()} would go onto the same drive the photos are coming from ({label}). A copy there is not "
            f"a second place: if that drive fails, both are gone.{hint}")


def on_a_card(place):
    """D4: plain words when `place` is on a memory card (studio_file.is_card: the TOP of its drive looks like a card,
    nobody has said the drive is theirs, and the Assistant does not already use it), else None. Asked before
    anything at all is written there."""
    try:
        import studio_file
        return studio_file.CARD_WORDS if place is not None and studio_file.is_card(place) is not None else None
    except (ImportError, AttributeError, OSError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--dest", required=True, help="the session drive or folder")
    ap.add_argument("--second", default=None, help="the second copy: a folder on a second drive (never a cloud folder)")
    ap.add_argument("--name", required=True, help="session name, e.g. 'Johnson family beach'")
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, default today")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--set-aside-differing", action="store_true", help="ONLY after their yes: a file on the drive that an earlier run "
                    "reported as different from the card's is moved into the backup's set-aside folder (never deleted) and the card's own file is copied")
    ap.add_argument("--as-folder", action="store_true", help="what is backed up was picked as a folder (Back up a folder instead), whatever is inside it: its records never call it a memory card")
    ap.add_argument("--budget", type=float, default=None, help="seconds to work before pausing cleanly (run again to continue)")
    ap.add_argument("--sample", type=int, default=None, help="a TEST only: copy just the first N files of the card (in path order). "
                    "The records say it was a sample, the report says the card is not backed up, and the card is never marked safe.")
    a = ap.parse_args()

    # drive_root: on a PC a bare "E:" means the top of drive E (Python alone reads it as wherever it last was on E).
    # On a Mac it is Path() exactly.
    src = this_computer.drive_root(a.source).expanduser()
    if not src.is_dir():
        say(f"STOP: I can't find the source at {src}. Is the card in?")
        sys.exit(2)
    date = a.date or datetime.now().strftime("%Y-%m-%d")
    folder = this_computer.safe_name(f"{date} {a.name.strip()}", limit=120)
    dest = this_computer.drive_root(a.dest).expanduser() / folder
    second = this_computer.drive_root(a.second).expanduser() / folder if a.second else None

    # T19: this backup's own list of files, read once, before anything is decided from it. Damaged: the version
    # saved just before it (manifest.prev.json). There and unreadable with nothing to fall back on: stop in plain
    # words, with nothing copied (before, a Python error, or a copy made on top of records nobody could read).
    mpath = dest / "_studio" / "manifest.json"
    try:
        held, held_how = record_file.read(mpath)
    except record_file.Unreadable:
        say("STOP: " + OUR_WORDS["cant_read"])
        sys.exit(2)
    # D13: only a folder being backed up is asked about iCloud stand-ins; a memory card never is.
    a_folder_asked = a.as_folder or (held or {}).get("source_kind_asked") == "folder"
    inv = inventory_full(src, cloud=a_folder_asked or source_kind(src) != "card")
    files, skipped = inv["files"], inv["skipped"]
    if not files and inv["unlisted"]:
        say("STOP: " + OUR_WORDS["unlisted_top"].format(what="that folder" if a_folder_asked else "the card"))
        sys.exit(2)
    all_files = files
    sample = None
    if a.sample and a.sample < len(files):     # a sample that covers the whole card is simply the whole card
        # a sample for a test (Dustin, Nov 11: a two-card rehearsal without burning through space). Only the first
        # N files are copied; everything that follows reads "sample" in the records, and the card is never called safe.
        if a.sample < 1:
            say("STOP: --sample needs a number of files, 1 or more.")
            sys.exit(2)
        sample = {"kept": min(a.sample, len(files)), "of": len(files)}
        files = files[:sample["kept"]]
        say(f"A SAMPLE, for a test: the first {sample['kept']} of the card's {sample['of']} files. The card will NOT be backed up or marked safe.")
    total_bytes = sum(s for _, s in files if s > 0)
    media = [p for p, s in files if p.suffix.lower() in MEDIA]
    say(f"Source: {src}\n  {len(files)} files, {human(total_bytes)}, {clips.words_for(media)}")
    if not files:
        say("STOP: the card looks empty. Nothing to copy.")
        sys.exit(2)

    problems = []
    # never onto the card itself, and never into a folder that already holds another card's backup: both are
    # found here, before anything is written anywhere
    for what, place in (("the backup", dest), ("the second copy", second)):
        why = (onto_itself(src, place, what) or on_a_card(place)) if place is not None else None      # D4
        if why and why not in problems:
            problems.append(why)
    if held is not None:
        why = not_this_card(held, src, files, a.name)
        if why:
            problems.append(why)
    roots = [("dest", dest.parent)] + ([("second", second.parent)] if second else [])
    need_by_device = {}  # two folders on one physical drive need room for both copies
    for label, root in roots:
        if not root.exists():
            problems.append(f"The {'session drive' if label == 'dest' else 'second copy'} folder {root} is not there. Is the drive plugged in?")
            continue
        try:
            dev = os.stat(root).st_dev
        except OSError:
            dev = label
        need_by_device.setdefault(dev, {"roots": [], "need": 0})
        need_by_device[dev]["roots"].append(root)
        need_by_device[dev]["need"] += total_bytes * 1.05 + 2 * 1024 ** 3
    for d in need_by_device.values():
        fb = free_bytes(d["roots"][0])
        if fb is not None and fb < d["need"]:
            where = " and ".join(str(r) for r in d["roots"])
            problems.append(f"Not enough room on {where}: {human(fb)} free, about {human(d['need'])} needed "
                            f"(the card holds {human(total_bytes)}). Free up about {human(d['need'] - fb)} or pick another drive.")
    for label, root in roots:          # T32: before anything is copied, not at the clip that will not fit
        why = biggest_does_not_fit(files, root, folder=a_folder_asked or source_kind(src) != "card")
        if why and why not in problems:
            problems.append(why)
    if problems:
        for p in problems:
            say("STOP: " + p)
        sys.exit(2)

    if a.dry_run:
        say(f"Would copy to {dest}" + (f" and {second}" if second else "") + ". Nothing done (dry run).")
        return

    studio = dest / "_studio"
    studio.mkdir(parents=True, exist_ok=True)
    hide(studio)  # out of sight in Finder; they ask Claude for the report
    mpath = studio / "manifest.json"
    manifest = held if held is not None else {"session": folder, "source": str(src), "files": {}}
    if held is not None and held_how == "prev":
        say(OUR_WORDS["from_prev"])
    # D16: is this run carrying on a copy that was cut off, or that ended with problems? Asked of the records as
    # they were read, before this run changes them.
    carrying_on = bool(manifest.get("files")) and (not manifest.get("finished") or bool(manifest.get("problems")))
    manifest["source"] = str(src)
    # Picked as a folder on a page ("Back up a folder instead"): a folder, even when a card's DCIM folder is
    # inside it (a card dragged to the Desktop). No card was read, so no line may say a card is safe to format
    # (Nov 23 review). Once a backup's records say folder, a later run never turns it back into a card.
    manifest["source_kind"] = "folder" if (a.as_folder or manifest.get("source_kind_asked") == "folder") else source_kind(src)
    if a.as_folder:
        manifest["source_kind_asked"] = "folder"
    manifest["dest"] = str(dest)
    manifest["second"] = str(second) if second else None
    manifest["skipped_system_files"] = skipped
    # D6, D13: what this run could not read, on record for the report and for every "is this backup whole?" asked
    # later. Set afresh each run, so a folder that lists again is copied and the note goes.
    for key in ("unlisted", "not_here"):
        if inv[key]:
            manifest[key] = list(inv[key])
        else:
            manifest.pop(key, None)
    # N1: what was left out of a folder on purpose (never of a memory card), and links to nothing.
    for key in ("left_out", "dead_links"):
        if inv[key]:
            manifest[key] = list(inv[key])
        else:
            manifest.pop(key, None)
    for key in inv["dead_links"]:      # an earlier run counted it as a file it could not read; there is no file
        e = manifest["files"].get(key)
        if e is not None and not (e.get("dest") or {}).get("ok") and not (e.get("second") or {}).get("ok"):
            manifest["files"].pop(key)
    if sample:
        manifest["sample"] = sample
    elif a.sample:
        manifest.pop("sample", None)           # asked for more than the card holds: a whole backup
    manifest["started"] = manifest.get("started") or datetime.now().isoformat(timespec="seconds")

    t0 = time.time()
    kept = {"at": time.monotonic()}

    def save(final=False):
        """T19: the list of files is saved whole or not at all (record_file), never rewritten in place. The save
        after each file is quick and never stops the copy: no flush to the drive, one try; a save the drive or
        another program refuses at that instant is carried by the next file's save. About once a minute a patient
        save also keeps the version before (manifest.prev.json); if that one can't be made mid-copy it too is
        carried by the next. Only the saves at the start and the end of a run (final) may stop the run."""
        if not final and time.monotonic() - kept["at"] < KEEP_EVERY:
            record_file.write_whole(mpath, manifest, sync=False, patient=False)
            return
        try:
            record_file.write_whole(mpath, manifest, prev=True)
        except OSError:
            if final:
                raise
            return
        kept["at"] = time.monotonic()

    def save_or_stop():
        try:
            save(final=True)
        except OSError:
            say("STOP: " + OUR_WORDS["cant_save"])
            sys.exit(2)

    save_or_stop()     # the start of a run: the records are on the drive, whole, before the first file is copied
    recopied_before = len(manifest.get("recopied") or [])
    say(f"Copying to {dest}")
    if carrying_on:
        say(OUR_WORDS["carrying_on"])
    cloud = manifest["source_kind"] == "folder"
    problems += run_copy("dest", files, src, dest, manifest, False, save, a.budget, carrying_on=carrying_on, cloud=cloud,
                         set_aside=a.set_aside_differing)
    save_or_stop()
    if second and not problems:
        say(f"Second copy to {second}")
        (second / "_studio").mkdir(parents=True, exist_ok=True)
        hide(second / "_studio")
        left = (a.budget - (time.time() - t0)) if a.budget else None
        problems += run_copy("second", files, src, second, manifest, False, save, left if (left is None or left > 5) else 5,
                             carrying_on=carrying_on, cloud=cloud, set_aside=a.set_aside_differing)
        save_or_stop()
        try:
            record_file.write_whole(second / "_studio" / "manifest.json", manifest)
        except OSError:
            say("STOP: " + OUR_WORDS["cant_save"])
            sys.exit(2)
    if "PAUSED" in problems:
        done = sum(1 for e in manifest["files"].values() if e.get("dest", {}).get("ok"))
        say(f"PAUSED after {time.time() - t0:.0f} s: {done} of {len(files)} files copied and checked. Run the same command again to continue.")
        sys.exit(3)
    let_go_of_gone(manifest, src, dest, all_files, inv["complete"])     # T29

    # what's on it, for the report
    kinds = {}
    for p, s in files:
        kinds[p.suffix.lower() or "(none)"] = kinds.get(p.suffix.lower() or "(none)", 0) + 1
    sample = [p for p in media[:3]] + ([media[-1]] if len(media) > 3 else [])
    infos = {p.relative_to(src).as_posix(): media_info(p) for p in sample}
    taken = sorted(v["taken"] for v in infos.values() if v.get("taken"))

    ok_dest = sum(1 for e in manifest["files"].values() if e.get("dest", {}).get("ok"))
    ok_second = sum(1 for e in manifest["files"].values() if e.get("second", {}).get("ok")) if second else None
    if not manifest.get("not_here"):
        manifest.pop("not_here", None)
    if not problems:
        # D7 (the safe half): before the verdict is written, the drive is told to put everything it was handed
        # onto the disk itself, once, and waited for. A drive that refuses the full flush gets the ordinary one;
        # it is never an error. One line first, since on a slow drive this can take a while.
        say(OUR_WORDS["flushing"].format(drive=this_computer.drive_called(dest) or f"this {this_computer.COMPUTER}"))
        this_computer.flush_drive(mpath)
        if second:
            this_computer.flush_drive(second / "_studio" / "manifest.json")
    elapsed = time.time() - t0
    manifest["finished"] = datetime.now().isoformat(timespec="seconds")
    manifest["problems"] = problems
    if manifest.get("sample") and not a.sample and not not_copied(manifest, src, all_files, sampling=False):
        manifest.pop("sample")                 # run again without --sample, it copied the rest: a whole backup now
    manifest["taken"] = (f"{taken[0]} to {taken[-1]}" if len(taken) >= 2 else taken[0]) if taken else None
    manifest["work_seconds"] = manifest.get("work_seconds", 0) + elapsed  # across resumed runs
    save_or_stop()
    try:
        # T19: once more, so that at the end of a run the version before (manifest.prev.json) is this very list,
        # verdict and all, and not the list as it stood one save earlier. Whoever has to fall back on it then
        # reads what the backup really ended with. Best effort: the list itself is already saved.
        record_file.write_whole(mpath, manifest, prev=True)
    except OSError:
        pass

    a_folder = manifest.get("source_kind") == "folder"
    unlisted, not_here = manifest.get("unlisted") or [], manifest.get("not_here") or []
    recopied = (manifest.get("recopied") or [])[recopied_before:]
    # D6, D13, D16: what this run could not read, or had to copy again, said truthfully at the top. Only in those
    # cases; a card that lists fully and a copy that was never damaged get the report they always got.
    notes = [OUR_WORDS["unlisted_folder" if a_folder else "unlisted_card"].format(folder="the top folder" if u in (".", "?") else u)
             for u in unlisted]
    if not_here:
        n = len(not_here)
        notes.append(OUR_WORDS["not_here"].format(n=n, s="" if n == 1 else "s", is_="is" if n == 1 else "are",
                                                  they="it" if n == 1 else "they", them="it" if n == 1 else "them",
                                                  names=", ".join(not_here[:5]) + (" ..." if n > 5 else "")))
    if recopied:
        n = len(recopied)
        notes.append(OUR_WORDS["recopied"].format(n=n, ies="y" if n == 1 else "ies", was="was" if n == 1 else "were",
                                                  them="it" if n == 1 else "them", s="" if n == 1 else "s",
                                                  its="its" if n == 1 else "their",
                                                  names=", ".join(r["file"] for r in recopied[:5]) + (" ..." if n > 5 else "")))
    waiting = [k for k, e in manifest["files"].items()
               if any((e.get(x) or {}).get("set_aside") and not (e.get(x) or {}).get("ok") for x in ("dest", "second"))]
    if waiting:     # D16: on every report until the new copy is made
        n = len(waiting)
        notes.append(OUR_WORDS["kept_aside"].format(n=n, s="" if n == 1 else "s", has="has" if n == 1 else "have",
                                                    its="its" if n == 1 else "their",
                                                    names=", ".join(waiting[:5]) + (" ..." if n > 5 else "")))
    moved = list(dict.fromkeys(r["file"] for r in manifest.get("moved_aside") or []))
    if moved:       # T30: on every report of this backup, not only the run that did it: it is their file
        n = len(moved)
        one = n == 1
        notes.append(OUR_WORDS["moved_aside"].format(n=n, s="" if one else "s", was="was" if one else "were",
                                                     them="it" if one else "them",
                                                     names=", ".join(moved[:5]) + (" ..." if n > 5 else "")))
    left_out = manifest.get("left_out") or []
    if left_out:    # N1
        n = len(left_out)
        one = n == 1
        notes.append(OUR_WORDS["left_out"].format(n=n, s="" if one else "s", was="was" if one else "were",
                                                  them="it" if one else "them", own="its" if one else "their",
                                                  names=", ".join(left_out[:5]) + (" ..." if n > 5 else "")))
    if manifest.get("dead_links"):
        n = len(manifest["dead_links"])
        notes.append(OUR_WORDS["dead_links"].format(n=n, s="" if n == 1 else "s", v="s" if n == 1 else "",
                                                    names=", ".join(manifest["dead_links"][:5]) + (" ..." if n > 5 else ".")))
    gone = manifest.get("no_longer_on_card") or {}
    if gone:
        n = len(gone)
        one = n == 1
        line = OUR_WORDS["gone_folder" if a_folder else "gone_card"].format(
            n=n, s="" if one else "s", is_="is" if one else "are", it="it" if one else "they",
            names=", ".join(list(gone)[:5]) + (" ..." if n > 5 else "."))
        if any(e.get("set_aside") for e in gone.values()):
            line += " " + OUR_WORDS["gone_kept"].format(them="it" if one else "them")
        notes.append(line)
    lines = [f"# Report · {folder}", ""]
    if problems:
        lines += ["## Needs you first", ""] + [f"- {p}" for p in problems + notes] + [""]
        lines += [f"**Not finished.** {ok_dest} of {len(files)} files are copied and checked on the session drive. " + ("Nothing in the folder you backed up has been changed" if a_folder else "Nothing on the memory card has been changed") + "; run it again when the problem is fixed and it picks up where it left off.", ""]
    elif unlisted or not_here:
        # never "All N files", never "safe to format": part of the card (or the folder) was not read at all
        head = (OUR_WORDS["unlisted_head_folder" if a_folder else "unlisted_head_card"] if unlisted
                else OUR_WORDS["not_here_head"])
        lines += ["## Needs you first", ""] + [f"- {x}" for x in notes] + [""]
        read_bytes = sum(e.get("size") or 0 for e in manifest["files"].values())   # a file left in iCloud is not counted
        lines += [f"**{head}.** The {ok_dest} file{'' if ok_dest == 1 else 's'} that could be read ({human(read_bytes)}) "
                  f"{'is' if ok_dest == 1 else 'are'} copied, and every one was "
                  f"checked against {'the original' if a_folder else 'the card'}, byte for byte."
                  + (" They are on your drive and in your second copy." if second else ""), ""]
    else:
        if notes:
            lines += [f"- {x}" for x in notes] + [""]
        verdict = f"**All {len(files)} files ({human(total_bytes)}) have been safely backed up and verified.**"
        if left_out:     # N1: "All N files" of a folder that had more in it is not true; what was copied is
            verdict = OUR_WORDS["left_out_all"].format(files=f"{len(files)} file{'' if len(files) == 1 else 's'}", size=human(total_bytes))
        lines += [f"{verdict} Every one was checked against {'the original' if a_folder else 'the card'}, byte for byte."
                  + (" They are on your drive and in your second copy." if second else ""), ""]
    mac = "Mac " if this_computer.MAC else ""   # "hidden Mac system file" on a Mac, word for word as before; "hidden system file" on a PC
    skipped_note = f" ({skipped} hidden {mac}system file{'s' if skipped != 1 else ''} left behind, as they should be)" if skipped else ""
    lines += ["## What's on it", "",
              f"- {clips.words_for(media)}, " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda t: -t[1])) + skipped_note,
              f"- Taken: {taken[0]} to {taken[-1]}" if len(taken) >= 2 else (f"- Taken: {taken[0]}" if taken else "- Taken: (no dates found yet)")]
    cams = sorted({v["camera"] for v in infos.values() if v.get("camera")})
    if cams:
        lines.append(f"- Camera: {', '.join(cams)}")
    secs = [v["seconds"] for v in infos.values() if v.get("seconds")]
    if secs:
        lines.append(f"- Clips sampled: {', '.join(f'{s:.0f}s' for s in secs)}")
    lines += ["", "## Where", "", f"- Session drive: `{dest}`"]
    if second:
        lines.append(f"- Second copy: `{second}`" + ("" if ok_second == len(files) else f" ({ok_second} of {len(files)} checked)"))
    if a_folder:
        lines += ["", "## The folder you backed up", "", "Nothing in it was changed." + ("" if not problems else " Keep it as it is."),
                  "", f"_{len(files)} files · {human(total_bytes)} · {elapsed:.0f} seconds · the folder you backed up is exactly as it was._"]
    else:
        lines += ["", "## The card", "", "Nothing on it was changed. " + ("It is safe to format when you're ready." if not (problems or unlisted) else "Keep it."),
                  "", f"_{len(files)} files · {human(total_bytes)} · {elapsed:.0f} seconds · your memory card is exactly as it was._"]
    report = "\n".join(lines) + "\n"
    (studio / "morning-report.md").write_text(report, encoding="utf-8")
    # the index (when each photo was taken, which camera) and the same report as a
    # page they can look at; neither may ever break the backup
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        if not problems and not a.dry_run:
            from index import build as build_index
            build_index(dest)
        from report_page import write_page
        page = write_page(dest)
    except Exception as e:  # noqa: BLE001
        page = None
        say(f"(could not write report.html: {e.__class__.__name__}: {e})")
    say("")
    say(report)
    if page:
        say(f"Open it: {page}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
