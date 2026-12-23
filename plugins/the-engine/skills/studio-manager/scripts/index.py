#!/usr/bin/env python3
"""Build _studio/index.json for a session: one record per photo or clip, with
when it was taken, which camera and lens, its size, and the hash backup.py
already verified. Everything after the backup reads from this file, so no
later step has to open a RAW to learn when it was taken.

Reads the verified copy on their drive, never the card. Metadata only: a few MB
from the front of each file, so a 4,000-photo session takes about a minute.

    python3 index.py "<session folder>"
"""
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exif_read  # noqa: E402
import clips  # noqa: E402  (which files are video, and how to say a count)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import record_file  # noqa: E402  (a record is saved whole or not at all, and "can't read it" is never "nothing there")
this_computer.utf8_output()

# ours, a draft (v26 drive safety, T19): said in place of a Python error when the backup's list of files is there
# and can't be read, with no version before to use instead
CANT_READ = ("This backup's own list of files can't be read right now, so I can't work out when its photos were "
             "taken. Nothing was changed. Tell the Assistant.")

MEDIA = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw", ".jpg", ".jpeg", ".heic", ".heif", ".png",
         ".tif", ".tiff", ".mov", ".mp4", ".m4v"} | set(this_computer.MORE_RAW)   # T3: the raw kinds that were missing


# photos dated by the file's own time when no date can be read inside them
BY_FILE_TIME = {".heic", ".heif"} | set(this_computer.MORE_RAW)


def facts_of(path):
    """What the reader finds in one file. A raw kind it was never taught (T3) is only ever a file without facts,
    never an error that stops the whole index."""
    if path.suffix.lower() not in this_computer.MORE_RAW:
        return exif_read.read(path)
    try:
        return exif_read.read(path)
    except Exception:  # noqa: BLE001
        return {}


def hash_finder(files):
    """rel -> the fingerprint on record for that file, or None. Exactly the name on record first; failing that, the
    one name on record that is the same name spelled another way (T15): a Mac OS Extended or exFAT drive lists
    "Zoë" with its accent as a letter of its own, whatever way the backup wrote it. Two records that would answer
    to one spelling answer nothing."""
    exact = {k: v.get("sha256") for k, v in files.items()}
    alike = {}
    for k in exact:
        alike.setdefault(this_computer.name_key(k), []).append(k)

    def find(rel):
        if rel in exact:
            return exact[rel]
        same = alike.get(this_computer.name_key(rel)) or []
        return exact[same[0]] if len(same) == 1 else None
    return find


def file_time(path):
    """The file's own time as local time ("2026-11-07T07:01:11"), or None for a time that cannot be right."""
    try:
        t = datetime.fromtimestamp(Path(path).stat().st_mtime)
        return t.isoformat(timespec="seconds") if t.year >= 1990 else None
    except (OSError, OverflowError, ValueError):
        return None


def build(session_dir):
    session_dir = Path(session_dir)
    studio = session_dir / "_studio"
    # T19: read whole or not at all. No list yet: an empty one, as before. Damaged: the version saved just before
    # it. There and unreadable with nothing to fall back on: record_file.Unreadable (an OSError) is passed on, and
    # the command below says CANT_READ and exits 2; nothing is written over a list nobody could read.
    manifest, _ = record_file.read(studio / "manifest.json", missing={"files": {}})
    hash_of = hash_finder(manifest.get("files", {}))
    t0 = time.time()
    records, unreadable = [], []
    for p in sorted(session_dir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in MEDIA or "_studio" in p.parts or p.name.startswith("."):
            continue
        rel = p.relative_to(session_dir).as_posix()
        rec = {"file": rel, "size": p.stat().st_size, "sha256": hash_of(rel)}
        facts = facts_of(p)
        rec.update(facts)
        if clips.is_clip(p):
            rec["clip"] = True   # by the file's ending, whether or not its date could be read
            if not rec.get("taken"):
                # A clip with no date would be set aside with the leftovers, out of sight (Nov 11). Phones and some
                # cameras write a clip's header at the END of the file, where the quick reader does not look, and
                # some write no date in it at all. So: the video reader finds the header wherever it is; failing
                # that, the file's own time, which the camera set when it wrote the clip and the backup kept.
                when, how = clips.recorded(p)
                if when:
                    rec["taken"], rec["taken_from"] = when, how
        elif p.suffix.lower() in BY_FILE_TIME and not rec.get("taken"):
            # A phone's HEIC whose date the reader cannot find (it reads no HEIC yet) would be left out of every
            # shoot and set aside out of sight (found Nov 22, for Back up a folder). As for a clip: the file's own
            # time, which the phone set when it wrote the photo and the backup kept, and the record says so. The
            # same for a raw kind the reader does not know (T3).
            when = file_time(p)
            if when:
                rec["taken"], rec["taken_from"] = when, "the file's own time"
        records.append(rec)
    unreadable = [r["file"] for r in records if not r.get("taken")]
    records.sort(key=lambda r: (r.get("taken") or "9999", r["file"]))

    taken = [r["taken"] for r in records if r.get("taken")]
    days = Counter(t[:10] for t in taken)
    cameras = Counter(r.get("camera", "unknown") for r in records)
    serials = Counter(r.get("serial") for r in records if r.get("serial"))
    index = {
        "session": manifest.get("session") or session_dir.name,
        "built": datetime.now().isoformat(timespec="seconds"),
        "seconds": round(time.time() - t0, 1),
        "count": len(records),
        "clips": sum(1 for r in records if r.get("clip")),
        "first": taken[0] if taken else None,
        "last": taken[-1] if taken else None,
        "days": dict(sorted(days.items())),
        "cameras": dict(cameras.most_common()),
        "bodies": len(serials),
        "no_date": unreadable,
        "photos": records,
    }
    record_file.write_whole(studio / "index.json", index)    # T19: whole or not at all; the same bytes as before
    return index


def nice(iso):
    try:
        return this_computer.strftime(datetime.fromisoformat(iso), "%a %b %-d, %Y %-I:%M %p").replace("AM", "am").replace("PM", "pm")
    except (TypeError, ValueError):
        return "?"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: index.py <session folder>")
    try:
        ix = build(sys.argv[1])
    except record_file.Unreadable:
        print("STOP: " + CANT_READ, flush=True)
        sys.exit(2)
    print(f"{clips.words(ix['count'] - ix['clips'], ix['clips'])} indexed in {ix['seconds']} s")
    print(f"Taken: {nice(ix['first'])} to {nice(ix['last'])}")
    for day, n in ix["days"].items():
        print(f"  {day}: {n}")
    print("Cameras: " + ", ".join(f"{c} ({n})" for c, n in ix["cameras"].items()) + f"; {ix['bodies']} camera bod{'y' if ix['bodies'] == 1 else 'ies'} by serial")
    if ix["no_date"]:
        print(f"No date found for {len(ix['no_date'])}: " + ", ".join(ix["no_date"][:5]) + (" ..." if len(ix["no_date"]) > 5 else ""))
