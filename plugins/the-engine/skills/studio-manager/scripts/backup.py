#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse, errno, hashlib, json, os, shutil, subprocess, sys, time
from datetime import datetime
from pathlib import Path
import this_computer
import record_file
import clips
this_computer.utf8_output()

CHUNK = 8 * 1024 * 1024
MEDIA = {".jpg", ".jpeg", ".heic", ".heif", ".png", ".tif", ".tiff", ".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf",
         ".rw2", ".mov", ".mp4", ".m4v", ".mxf", ".wav"} | set(this_computer.MORE_RAW)
SKIP_DIRS = {".fseventsd", ".Spotlight-V100", ".Trashes", ".TemporaryItems", "System Volume Information", "$RECYCLE.BIN", "_studio"}

READ_BACK_FROM_DRIVE = False
OWN_DOT_DIRS = {".DocumentRevisions-V100", ".PKInstallSandboxManager", ".PKInstallSandboxManager-SystemSoftware",
                ".MobileBackups", ".vol", ".AppleDouble", ".AppleDB", ".AppleDesktop", ".dropbox.cache",
                ".bzvol", ".dropbox", ".tmp.driveupload", ".tmp.drivedownload", ".stfolder", ".SynologyWorkingDirectory",
                ".studio", ".kit"}
OWN_FILES = {".DS_Store", ".localized", "Thumbs.db", "desktop.ini"}
REREAD_SAVE = 5.0
KEEP_EVERY = 60.0
SAME_TIME = 2.0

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
    this_computer.hide(folder)


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def sha256_of(path, past_memory=False, beat=None):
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
    return len(str(name).encode("utf-16-le", "surrogatepass")) // 2


def short_scratch(dst):
    dst = Path(dst)
    mark = hashlib.sha256(dst.name.encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return dst.with_name(f"copying-{mark}.studio-partial")


def open_scratch(dst):
    tmp = dst.with_name(dst.name + ".studio-partial")
    if _units(tmp.name) > 255 or (this_computer.path_too_long(tmp) and not this_computer.path_too_long(dst)):
        tmp = short_scratch(dst)
        return tmp, open(tmp, "wb")
    try:
        return tmp, open(tmp, "wb")
    except OSError as e:
        if e.errno != errno.ENAMETOOLONG:
            raise
    tmp = short_scratch(dst)
    return tmp, open(tmp, "wb")


def aside_name(name, ending=""):
    while _units(name + ending) > 255:
        stem, dot, ext = name.rpartition(".")
        if not dot or not stem or len(ext) > 20:
            name = name[:-1]
        else:
            name = stem[:-1] + dot + ext
    return name + ending


def copy_with_hash(src, dst, beat=None):
    dst.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    with open(src, "rb") as fi:
        tmp, scratch = open_scratch(dst)
        with scratch as fo:
            if READ_BACK_FROM_DRIVE:
                this_computer.read_past_memory(fo)
            for block in iter(lambda: fi.read(CHUNK), b""):
                h.update(block)
                fo.write(block)
            fo.flush()
            os.fsync(fo.fileno())
    this_computer.replace(tmp, dst)
    this_computer.copy_times(src, dst)
    if READ_BACK_FROM_DRIVE:
        this_computer.flush_drive(dst)
        return h.hexdigest(), sha256_of(dst, past_memory=True, beat=beat)
    return h.hexdigest(), sha256_of(dst, beat=beat)


def cloud_stub_name(fn):
    if fn.startswith(".") and fn.endswith(".icloud") and len(fn) > len("..icloud"):
        return fn[1:-len(".icloud")]
    return None


def could_be_theirs(parent, name):
    if name in SKIP_DIRS or name in OWN_DOT_DIRS or name.startswith(".Trash"):
        return False
    path = os.path.join(parent, name)
    if not (name.startswith(".") or os.path.islink(path)):
        return False
    try:
        with os.scandir(path) as inside:
            return any(x.name not in OWN_FILES and not x.name.startswith("._") for x in inside)
    except OSError:
        return True


def points_nowhere(path):
    try:
        if not os.path.islink(path):
            return False
        os.stat(path)
        return False
    except FileNotFoundError:
        return True
    except OSError as e:
        return e.errno == errno.ELOOP


def old_junction(path):
    if not this_computer.WINDOWS:
        return False
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) == 0xA0000003
    except OSError:
        return False


