#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "studio-manager" / "scripts"))
import video
import this_computer

VIDEOS = {".mov", ".mp4", ".m4v"}
PLACES = 12
GAP = 0.1
EDGE = 96
SHAKY = 10.0


def _pixels(jpg, tmp):
    import sheet
    t = sheet.thumb(jpg, 48, tmp)
    if not t:
        return None
    w, h, rows = t
    return [sum(px) // 3 for row in rows for px in zip(row[0::3], row[1::3], row[2::3])], w


def measure(path, span=2.0, scratch=None):
    try:
        f = video.facts(path)
    except video.NotAVideo as e:
        return {"name": Path(path).name, "error": str(e)}
    except Exception as e:
        return {"name": Path(path).name, "error": "it can't be read (%s)" % type(e).__name__}
    L = float(f.get("length") or 0)
    if L <= 0:
        return {"name": Path(path).name, "error": "no length"}
    lo, hi = (0.2 * L, 0.8 * L) if L > 6 else (0.0, L)
    hi = max(lo, hi - min(span, L) / 2)
    pts = [lo + (hi - lo) * i / (PLACES - 1) for i in range(PLACES)] if hi > lo else [lo]
    times = []
    for t in pts:
        times += [t, t + GAP]
    with tempfile.TemporaryDirectory() as td:
        got = video.stills(path, times, Path(td), name="steady", edge=EDGE, f=f)
        if not got.get("ok"):
            return {"name": Path(path).name, "error": got.get("words") or got.get("state")}
        files = [str(Path(got["folder"]) / s["file"]) if s.get("file") else None for s in got["stills"]]
        tmp = Path(td) / "t.bmp"
        best = None
        for i, t in enumerate(pts):
            a, b = files[2 * i:2 * i + 2] if len(files) >= 2 * i + 2 else (None, None)
            if not a or not b:
                continue
            pa, pb = _pixels(a, tmp), _pixels(b, tmp)
            if not pa or not pb or len(pa[0]) != len(pb[0]):
                continue
            jump = sum(abs(x - y) for x, y in zip(pa[0], pb[0])) / len(pa[0])
            w = pa[1]
            sharp = sum(abs(pa[0][k + 1] - pa[0][k]) for k in range(len(pa[0]) - 1) if (k + 1) % w) / len(pa[0])
            score = jump - 0.15 * sharp
            if best is None or score < best[0]:
                best = (score, t, jump)
        if best is None:
            return {"name": Path(path).name, "error": "no stills"}
        start = max(0.0, best[1] - span / 2 + GAP / 2)
        pic = video.stills(path, [best[1]], Path(scratch) if scratch else Path(tempfile.mkdtemp()), name="steadiest", edge=360, f=f)
        one = (pic.get("stills") or [{}])[0] if pic.get("ok") else {}
        still = str(Path(pic["folder"]) / one["file"]) if one.get("file") else None
    return {"name": Path(path).name, "length": round(L, 1), "start": round(start, 1), "end": round(min(L, start + span), 1),
            "jump": round(best[2], 1), "shaky": best[2] > SHAKY, "still": still}


def _points(kit):
    try:
        import kit_points
        return bool(kit_points.is_pointing(Path(kit)))
    except (Exception, SystemExit):
        return False


def _of_kit(words):
    import kit as kit_mod
    import kit_points
    kit = kit_mod.find_kit(words)
    sheets = kit / ".kit" / "steady"
    if kit_points.is_pointing(kit):
        got = kit_points.check(kit, numbers=[], vnames=[v["name"] for v in kit_points.videos(kit, "footage")])
        if not got["ok"]:
            print("STOP: " + got["words"])
            sys.exit(2)
        found = kit_points.videos(kit, "footage")
        return [Path(v["path"]) for v in found], [v["name"] for v in found], sheets
    d = kit / "Footage"
    files = sorted(x for x in d.iterdir() if x.suffix.lower() in VIDEOS and not x.name.startswith(".")) if d.is_dir() and not d.is_symlink() else []
    return files, [f.name for f in files], sheets


def main():
    ap = argparse.ArgumentParser(description="the steadiest seconds of each clip, and one sheet of them")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--kit", default=None, help="a post kit, by its name or folder: its behind the scenes videos, wherever they are")
    ap.add_argument("--out", default=None, help="where the sheet goes (a new file; default: the post kit's own hidden folder, else a scratch folder; never beside the videos)")
    ap.add_argument("--span", type=float, default=2.0)
    a = ap.parse_args()
    if bool(a.kit) == bool(a.paths):
        ap.error("give a folder or videos, or --kit with a post kit (not both)")
    this_computer.utf8_output()
    if not video.can_look():
        print("This computer can't look inside videos yet (the Mac's own video tools aren't here), so I can't find "
              "the steadiest seconds. Choose the clips by eye.")
        sys.exit(2)
    vids, a.names, a.sheets_in = [], None, None
    if a.kit:
        vids, a.names, a.sheets_in = _of_kit(a.kit)
    for p in a.paths:
        p = Path(p).expanduser()
        if p.name == "Footage" and _points(p.parent):
            more, names, a.sheets_in = _of_kit(str(p.parent))
            a.names = (a.names or [x.name for x in vids]) + names
            vids += more
            continue
        if p.is_dir():
            vids += sorted(x for x in p.iterdir() if x.suffix.lower() in VIDEOS and not x.name.startswith("."))
        elif p.suffix.lower() in VIDEOS:
            vids.append(p)
        if a.names:
            a.names += [x.name for x in vids[len(a.names):]]
    if not vids:
        print("No videos there.")
        sys.exit(2)
    res = []
    scratch = Path(tempfile.mkdtemp(prefix="steady-stills-"))
    try:
        _run(a, vids, res, scratch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(json.dumps([{k: v for k, v in r.items() if k != "still"} for r in res]))


def _run(a, vids, res, scratch):
    for n, v in enumerate(vids, 1):
        r = measure(v, a.span, scratch)
        if a.names:
            r["name"] = a.names[n - 1]
        r["n"] = n
        res.append(r)
        if r.get("error"):
            print(f"{n}. {r['name']}: couldn't look ({r['error']})")
        else:
            print(f"{n}. {r['name']}: steadiest {r['start']}-{r['end']} s of {r['length']} s, jump {r['jump']}"
                  + (" (shaky all the way through: leave it out)" if r["shaky"] else ""))
    import reel
    stills = [Path(r["still"]) for r in res if r.get("still")]
    labels = [r["n"] for r in res if r.get("still")]
    if stills:
        if a.out:
            out = Path(a.out).expanduser()
        elif a.sheets_in:
            out = a.sheets_in
        elif vids[0].parent.name == "Footage" and (vids[0].parent.parent / ".kit").is_dir():
            out = vids[0].parent.parent / ".kit" / "steady"
        else:
            out = Path(tempfile.mkdtemp(prefix="steady-"))
        out.mkdir(parents=True, exist_ok=True)
        k = 1
        for s0 in range(0, len(stills), reel.PER_SHEET):
            name = "steadiest" if k == 1 else f"steadiest {k}"
            while (out / f"{name}.png").exists():
                k += 1
                name = f"steadiest {k}"
            for s in reel.make_sheets(stills[s0:s0 + reel.PER_SHEET], out, labels=labels[s0:s0 + reel.PER_SHEET], name=name):
                print(f"Sheet: {s}")
            k += 1


if __name__ == "__main__":
    main()
