#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exif_read
import clips
import this_computer
import record_file
this_computer.utf8_output()

CANT_READ = ("This backup's own list of files can't be read right now, so I can't work out when its photos were "
             "taken. Nothing was changed. Tell the Assistant.")

MEDIA = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw", ".jpg", ".jpeg", ".heic", ".heif", ".png",
         ".tif", ".tiff", ".mov", ".mp4", ".m4v"} | set(this_computer.MORE_RAW)


BY_FILE_TIME = {".heic", ".heif"} | set(this_computer.MORE_RAW)


def facts_of(path):
    if path.suffix.lower() not in this_computer.MORE_RAW:
        return exif_read.read(path)
    try:
        return exif_read.read(path)
    except Exception:
        return {}


def hash_finder(files):
    on_list = clips.spelled_on_list(files)

    def find(rel):
        name = on_list(rel)
        return files[name].get("sha256") if name is not None else None
    return find


def file_time(path):
    try:
        t = datetime.fromtimestamp(Path(path).stat().st_mtime)
        return t.isoformat(timespec="seconds") if t.year >= 1990 else None
    except (OSError, OverflowError, ValueError):
        return None


def build(session_dir):
    session_dir = Path(session_dir)
    studio = session_dir / "_studio"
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
            rec["clip"] = True
            if not rec.get("taken"):
                when, how = clips.recorded(p)
                if when:
                    rec["taken"], rec["taken_from"] = when, how
        elif p.suffix.lower() in BY_FILE_TIME and not rec.get("taken"):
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
    record_file.write_whole(studio / "index.json", index)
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