def inventory_full(root, cloud=False):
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


DIFFERS = "exists and differs"


def identity(path):
    try:
        st = os.stat(path)
        return [st.st_size, st.st_mtime_ns, st.st_ino]
    except OSError:
        return None


def ours_to_redo(rec, dst):
    if not rec or rec.get("ok") or rec.get("note") == DIFFERS:
        return False
    if "left" in rec:
        return rec["left"] is not None and rec["left"] == identity(dst)
    return True


def can_read(path):
    try:
        with open(path, "rb") as f:
            f.read(1)
        return True
    except OSError:
        return False


def same_time(a, b):
    try:
        return abs(os.stat(a).st_mtime - os.stat(b).st_mtime) <= SAME_TIME
    except OSError:
        return False


def set_aside_mismatch(dst, dest_root, rel):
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
            this_computer.rename_new(str(there), str(dst))
            return False
    except OSError:
        return there is not None and os.path.lexists(there) and not os.path.lexists(dst)
    return False


def reads_the_same(dst, fingerprint, beat=None):
    for last in (False, True):
        try:
            return sha256_of(dst, beat=beat) == fingerprint
        except OSError:
            if last:
                return None
            time.sleep(0.2)


def original_whole(src, entry, beat=None):
    try:
        return sha256_of(src, beat=beat) == (entry.get("card_sha256") or entry.get("sha256"))
    except OSError:
        return False


def another_files_copy(manifest, key, label, dst, dest_root):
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
    if this_computer.locked_mark(src):
        entry["locked"] = True


