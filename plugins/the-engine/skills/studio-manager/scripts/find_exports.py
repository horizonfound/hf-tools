#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import errno
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import exif_read
import studio_file
from where import locate, place_key
import this_computer
this_computer.utf8_output()

EDITED = {".jpg", ".jpeg", ".heic", ".png", ".tif", ".tiff"}
SKIP = {".photoslibrary", ".lrdata", ".lrcat-data", ".app", ".Trash", "Library", "node_modules", "_studio", ".studio"}
NUM = re.compile(r"^(?P<prefix>.+?)_(?P<n>\d{4})_(?P<orig>.+)$")


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def shoot_photos(root, studio, shoot_id):
    shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    s = next((x for x in shoots if x["id"] == shoot_id), None)
    if not s:
        sys.exit(f"STOP: no shoot {shoot_id} in that backup.")
    folder = s.get("folder")
    index = json.loads((studio / "index.json").read_text(encoding="utf-8"))["photos"]
    mine = [p for p in index if folder and Path(p["file"]).parent.as_posix() == folder]
    if not mine:
        groups = {g["id"]: g for g in json.loads((studio / "groups.json").read_text(encoding="utf-8"))["groups"]}
        files = {f for g in s.get("groups", []) for f in groups.get(g, {}).get("files", [])}
        mine = [p for p in index if p["file"] in files]
    return s, folder, mine


def name_keys(photos):
    keys = {}
    for p in photos:
        stem = Path(p["file"]).stem.lower()
        keys[stem] = p
        m = NUM.match(Path(p["file"]).stem)
        orig = Path(p.get("original") or p["file"]).stem.lower()
        keys.setdefault(orig, p)
        if m:
            keys.setdefault(Path(m["orig"]).stem.lower(), p)
    return keys


def candidate_folders(root, folder, remembered):
    home = Path.home()
    out = [(Path(r), 3) for r in remembered]
    if folder:
        out.append((root / folder, 3))
    out.append((root, 2))
    kf = this_computer.known_folder
    out += [(kf("Pictures"), 3), (kf("Desktop"), 3), (kf("Downloads"), 2)]
    seen, ordered = set(), []
    for p, d in out:
        if p.is_dir() and place_key(p) not in seen:
            seen.add(place_key(p))
            ordered.append((p, d))
    return ordered


def edited_files(top, depth, newer_than):
    top_parts = len(top.parts)
    for dirpath, dirnames, filenames in os.walk(top):
        d = Path(dirpath)
        dirnames[:] = [x for x in dirnames if not x.startswith(".") and not any(x.endswith(s) or x == s for s in SKIP)]
        if len(d.parts) - top_parts >= depth:
            dirnames[:] = []
        for fn in filenames:
            if fn.startswith(".") or Path(fn).suffix.lower() not in EDITED:
                continue
            p = d / fn
            try:
                if p.stat().st_mtime >= newer_than:
                    yield p
            except OSError:
                pass


_IN_THE_CLOUD = 0x00001000 | 0x00040000 | 0x00400000


def online_only(f):
    if not this_computer.WINDOWS:
        return False
    try:
        return bool(getattr(os.stat(f), "st_file_attributes", 0) & _IN_THE_CLOUD)
    except OSError:
        return True


VERIFY_MOST = 40


def _inside(folder, top):
    try:
        Path(folder).resolve().relative_to(Path(top).resolve())
        return True
    except (ValueError, OSError):
        return False


