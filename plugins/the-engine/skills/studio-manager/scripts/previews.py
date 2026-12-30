#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import sys
from pathlib import Path
import this_computer
import pictures
this_computer.utf8_output()

RAW = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".jpg", ".jpeg", ".heic", ".tif", ".tiff"}
RAW |= set(this_computer.MORE_RAW)


def media_files(session_dir):
    files = [p for p in Path(session_dir).rglob("*")
             if p.is_file() and p.suffix.lower() in RAW and "_studio" not in p.parts and not p.name.startswith(".")]
    return sorted(files, key=lambda p: (p.parent.as_posix().lower(), p.name.lower()))


def spread(items, count):
    if len(items) <= count:
        return list(items)
    step = (len(items) - 1) / (count - 1)
    return [items[round(i * step)] for i in range(count)]


def make_preview(src, dst, size):
    return pictures.make_jpeg(src, dst, size, 82)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--count", type=int, default=12)
    ap.add_argument("--size", type=int, default=1000, help="longest edge in pixels")
    a = ap.parse_args()

    ok, words = pictures.ready()
    if not ok:
        print(f"STOP: {words}", flush=True)
        return 1
    out = Path(a.session) / "_studio" / "previews"
    out.mkdir(parents=True, exist_ok=True)
    picks = spread(media_files(a.session), a.count)
    made = []
    for p in picks:
        dst = out / (p.stem + ".jpg")
        if dst.exists() or make_preview(p, dst, a.size):
            made.append(dst)
        else:
            why = pictures.why_not(p)
            print(f"could not read {p.name}" + (f": {why}" if why else ""), file=sys.stderr)
    print(f"{len(made)} previews in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