def let_go_of_gone(manifest, src, dest, files, complete):
    src, dest = Path(src), Path(dest)
    try:
        if not complete or not src.is_dir():
            return
    except OSError:
        return
    on_card = {p.relative_to(src).as_posix() for p, _ in files}
    gone = {k: e for k, e in (manifest.get("no_longer_on_card") or {}).items() if k not in on_card}
    for key, entry in list(manifest["files"].items()):
        rec = entry.get("dest") or {}
        if key in on_card or rec.get("ok") or (entry.get("second") or {}).get("ok") or os.path.lexists(src / key):
            continue
        dst = dest / key
        if rec.get("set_aside"):
            entry["set_aside"] = rec["set_aside"]
        if rec.get("doubt") and entry.get("sha256") and reads_the_same(dst, entry["sha256"]):
            rec.clear()
            rec.update({"ok": True, "reread": datetime.now().isoformat(timespec="seconds")})
            continue
        if os.path.lexists(dst):
            aside = set_aside_mismatch(dst, dest, key) if ours_to_redo(rec, dst) else None
            if aside is None:
                continue
            entry.setdefault("set_aside", aside)
        scratch = dst.with_name(dst.name + ".studio-partial")
        try:
            if not scratch.is_file():
                scratch = short_scratch(dst)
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
    rows = [r for r in manifest.get("moved_aside") or []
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
    problems = []
    t_start = time.time()
    saved_at = time.monotonic()
    done = 0
    total = len(files)
    t0 = time.time()
    pause = 0.0
    try:
        pause = float(os.environ.get("STUDIO_BACKUP_PAUSE_FOR_TESTS") or 0)
    except ValueError:
        pass
    progress = Progress(os.environ.get("STUDIO_BACKUP_PROGRESS") if label == "dest" else None, total)
    beat = progress.beat if progress.path is not None else None
    for p, size in files:
        progress.tell(done)
        rel = p.relative_to(src_root)
        key = rel.as_posix()
        entry = manifest["files"].setdefault(key, {"size": size})
        dst = dest_root / rel
        if size < 0:
            problems.append(f"Could not read {rel} on the source. Left alone.")
            continue
        if dry:
            done += 1
            continue
        rec = entry.get(label)
        whole = bool(rec and rec.get("ok") and dst.exists() and dst.stat().st_size == size)
        if whole and not (carrying_on and not rec.get("reread") and entry.get("sha256")):
            done += 1
            continue
        if carrying_on and rec and (rec.get("ok") or rec.get("doubt")) and dst.exists() and entry.get("sha256"):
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
                problems.append(OUR_WORDS["differs"].format(rel=rel))
                entry[label] = {"ok": False, "note": DIFFERS}
                continue
            entry[label] = rec = {"ok": False, "note": "set aside: it no longer read as its record", "left": None, "set_aside": aside}
            if save:
                save()
            say(f"  {rel}: the copy from the earlier run no longer matched; set aside, copying the card's file again")
        kept = {"set_aside": rec["set_aside"]} if rec and rec.get("set_aside") else {}
        if dst.exists() and not ours_to_redo(rec, dst):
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
        this_computer.clear_lock_mark(dst)
        try:
            src_hash, dst_hash = copy_with_hash(p, dst, beat=beat)
        except OSError as e:
            if cloud and not dst.exists() and this_computer.cloud_only(p) and not can_read(p):
                manifest["files"].pop(key, None)
                if key not in manifest.setdefault("not_here", []):
                    manifest["not_here"].append(key)
                continue
            problems.append(f"{rel} would not copy ({e.__class__.__name__}: {e}). Stopped this copy.")
            entry[label] = {"ok": False, "note": str(e), "left": identity(dst), **kept}
            break
        if label == "dest" and "turned" in entry:
            entry.pop("turned", None)
            entry.pop("card_sha256", None)
        if entry.get("card_sha256") != src_hash:
            entry["sha256"] = src_hash
        if src_hash != dst_hash:
            problems.append(f"{rel} copied but the check failed (the copy does not match the original). Stopped.")
            entry[label] = {"ok": False, "note": "hash mismatch", "left": identity(dst), **kept}
            break
        entry[label] = {"ok": True}
        if kept:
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

    BEAT_EVERY = 3.0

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
            this_computer.replace(tmp, self.path, tries=1)
        except Exception:
            pass


def not_this_card(manifest, src, files, name):
    if manifest.get("sample"):
        files = list(files)[:manifest["sample"].get("kept", 0)]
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
                if sha256_of(on_card[k][0]) != (copied[k].get("card_sha256") or copied[k]["sha256"]):
                    off.append(k)
            except OSError:
                off.append(k)
    folder = manifest.get("session") or "that folder"
    if manifest.get("source_kind") == "folder":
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
    if manifest.get("finished") and not manifest.get("problems") and any(k not in manifest["files"] for k in on_card):
        when = ("made when not everything on it could be read" if manifest.get("unlisted")
                else "from before its newest photos were taken")
        return (f"The folder \"{folder}\" on the drive already holds a finished backup of this card, {when}"
                f". So nothing gets mixed up, I won't add to it. {again} Everything on the card is copied there.")
    return None


def source_kind(src):
    try:
        import studio_file
        return "card" if studio_file.looks_like_card(src) else "folder"
    except ImportError:
        try:
            return "card" if (Path(src) / "DCIM").is_dir() else "folder"
        except OSError:
            return "card"


def whole_records(records):
    mp = Path(records) / "manifest.json"
    state, manifest = record_file.look(mp)
    if state != "ok":
        return False
    files = manifest.get("files") or {}
    ok = bool(files) and not manifest.get("problems") and all((v.get("dest") or {}).get("ok") for v in files.values())
    if not ok:
        return False
    if manifest.get("unlisted") or manifest.get("not_here"):
        return False
    smp = manifest.get("sample")
    if smp:
        if smp.get("kept", 0) < smp.get("of", 0):
            return False
        manifest.pop("sample")
        record_file.write_whole(mp, manifest, prev=True)
    return True


def not_copied(manifest, src, files, sampling=True):
    have = manifest.get("files") or {}
    if sampling and manifest.get("sample"):
        files = list(files)[:manifest["sample"].get("kept", 0)]
    labels = ("dest", "second") if manifest.get("second") else ("dest",)
    return [k for k in (p.relative_to(src).as_posix() for p, _ in files)
            if not all(((have.get(k) or {}).get(label) or {}).get("ok") for label in labels)]


def _nearest(path):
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
    if this_computer.WINDOWS:
        return os.path.splitdrive(str(path))[0].upper() == (os.environ.get("SystemDrive") or "C:").upper()
    return this_computer.drive_words(path) is None


def _drive_label(path):
    if this_computer.WINDOWS:
        letter = os.path.splitdrive(str(path))[0]
        if letter:
            return letter.upper()
    return this_computer.drive_words(path) or _top_of_drive(path).name or str(_top_of_drive(path))


def onto_itself(src, target, what):
    try:
        s = Path(src).expanduser().resolve()
        t = _nearest(Path(target).expanduser())
        if t is None:
            return None
        t = t.resolve()
        key = lambda p: os.path.normcase(str(p))
        if any(key(q) == key(s) for q in (t, *t.parents)):
            return f"{what.capitalize()} would go inside the very folder being backed up. Pick a folder outside it."
        if os.stat(s).st_dev != os.stat(t).st_dev:
            return None
        card = (_top_of_drive(s) / "DCIM").is_dir()
        if not card and _own_disk(s):
            return None
        label = _drive_label(s)
    except (OSError, ValueError, RuntimeError):
        return None
    hint = (" Is your photo drive plugged in? On a PC a drive can get a different letter from one day to the next."
            if this_computer.WINDOWS else " Pick the drive the photos should go to.")
    if card:
        return (f"{what.capitalize()} would go onto the memory card itself ({label}). I won't copy a card onto itself: "
                f"once the card is formatted, both copies would be gone.{hint}")
    return (f"{what.capitalize()} would go onto the same drive the photos are coming from ({label}). A copy there is not "
            f"a second place: if that drive fails, both are gone.{hint}")


def on_a_card(place):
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

    src = this_computer.drive_root(a.source).expanduser()
    if not src.is_dir():
        say(f"STOP: I can't find the source at {src}. Is the card in?")
        sys.exit(2)
    date = a.date or datetime.now().strftime("%Y-%m-%d")
    folder = this_computer.safe_name(f"{date} {a.name.strip()}", limit=120)
    dest = this_computer.drive_root(a.dest).expanduser() / folder
    second = this_computer.drive_root(a.second).expanduser() / folder if a.second else None

    mpath = dest / "_studio" / "manifest.json"
    try:
        held, held_how = record_file.read(mpath)
    except record_file.Unreadable:
        say("STOP: " + OUR_WORDS["cant_read"])
        sys.exit(2)
    a_folder_asked = a.as_folder or (held or {}).get("source_kind_asked") == "folder"
    inv = inventory_full(src, cloud=a_folder_asked or source_kind(src) != "card")
    files, skipped = inv["files"], inv["skipped"]
    if not files and inv["unlisted"]:
        say("STOP: " + OUR_WORDS["unlisted_top"].format(what="that folder" if a_folder_asked else "the card"))
        sys.exit(2)
    all_files = files
    sample = None
    if a.sample and a.sample < len(files):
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
    for what, place in (("the backup", dest), ("the second copy", second)):
        why = (onto_itself(src, place, what) or on_a_card(place)) if place is not None else None
        if why and why not in problems:
            problems.append(why)
    if held is not None:
        why = not_this_card(held, src, files, a.name)
        if why:
            problems.append(why)
    roots = [("dest", dest.parent)] + ([("second", second.parent)] if second else [])
    need_by_device = {}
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
    for label, root in roots:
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
    hide(studio)
    mpath = studio / "manifest.json"
    manifest = held if held is not None else {"session": folder, "source": str(src), "files": {}}
    if held is not None and held_how == "prev":
        say(OUR_WORDS["from_prev"])
    carrying_on = bool(manifest.get("files")) and (not manifest.get("finished") or bool(manifest.get("problems")))
    manifest["source"] = str(src)
    manifest["source_kind"] = "folder" if (a.as_folder or manifest.get("source_kind_asked") == "folder") else source_kind(src)
    if a.as_folder:
        manifest["source_kind_asked"] = "folder"
    manifest["dest"] = str(dest)
    manifest["second"] = str(second) if second else None
    manifest["skipped_system_files"] = skipped
    for key in ("unlisted", "not_here"):
        if inv[key]:
            manifest[key] = list(inv[key])
        else:
            manifest.pop(key, None)
    for key in ("left_out", "dead_links"):
        if inv[key]:
            manifest[key] = list(inv[key])
        else:
            manifest.pop(key, None)
    for key in inv["dead_links"]:
        e = manifest["files"].get(key)
        if e is not None and not (e.get("dest") or {}).get("ok") and not (e.get("second") or {}).get("ok"):
            manifest["files"].pop(key)
    if sample:
        manifest["sample"] = sample
    elif a.sample:
        manifest.pop("sample", None)
    manifest["started"] = manifest.get("started") or datetime.now().isoformat(timespec="seconds")

    t0 = time.time()
    kept = {"at": time.monotonic()}

    def save(final=False):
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

    save_or_stop()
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
    let_go_of_gone(manifest, src, dest, all_files, inv["complete"])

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
        say(OUR_WORDS["flushing"].format(drive=this_computer.drive_called(dest) or f"this {this_computer.COMPUTER}"))
        this_computer.flush_drive(mpath)
        if second:
            this_computer.flush_drive(second / "_studio" / "manifest.json")
    elapsed = time.time() - t0
    manifest["finished"] = datetime.now().isoformat(timespec="seconds")
    manifest["problems"] = problems
    if manifest.get("sample") and not a.sample and not not_copied(manifest, src, all_files, sampling=False):
        manifest.pop("sample")
    manifest["taken"] = (f"{taken[0]} to {taken[-1]}" if len(taken) >= 2 else taken[0]) if taken else None
    manifest["work_seconds"] = manifest.get("work_seconds", 0) + elapsed
    save_or_stop()
    try:
        record_file.write_whole(mpath, manifest, prev=True)
    except OSError:
        pass

    a_folder = manifest.get("source_kind") == "folder"
    unlisted, not_here = manifest.get("unlisted") or [], manifest.get("not_here") or []
    recopied = (manifest.get("recopied") or [])[recopied_before:]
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
    if waiting:
        n = len(waiting)
        notes.append(OUR_WORDS["kept_aside"].format(n=n, s="" if n == 1 else "s", has="has" if n == 1 else "have",
                                                    its="its" if n == 1 else "their",
                                                    names=", ".join(waiting[:5]) + (" ..." if n > 5 else "")))
    moved = list(dict.fromkeys(r["file"] for r in manifest.get("moved_aside") or []))
    if moved:
        n = len(moved)
        one = n == 1
        notes.append(OUR_WORDS["moved_aside"].format(n=n, s="" if one else "s", was="was" if one else "were",
                                                     them="it" if one else "them",
                                                     names=", ".join(moved[:5]) + (" ..." if n > 5 else "")))
    left_out = manifest.get("left_out") or []
    if left_out:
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
        head = (OUR_WORDS["unlisted_head_folder" if a_folder else "unlisted_head_card"] if unlisted
                else OUR_WORDS["not_here_head"])
        lines += ["## Needs you first", ""] + [f"- {x}" for x in notes] + [""]
        read_bytes = sum(e.get("size") or 0 for e in manifest["files"].values())
        lines += [f"**{head}.** The {ok_dest} file{'' if ok_dest == 1 else 's'} that could be read ({human(read_bytes)}) "
                  f"{'is' if ok_dest == 1 else 'are'} copied, and every one was "
                  f"checked against {'the original' if a_folder else 'the card'}, byte for byte."
                  + (" They are on your drive and in your second copy." if second else ""), ""]
    else:
        if notes:
            lines += [f"- {x}" for x in notes] + [""]
        verdict = f"**All {len(files)} files ({human(total_bytes)}) have been safely backed up and verified.**"
        if left_out:
            verdict = OUR_WORDS["left_out_all"].format(files=f"{len(files)} file{'' if len(files) == 1 else 's'}", size=human(total_bytes))
        lines += [f"{verdict} Every one was checked against {'the original' if a_folder else 'the card'}, byte for byte."
                  + (" They are on your drive and in your second copy." if second else ""), ""]
    mac = "Mac " if this_computer.MAC else ""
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
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        if not problems and not a.dry_run:
            from index import build as build_index
            build_index(dest)
        from report_page import write_page
        page = write_page(dest)
    except Exception as e:
        page = None
        say(f"(could not write report.html: {e.__class__.__name__}: {e})")
    say("")
    say(report)
    if page:
        say(f"Open it: {page}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
