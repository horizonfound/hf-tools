#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
import this_computer
import pictures
import clips
import record_file
this_computer.utf8_output()

CANT_READ = ("This backup's own records can't be read right now, so I can't find the shoots in it. "
             "Nothing was changed. Tell the Assistant.")


def spread(items, count):
    if len(items) <= count:
        return list(items)
    step = (len(items) - 1) / (count - 1)
    return [items[round(i * step)] for i in range(count)]


def find_groups(photos, gap_minutes, across_midnight=False):
    dated = sorted((p for p in photos if p.get("taken")), key=lambda p: p["taken"])
    groups, cur, prev_t = [], [], None
    for p in dated:
        t = datetime.fromisoformat(p["taken"])
        if cur and ((t.date() != prev_t.date() and not across_midnight) or (t - prev_t).total_seconds() > gap_minutes * 60):
            groups.append(cur)
            cur = []
        cur.append(p)
        prev_t = t
    if cur:
        groups.append(cur)

    out, prev_end = [], None
    for i, g in enumerate(groups, 1):
        start, end = datetime.fromisoformat(g[0]["taken"]), datetime.fromisoformat(g[-1]["taken"])
        gap_before = round((start - prev_end).total_seconds() / 60) if prev_end and (across_midnight or prev_end.date() == start.date()) else None
        cams = Counter(p.get("serial") or p.get("camera") or "?" for p in g)
        out.append({
            "id": f"g{i:02d}",
            "start": g[0]["taken"], "end": g[-1]["taken"],
            "minutes": round((end - start).total_seconds() / 60),
            "count": len(g),
            "photos": sum(1 for p in g if not clips.is_clip(p)),
            "clips": sum(1 for p in g if clips.is_clip(p)),
            "gap_before_min": gap_before,
            "bodies": len(cams),
            "lenses": [l for l, _ in Counter(p.get("lens") for p in g if p.get("lens")).most_common(2)],
            "files": [p["file"] for p in g],
        })
        prev_end = end
    return out, [p["file"] for p in photos if not p.get("taken")]


def make_preview(src, dst, size=700):
    return pictures.make_jpeg(src, dst, size, 80)


def clock(iso):
    return this_computer.strftime(datetime.fromisoformat(iso), "%-I:%M %p").replace("AM", "am").replace("PM", "pm")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--gap", type=float, default=15, help="minutes of quiet that start a new group")
    ap.add_argument("--previews", type=int, default=4, help="previews per group, 0 for none")
    ap.add_argument("--across-midnight", action="store_true",
                    help="a new day alone starts no new group; only the quiet gap does (a backup sorted by time, with nobody looking)")
    a = ap.parse_args()
    session = Path(a.session)
    studio = session / "_studio"
    try:
        index, _ = record_file.read(studio / "index.json", prev=False)
    except record_file.Unreadable:
        index = None
    if index is None or not isinstance(index.get("photos"), list):
        print("STOP: " + CANT_READ, flush=True)
        return 2
    groups, undated = find_groups(index["photos"], a.gap, a.across_midnight)

    if a.previews:
        ok, words = pictures.ready()
        if not ok:
            print(f"STOP: {words} The photos are already backed up and checked. Once it is in, run the backup again "
                  "and it picks up right here.", flush=True)
            return 1
        folder = studio / "groups"
        folder.mkdir(exist_ok=True)
        for g in groups:
            g["previews"] = []
            stills = [f for f in g["files"] if not clips.is_clip(f)]
            for f in spread(stills or g["files"], a.previews):
                dst = folder / f"{g['id']}_{Path(f).stem}.jpg"
                if clips.is_clip(f):
                    if clips.still(session / f, dst):
                        g["previews"].append(dst.name)
                        g.setdefault("clip_previews", []).append(dst.name)
                    continue
                if dst.exists() or make_preview(session / f, dst):
                    g["previews"].append(dst.name)
                else:
                    why = pictures.why_not(session / f)
                    if why:
                        print(f"could not show {Path(f).name}: {why}", flush=True)
            if g.get("clip_previews"):
                clips.borrow_turns(folder, g["clip_previews"])

    record_file.write_whole(studio / "groups.json", {
        "session": index.get("session"), "gap_minutes": a.gap, "across_midnight": bool(a.across_midnight),
        "built": datetime.now().isoformat(timespec="seconds"),
        "groups": groups, "undated": undated})

    day = None
    for g in groups:
        d = g["start"][:10]
        if d != day:
            day = d
            print(f"\n{this_computer.strftime(datetime.fromisoformat(g['start']), '%A, %B %-d, %Y')}")
        gap = f"after a {g['gap_before_min']} min gap" if g["gap_before_min"] is not None else "first of the day"
        bodies = f", {g['bodies']} cameras" if g["bodies"] > 1 else ""
        print(f"  {g['id']}  {clock(g['start'])} to {clock(g['end'])}  {clips.words(g['photos'], g['clips']):>22}  {g['minutes']:>4} min   {gap}{bodies}")
    if undated:
        print(f"\n{len(undated)} files with no date, left out of the groups")
    print(f"\n{len(groups)} groups at a {a.gap:g} minute gap. Written to {studio / 'groups.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