def same_moments(rec, own, fol):
    named = rec.get("named") or []
    step = max(1, -(-len(named) // VERIFY_MOST))
    same, other, opened = set(), 0, 0
    for f, p in named[::step][:VERIFY_MOST]:
        if online_only(f):
            continue
        opened += 1
        try:
            facts = exif_read.read(f)
        except Exception:
            facts = {}
        t = (facts.get("taken") or "")[:19]
        if not t:
            continue
        mine = (p.get("taken") or "")[:19] == t and (not p.get("serial") or not facts.get("serial") or p["serial"] == facts.get("serial"))
        if mine:
            same.add(p["file"])
        else:
            other += 1
    if other:
        rec["by_name"] = same
    elif not same and not (own is not None and _inside(fol, own)):
        rec["by_name"] = set()
    rec["proved"] = len(same)
    return opened


def find(root, studio, shoot_id, remembered, max_reads=400):
    s, folder, photos = shoot_photos(root, studio, shoot_id)
    if not photos:
        sys.exit("STOP: no photos recorded for that shoot.")
    keys = name_keys(photos)
    shot_day = min(p["taken"][:10] for p in photos if p.get("taken"))
    newer = datetime.fromisoformat(shot_day).timestamp()
    by_time = defaultdict(list)
    for p in photos:
        if p.get("taken"):
            by_time[p["taken"][:19]].append(p)
    per_folder = defaultdict(lambda: {"files": [], "by_name": set(), "by_time": set()})
    looked = set()
    for top, depth in candidate_folders(root, folder, remembered):
        for f in edited_files(top, depth, newer):
            if place_key(f) in looked:
                continue
            looked.add(place_key(f))
            per_folder[str(f.parent)]["files"].append(f)
    for fol, rec in per_folder.items():
        for f in rec["files"]:
            stem = f.stem.lower()
            if this_computer.WINDOWS:
                stem = re.sub(r" - copy( \(\d+\))?$", "", stem)
            stem = re.sub(r"(-edit|-\d+| copy)$", "", stem)
            if stem in keys:
                rec["by_name"].add(keys[stem]["file"])
                rec.setdefault("named", []).append((f, keys[stem]))
    own = (root / folder) if folder else None
    for fol, rec in per_folder.items():
        if rec["by_name"]:
            same_moments(rec, own, fol)
    reads = 0
    for fol, rec in sorted(per_folder.items(), key=lambda kv: -len(kv[1]["files"])):
        if rec["by_name"] or reads >= max_reads:
            continue
        sample = [f for f in rec["files"] if not online_only(f)][:60]
        for f in sample:
            if reads >= max_reads:
                break
            reads += 1
            facts = exif_read.read(f)
            t = (facts.get("taken") or "")[:19]
            for p in by_time.get(t, []):
                if not p.get("serial") or not facts.get("serial") or p["serial"] == facts.get("serial"):
                    rec["by_time"].add(p["file"])
                    break
        if rec["by_time"] and len(rec["by_time"]) * 3 >= len(sample):
            rec["by_time_all"] = True
    results = []
    for fol, rec in per_folder.items():
        hits = len(rec["by_name"]) or len(rec["by_time"])
        if not hits:
            continue
        results.append({"folder": fol, "how": "name" if rec["by_name"] else "capture time",
                        "matched": hits, "files_in_folder": len(rec["files"]),
                        "count": len(rec["files"]) if rec.get("by_time_all") else hits})
    results.sort(key=lambda r: (-r["matched"], r["folder"]))
    return s, photos, results


def check(folder):
    files = [p for p in Path(folder).iterdir() if p.suffix.lower() in EDITED and not p.name.startswith(".")]
    sizes = [p.stat().st_size for p in files]
    stems = [p.stem.lower() for p in files]
    twice = sorted({s for s in stems if stems.count(s) > 1})
    tiny = [p.name for p in files if p.stat().st_size < 150 * 1024]
    return {"count": len(files), "twice": twice[:10], "tiny": tiny[:10],
            "smallest_kb": round(min(sizes) / 1024) if sizes else 0, "largest_kb": round(max(sizes) / 1024) if sizes else 0}


def remember(folder):
    sf = studio_file.load()
    spots = [s for s in sf.get("exports", []) if place_key(s) != place_key(Path(folder).parent)]
    sf["exports"] = [str(Path(folder).parent)] + spots[:4]
    studio_file.save(sf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--night", required=True)
    ap.add_argument("--shoot", required=True)
    ap.add_argument("--remember", help="the folder they confirmed")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root, studio = locate(a.night)
    studio_file.load()
    if studio_file.cant_read():
        sys.exit("STOP: " + studio_file.CANT_READ)
    if a.remember:
        try:
            remember(a.remember)
        except OSError as e:
            sys.exit("STOP: " + (getattr(e, "words", None) or studio_file.OUR_WORDS["not_saved"]))
        say(f"Remembered: exports go near {Path(a.remember).parent}.")
        return
    remembered = studio_file.load().get("exports", [])
    s, photos, results = find(root, studio, a.shoot, remembered)
    name = s.get("name") or s.get("suggested") or a.shoot
    if not results:
        if a.json:
            print(json.dumps({"shoot": name, "found": None}))
        else:
            say(f"No edited photos from {name} found yet. Ask where they exported them.")
        sys.exit(7)
    best = results[0]
    best["check"] = check(best["folder"])
    if a.json:
        print(json.dumps({"shoot": name, "found": best, "others": results[1:4]}, indent=1))
        return
    say(f"Found {best['count']} edited photos from {name} in {best['folder']} (matched by {best['how']}).")
    c = best["check"]
    if c["twice"]:
        say(f"  Same name twice: {', '.join(c['twice'])}")
    if c["tiny"]:
        say(f"  Very small files, maybe exported at the wrong size: {', '.join(c['tiny'])}")
    for r in results[1:3]:
        say(f"  Also some in {r['folder']} ({r['matched']} matched)")


if __name__ == "__main__":
    main()
