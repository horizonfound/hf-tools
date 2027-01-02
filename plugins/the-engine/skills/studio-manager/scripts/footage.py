#!/usr/bin/env python3
"""The footage look: stills, contact sheets and sound for "Look through my footage for <shoot>", and saving the moments found."""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
import arrange
import kit as kit_mod
import reel_page
import sheet
import pictures
import exif_read

this_computer.utf8_output()

MAX_MOMENTS = 30
MOMENT_SECONDS = (3.0, 4.0)
SLACK = 0.02
DURING = 5.0
CLOSE_EVERY = 0.5
CLOSE_MOST = 48
LABEL_MAX = 80
GAP = 6
BG = (28, 28, 30)
LABEL_BG, LABEL_INK = (20, 20, 20), (240, 127, 90)
SCALE = 3
EXIT_NO_SHEETS = 3

GLYPHS = dict(sheet.DIGITS)
GLYPHS.update({
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
})

RULES = """How to choose (the full rules are in the reel skill's footage section):
  PHOTOS FIRST. The photos are the point of the reel; the footage only adds behind-the-scenes moments between them.
  The photos are the same with footage or without: the reel's photo pick, chosen on its own merit (the most
  beautiful and engaging, the ones that tell the best story, with variety and emotion). Never choose, leave out or
  move a photo because of a clip, and never limit the photos to the setting the footage shows. (In the whole edit,
  "Edit my reel for <shoot>", you do pick the photos, on their own merit, and WHERE each one goes follows
  edit-my-reel.md, step 3: after the clip of its look. This rule is only about which photos are good enough.)
  MOMENTS: find the best moments, as many as are genuinely good, up to 30 at most (fewer is fine): engaging,
  interesting, real reactions, the photographer and clients looking good. Judge each clip on how it looks; there
  are no banned kinds of moment. Loudness is a hint for where to look, never a reason to pick.
  Save each one 3 to 4 seconds long, starting where the good part starts; the first one never under 3 seconds.
  Their notes come first: find the moments they describe, keep them in the order they describe, always include
  them; if one can't be found, say so plainly and never invent one. The feel steers which moments.
  Match a photo ("photo": N) only for The reveal, only when it's obvious (same pose, same setting, an angle that
  agrees with where the photographer stood: check with close --photo N). No match is fine; a wrong one is worse.
  A label says what happens, in plain words; never a name or a fact the photographer didn't give.
"""


def say(msg):
    arrange.say(msg)


def stop(msg, code=1):
    say("STOP: " + msg)
    return code


def _unreadable(kit, e):
    line = e.words[0].lower() + e.words[1:]
    if e.damaged:
        line += (f" The file is damaged and there is no earlier save beside it. With their yes, "
                 f"`reel_page.py set-aside \"{kit.name}\"` keeps the damaged file aside and starts this shoot's reel page afresh.")
    return line


def layout(w, h):
    if h > w * 1.2:
        return 7, 216, 384, 14
    if w > h * 1.2:
        return 4, 384, 216, 20
    return 6, 252, 252, 24


def every_for(length):
    return 1 if length <= 120 else 2 if length <= 600 else 3 if length <= 900 else 4 if length <= 1200 else 5 if length <= 2400 else 8


def mmss(t):
    return reel_page.mmss(round(float(t), 1))


def secs(s):
    if isinstance(s, bool):
        return None
    if isinstance(s, (int, float)):
        return float(s) if math.isfinite(float(s)) else None
    if not isinstance(s, str):
        return None
    s = s.strip()
    m = re.fullmatch(r"(?:(\d{1,3}):)?(\d+(?:\.\d+)?)", s)
    if not m:
        return None
    return int(m.group(1) or 0) * 60 + float(m.group(2))


def fit_edge(w, h, cw, ch):
    if not w or not h:
        return max(cw, ch)
    k = min(cw / w, ch / h, 1.0)
    return max(16, int(math.floor(max(w, h) * k)))


def draw_text(cv, x0, y0, s, scale=SCALE, color=LABEL_INK):
    for ch in s:
        glyph = GLYPHS.get(ch)
        if glyph:
            for gy, line in enumerate(glyph):
                for gx, bit in enumerate(line):
                    if bit == "1":
                        cv.rect(x0 + gx * scale, y0 + gy * scale, scale, scale, color)
        x0 += 6 * scale


def label_box(label, scale=SCALE):
    return 6 * scale * len(label) + 12 - scale, 7 * scale + 7


def sheet_size(n, shape):
    cols, cw, ch = shape
    rows = max(1, (n + cols - 1) // cols)
    return cols * (cw + GAP) + GAP, rows * (ch + GAP) + GAP


def draw_sheet(cells, out, shape, tmp):
    cols, cw, ch = shape
    W, H = sheet_size(len(cells), shape)
    cv = sheet.Canvas(W, H, bg=BG)
    places = []
    for i, (pic, label) in enumerate(cells):
        x, y = GAP + (i % cols) * (cw + GAP), GAP + (i // cols) * (ch + GAP)
        shown = None
        if pic is not None:
            t = pictures.thumb_rows(pic, max(cw, ch), tmp)
            if t:
                w, h, rows = t
                if w > cw or h > ch:
                    k = min(cw / w, ch / h)
                    t2 = pictures.thumb_rows(pic, max(1, int(max(w, h) * k)), tmp)
                    if t2:
                        w, h, rows = t2
                if h > ch:
                    rows, h = rows[(h - ch) // 2:(h - ch) // 2 + ch], ch
                if w > cw:
                    cut = (w - cw) // 2
                    rows, w = [r[cut * 3:(cut + cw) * 3] for r in rows], cw
                cv.paste(x + (cw - w) // 2, y + (ch - h) // 2, w, h, rows)
                shown = [w, h]
        bw, bh = label_box(label)
        cv.rect(x, y, min(bw, cw), bh, LABEL_BG)
        draw_text(cv, x + 6, y + 4, label)
        places.append({"x": x, "y": y, "w": cw, "h": ch, "label": label, "shown": shown})
    out = Path(out)
    if os.path.lexists(out):
        raise FileExistsError(str(out))
    sheet.write_png(out, W, H, cv.rows)
    return places


def find(words):
    kit = kit_mod.find_kit(words)
    listed = arrange.kit_by_name(kit.name)
    if listed is None or Path(os.path.realpath(listed)) != Path(os.path.realpath(kit)):
        return None, kit
    return kit, kit


def looks_dir(kit):
    return reel_page.foot_work(kit) / "looks"


def video_of(vids, given):
    if not isinstance(given, str) or not given.strip():
        return None
    g = given.strip()
    if reel_page.KEY.fullmatch(g):
        hit = next((v for v in vids if v["key"] == g), None)
        if hit:
            return hit
    return reel_page.video_by_name(None, g, vids) if vids else None


def photo_times(kit):
    rec = kit_mod.load_rec(kit)
    out = {}
    for row in arrange.sheet_rows(kit):
        p = arrange.photo_path(kit, rec, row)
        if p is None:
            continue
        taken = exif_read.read(p).get("taken")
        if not taken:
            continue
        try:
            out[row["n"]] = datetime.fromisoformat(taken)
        except ValueError:
            continue
    return out


def taken_during(times, start, length):
    if start is None:
        return []
    out = []
    for n, t in sorted(times.items()):
        off = (t - start).total_seconds()
        if -DURING <= off <= length + DURING:
            out.append({"photo": n, "at": round(off, 1)})
    return out


def during_words(x, length):
    if x["at"] < 0:
        return "photo %d just before it started (%s s)" % (x["photo"], ("%g" % -x["at"]))
    if x["at"] > length:
        return "photo %d just after it ended" % x["photo"]
    return "photo %d at %s" % (x["photo"], mmss(x["at"]))


def their_notes(kit, reel=None):
    saved = reel_page.as_reel(reel_page.load(kit), reel).get("saved")
    saved = saved if isinstance(saved, dict) else {}
    ask = saved.get("ask") if isinstance(saved.get("ask"), str) else ""
    feel = saved.get("feel") if isinstance(saved.get("feel"), str) else ""
    return ask.strip(), feel.strip()


def reel_pick(kit, reel=None):
    order = reel_page.assistant_pick(kit, reel_page.as_reel(reel_page.load(kit), reel), kit_mod.load_rec(kit))
    return [x["n"] for x in order], [x["h"] for x in order]


def reel_words(kit, reel):
    with arrange.locked(reel_page.lock_path(kit)):
        rec, how = reel_page._strict(kit)
        if how == "prev":
            reel_page._put_back(kit, rec)
            say("NOTE: the newest save of this shoot's reels couldn't be read, so it was put back from the last good "
                "save (the damaged file is kept beside it). Tell them, and ask them to look that the reel is how they left it.")
    vid, why = reel_page.which_reel(kit, reel)
    if vid is None:
        return None, why
    vs, cur = reel_page.reel_names(kit)
    if len(vs) < 2:
        return vid, ""
    name = next(v["name"] for v in vs if v["id"] == vid)
    return vid, (f"This shoot has {len(vs)} reels ({reel_page.reels_line(vs, cur)}). This is for \"{name}\""
                 + (", the one open on the reel page." if vid == cur else ", not the one open on the reel page.")
                 + " Each reel has its own notes, photos and clips; name another with --reel \"<its name>\".")


def _sheet_name(i, v, k, what="sheet"):
    stem = this_computer.safe_name(Path(v["name"]).stem, limit=40, fallback="video")
    return "%02d %s - %s %02d.png" % (i, stem, what, k)


def take_stills(vm, v, times, into, name, shape):
    f = v["facts"]
    edge = fit_edge(f.get("w"), f.get("h"), shape[1], shape[2])
    path = v["path"]
    if v.get("kp") and not reel_page._reachable(v):
        path, f = reel_page._kept_copy(v.get("in_kit"), v), None
        if path is None:
            return None, {"words": v.get("away") or ""}
    r = vm.stills(path, times, into, name=name, edge=edge, f=f, deadline=time.time() + 60 + vm.still_secs() * len(times))
    if not r.get("ok"):
        return None, r
    folder = Path(r["folder"])
    cells = []
    for s in r["stills"]:
        if s.get("file"):
            at = float(s.get("at", s.get("asked", 0)))
            cells.append({"asked": float(s["asked"]), "at": round(at, 3), "label": mmss(at), "file": str(folder / s["file"]),
                          "w": s.get("w"), "h": s.get("h")})
    return cells, r


def write_sheets(cells, look, i, v, shape, per, what="sheet", first=None):
    tmp = look / ".sheet.bmp"
    sheets = []
    allc = ([first] if first else []) + cells
    try:
        for k, s in enumerate(range(0, len(allc), per), 1):
            chunk = allc[s:s + per]
            out = look / _sheet_name(i, v, k, what)
            places = draw_sheet([(c.get("file"), c["label"]) for c in chunk], out, shape[:3], tmp)
            sheets.append({"file": out.name, "path": str(out), "cells": [dict(c, place=p) for c, p in zip(chunk, places)]})
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return sheets


def cmd_scan(kit, every=None, reel=None):
    vm = reel_page._video()
    reel, which = reel_words(kit, reel)
    if reel is None:
        return stop(which + " Nothing was changed.")
    if which:
        say(which)
    if not reel_page.footage_ok(kit):
        return stop("this shoot's Footage folder is a link or not a folder, so I don't look in it.")
    coming = []
    vids = reel_page.list_videos(kit, coming, members=False)
    own = reel_page.single_scope(kit, reel)
    if own is not None:
        vids = [v for v in vids if v["name"] in own["videos"]]
        coming = [c for c in coming if (c.get("name") if isinstance(c, dict) else str(c)) in own["videos"]]
    if not vids and coming:
        return stop("the only footage is still being copied in. Run the scan again once it's done.")
    if not vids and reel_page.is_pointing(kit):
        return stop("there's no footage in this post kit yet. On the reel page, Add my footage lets them choose their videos.")
    if not vids:
        return stop(f"there's no footage yet. Videos go in the Footage folder inside {reel_page.short_name(kit.name)}: "
                    "on the reel page, Add my footage opens it.")
    why = reel_page.points_gate(kit, vnames=[v["name"] for v in vids])
    if why:
        return stop(why + " Then run the scan again.")
    ask, feel = their_notes(kit, reel)
    if ask:
        say("Their notes for this reel (follow them: find these moments first, keep them in the order they describe): " + ask)
    want = reel_page.direct_note(reel_page.as_reel(reel_page.load(kit), reel).get("saved"))
    if want:
        say("What they want this reel to be, word for word (find what it asks for first; the whole edit follows it, edit-my-reel.md): " + want)
    elif not ask:
        say("Their notes for this reel: none (they wrote nothing in the page's box).")
    if feel:
        say(f"They want it to feel {feel}. Choose the moments that bring that out, and order them to build it; "
            "the photos stay the reel's photo pick below (the reel skill's footage rules 1 and 5), not chosen again for this.")
    else:
        say("How it should feel: not picked.")
    say("")
    say(RULES)
    nums, marks = reel_pick(kit, reel)
    if nums:
        say("The reel's photo pick (the same with footage or without): "
            + ",".join(f"{n}{m}" for n, m in zip(nums, marks)) + ". Leave \"order\" out of the moments file and the page uses it.")
    else:
        say("NOTE: there is no photo pick of yours for this reel, and that is as it should be: they choose the photos, "
            "and you pick only when they ask (\"Pick my reel photos for <shoot>\"). Find the moments only: don't pick "
            "photos for this look, and leave \"order\" out of the moments file.")
    with arrange.locked(reel_page.lock_path(kit)):
        rec = reel_page.as_reel(reel_page.load(kit), reel)
    own = [m for m in reel_page.moments_of(rec) if m.get("by") == "you"]
    if own:
        say("Their own moments, already on the page (they stay first; don't save the same ones again): "
            + "; ".join(f"{m['video']} {mmss(m['start'])} to {mmss(m['end'])}" for m in own))
    can = vm.can_look()
    ok_pics, why_pics = pictures.ready()
    look = vm.fresh_folder(looks_dir(kit), "look")
    times_of = photo_times(kit)
    unseen = reel_page.points_gate(kit, [x["n"] for x in arrange.sheet_rows(kit)], strict=False) if reel_page.is_pointing(kit) else ""
    if unseen:
        say("NOTE: I can't match every photo to these videos by the clock right now. " + unseen)
    report = {"kit": kit.name, "when": arrange.now_iso(), "notes": ask, "feel": feel, "videos": []}
    say(f"\nThis look: {look}  (a new folder; earlier looks are kept as they were)")
    if coming:
        say("Still being copied into the Footage folder, so left out of this look: " + ", ".join(c["name"] for c in coming)
            + ". Run the scan again once the copy is done.")
    t_all = time.time()
    n_sheets = 0
    for i, v in enumerate(vids, 1):
        t0 = time.time()
        f = v["facts"]
        try:
            import reel_simple
            reel_simple.progress(kit, reel, i, len(vids))
        except Exception:
            pass
        say(f"(Looking at video {i} of {len(vids)}: {v['name']}"
            + (f", {mmss(float(f.get('length') or 0))} long" if not f.get("refused") else "") + "...)")
        if f.get("refused"):
            say(f"\n{i}. {v['name']}: {f['refused']} (left out)")
            report["videos"].append({"key": v["key"], "name": v["name"], "refused": f["refused"]})
            continue
        length = float(f.get("length") or 0)
        ev = float(every) if every else every_for(length)
        cols, cw, ch, per = layout(f.get("w") or 0, f.get("h") or 0)
        n = max(1, int(math.ceil(length / ev - 1e-6)))
        times = [round(k * ev, 3) for k in range(n)]
        cells, sheets, gap, late = [], [], None, []
        if can and ok_pics:
            cells, r = take_stills(vm, v, times, look, v["key"], (cols, cw, ch))
            if cells is None:
                gap = r.get("words") or "I couldn't take stills from it."
                cells = []
            elif cells:
                sheets = write_sheets(cells, look, i, v, (cols, cw, ch), per)
            late = [float(x["asked"]) for x in (r.get("stills") or []) if x.get("error") == "out of time"]
        elif not can:
            gap = this_computer.NO_STILLS_STOPPED_PC if vm.stopped_by_windows() else this_computer.NO_LOOK_CHAT
        else:
            gap = why_pics
        try:
            db, how = vm.loudness(v["path"], f=f)
        except Exception as e:
            db, how = None, f"{e.__class__.__name__}"
        loud = vm.loud_moments(db or [])
        start = vm.recorded_local(f)
        during = taken_during(times_of, start, length)
        shape = "tall" if ch > cw else "wide" if cw > ch else "square"
        item = {"key": v["key"], "name": v["name"], "length": round(length, 2), "w": f.get("w"), "h": f.get("h"),
                "shape": shape, "recorded": f.get("recorded") or "", "recorded_from": f.get("recorded_from") or "",
                "has_audio": bool(f.get("has_audio")), "every": ev, "layout": [cols, cw, ch, per],
                "stills": [{k: c[k] for k in ("asked", "at", "label", "w", "h")} for c in cells],
                "sheets": [{"file": s["file"], "from": s["cells"][0]["label"], "to": s["cells"][-1]["label"],
                            "cells": [{"label": c["label"], "at": c["at"], "place": c["place"]} for c in s["cells"]]} for s in sheets],
                "no_sheets": gap, "loud": loud, "sound": how if db is None else ("no sound" if not f.get("has_audio") else "read"),
                "photos_during": during, "took": round(time.time() - t0, 1)}
        report["videos"].append(item)
        n_sheets += len(sheets)
        rec_words = f", recorded {start:%b %d %H:%M:%S}" if start else ""
        say(f"\n{i}. {v['name']}  (key {v['key']}): {mmss(length)} long, {f.get('w')}x{f.get('h')} {shape}{rec_words}. "
            + (f"{len(cells)} stills (one every {ev:g} s) on {len(sheets)} sheet{'s' if len(sheets) != 1 else ''}, in {item['took']} s."
               if sheets else "No sheets: " + str(gap)))
        for s in sheets:
            say(f"  sheet, {s['cells'][0]['label']} to {s['cells'][-1]['label']}: {s['path']}")
        if late:
            say(f"  NOTE: I ran out of time on this video from {mmss(min(late))}: the {len(late)} stills after that weren't "
                f"taken, so this look stops there. Take the rest with close looks from {mmss(min(late))}, or run the scan again.")
            item["out_of_time_from"] = round(min(late), 2)
        if loud:
            say("  Loudest moments (laughs, squeals, talking up): " + ", ".join(f"{mmss(x['at'])} (+{x['above_room']} dB)" for x in loud))
        elif not f.get("has_audio"):
            say("  No sound in this video.")
        elif db is None:
            say(f"  I couldn't read its sound ({how}).")
        else:
            say("  Nothing jumps out of the sound.")
        if during:
            say("  Photos taken while this was recording (if the camera's and phone's clocks agree): "
                + ", ".join(during_words(x, length) for x in during))
        elif unseen and start:
            say("  None of the photos I can reach right now were taken while this was recording.")
        elif times_of and start:
            say("  No photos were taken while this was recording, going by the clocks (they may not agree).")
        elif not start:
            say("  The video doesn't say when it was recorded, so I can't match photos to it by the clock.")
    (look / "scan.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    say(f"\nDone in {round(time.time() - t_all, 1)} s.")
    if not n_sheets:
        say("NOTE: no sheets were made, so there is nothing to look through on this computer. "
            + ("Stills can't be taken from a video on this PC yet: its free add-on does that." if not can else ""))
        return EXIT_NO_SHEETS
    say(f"Next: read each sheet once ({n_sheets} in all). Then a close look only at the promising stretches, a handful at most: "
        f"footage.py close \"{kit.name}\" <key> <from> <to> (add --photo N for The reveal). Then save: "
        f"footage.py moments \"{kit.name}\" --file <moments.json>.")
    return 0


def cmd_close(kit, given, a, b, every=CLOSE_EVERY, photo=None):
    vm = reel_page._video()
    vids = reel_page.list_videos(kit)
    v = video_of(vids, given)
    if v is None:
        return stop(f"there's no video \"{given}\" in this shoot's Footage folder. Use the key the scan printed.")
    f = v["facts"]
    why = v["away"] if v.get("kp") and v.get("away") else ""
    why = why or reel_page.points_gate(kit, [photo] if photo is not None else [], [v["name"]])
    if why:
        return stop(why + " Then run close again.")
    if f.get("refused"):
        return stop(f"{v['name']}: {f['refused']}")
    length = float(f.get("length") or 0)
    s, e = secs(a), secs(b)
    if s is None or e is None or e <= s or s < 0:
        return stop("give the stretch as two times, the first before the second (like 0:42 0:50, or 42 50).")
    if s >= length:
        return stop(f"{v['name']} is only {mmss(length)} long.")
    e = min(e, length)
    try:
        every = float(every)
    except (TypeError, ValueError):
        every = CLOSE_EVERY
    if not math.isfinite(every) or every < 0.1:
        return stop("--every is how many seconds between stills: 0.1 or more.")
    times = []
    k = 0
    while True:
        t = round(s + k * every, 3)
        if t > e + 1e-6:
            break
        times.append(t)
        k += 1
    cut = len(times) > CLOSE_MOST
    times = times[:CLOSE_MOST]
    first = None
    rows = {x["n"]: x for x in arrange.sheet_rows(kit)}
    if photo is not None:
        if photo not in rows:
            return stop(f"photo {photo} isn't on this shoot's numbered list.")
        p = arrange.photo_path(kit, kit_mod.load_rec(kit), rows[photo])
        if p is None:
            return stop(f"photo {photo} can't be read right now. Is the drive plugged in?")
        first = {"label": f"PHOTO {photo}", "file": str(p), "photo": photo}
    if not vm.can_look():
        say("NOTE: " + (this_computer.NO_STILLS_STOPPED_PC if vm.stopped_by_windows() else this_computer.NO_LOOK_CHAT) + " So there is no close look here.")
        return EXIT_NO_SHEETS
    cols, cw, ch, per = layout(f.get("w") or 0, f.get("h") or 0)
    look = vm.fresh_folder(looks_dir(kit), "close")
    cells, r = take_stills(vm, v, times, look, v["key"], (cols, cw, ch))
    if cells is None:
        return stop(r.get("words") or "I couldn't take stills from that video.")
    i = next((k for k, x in enumerate(vids, 1) if x["key"] == v["key"]), 1)
    sheets = write_sheets(cells, look, i, v, (cols, cw, ch), per, what="close", first=first)
    (look / "close.json").write_text(json.dumps({"kit": kit.name, "key": v["key"], "name": v["name"], "from": s, "to": e,
                                                 "every": every, "photo": photo,
                                                 "sheets": [{"file": x["file"], "cells": [{"label": c["label"], "at": c.get("at"),
                                                             "photo": c.get("photo"), "place": c["place"]} for c in x["cells"]]}
                                                            for x in sheets]}, indent=1, ensure_ascii=False), encoding="utf-8")
    say(f"{v['name']}, close look {mmss(s)} to {mmss(times[-1])}, a still every {every:g} s"
        + (f", after finished photo {photo} (the first picture)" if photo else "") + ":")
    for x in sheets:
        say(f"  {x['path']}")
    if cut:
        say(f"(That stretch is longer than {CLOSE_MOST} stills; this look stops at {mmss(times[-1])}. Run close again from there for the rest.)")
    return 0


class Wrong(Exception):
    pass


def _moment_id(k, name, s, e):
    return "m%d-%s" % (k, hashlib.sha1(("%s|%s|%s" % (arrange._nfc(name), round(s, 2), round(e, 2))).encode("utf-8")).hexdigest()[:6])


def check_moments(d, vids, on_sheet, pick):
    if not isinstance(d, dict) or set(d) - {"moments", "order"}:
        raise Wrong("the file must be {\"moments\": [...]} (and, if you need it, \"order\"), nothing else.")
    ms = d.get("moments")
    if not isinstance(ms, list) or not ms:
        raise Wrong("there are no moments in the file.")
    if len(ms) > MAX_MOMENTS:
        raise Wrong(f"{len(ms)} moments: the most I pick is {MAX_MOMENTS}. Keep the best {MAX_MOMENTS} and save again.")
    lo, hi = MOMENT_SECONDS
    out, seen = [], set()
    for i, m in enumerate(ms, 1):
        if not isinstance(m, dict) or set(m) - {"video", "start", "end", "label", "photo"}:
            raise Wrong(f"moment {i}: each moment has a video, a start, an end, a label and (only for The reveal) a photo, nothing else.")
        v = video_of(vids, m.get("video"))
        if v is None:
            raise Wrong(f"moment {i}: there's no video \"{m.get('video')}\" in the Footage folder. Use a key the scan printed.")
        f = v["facts"]
        if f.get("refused"):
            raise Wrong(f"moment {i}: {v['name']} can't be used ({f['refused']})")
        length = float(f.get("length") or 0)
        if v.get("away") and v.get("kp") and not length:
            raise Wrong(f"moment {i}: {v['away']}")
        s, e = secs(m.get("start")), secs(m.get("end"))
        if s is None or e is None:
            raise Wrong(f"moment {i}: give its start and end as seconds (42.0) or minutes and seconds (\"0:42\").")
        if s < 0 or e <= s:
            raise Wrong(f"moment {i}: it ends before it starts.")
        if e > length + SLACK:
            raise Wrong(f"moment {i}: it runs past the end of {v['name']}, which is {mmss(length)} long.")
        e = min(e, length)
        span = e - s
        whole = length < lo and s <= SLACK and e >= length - SLACK
        if span < lo - SLACK and not (whole and i > 1):
            if i == 1:
                raise Wrong(f"moment 1 is {span:.1f} seconds: the first moment opens the reel and is never under {lo:g} seconds.")
            raise Wrong(f"moment {i} is {span:.1f} seconds: save each moment {lo:g} to {hi:g} seconds long"
                        + (f" ({v['name']} is only {mmss(length)} long: use all of it)" if length < lo else "") + ".")
        if span > hi + SLACK:
            raise Wrong(f"moment {i} is {span:.1f} seconds: save each moment {lo:g} to {hi:g} seconds long. "
                        "The photographer can make it longer on the page.")
        label = m.get("label", "")
        if label is None:
            label = ""
        if not isinstance(label, str) or "\x00" in label:
            raise Wrong(f"moment {i}: its label must be plain words.")
        label = re.sub(r"\s+", " ", label).strip()[:LABEL_MAX]
        photo = m.get("photo")
        if photo is not None and (type(photo) is not int or photo not in on_sheet):
            raise Wrong(f"moment {i}: photo {photo} isn't on this shoot's numbered list (or leave it null: a match is only for The reveal).")
        tag = (arrange._nfc(v["name"]).casefold(), round(s, 2), round(e, 2))
        if tag in seen:
            raise Wrong(f"moment {i} is the same as an earlier one.")
        seen.add(tag)
        out.append({"id": _moment_id(i, v["name"], s, e), "video": v["name"], "start": round(s, 2), "end": round(e, 2),
                    "label": label, "photo": photo, "keep": True})
    bts = None
    order = d.get("order")
    if order not in (None, ""):
        if not isinstance(order, str):
            raise Wrong("order is the photos as reel.py reads them, like \"41,10,14,6\".")
        toks = [x.strip() for x in order.split(",") if x.strip()]
        bts, nums = [], []
        for x in toks:
            mm = re.fullmatch(r"(\d+)([+-]?)", x)
            if not mm or int(mm.group(1)) not in on_sheet or int(mm.group(1)) in nums:
                raise Wrong(f"order: \"{x}\" isn't a photo on this shoot's numbered list (or it is there twice).")
            nums.append(int(mm.group(1)))
            bts.append({"n": int(mm.group(1)), "h": mm.group(2)})
        if len(bts) > reel_page.MAX_PICKS:
            raise Wrong(reel_page.OUR_WORDS["too_many"])
        if pick and set(nums) != set(pick):
            raise Wrong("order: those aren't the photos picked for the reel. The photos are the same with footage or "
                        "without (never chosen to match a clip): leave order out, or change the reel's pick first with "
                        "kit.py picks --reel.")
    return out, bts


def carry_sel(saved, old_ms, new_ms, keep_ids):
    sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else None
    if not sel:
        return None

    def tag(m):
        try:
            return (arrange._nfc(str(m.get("video") or "")).casefold(), round(float(m["start"]), 2), round(float(m["end"]), 2))
        except (TypeError, ValueError):
            return None
    new_by = {tag(m): m["id"] for m in new_ms}
    remap = {m["id"]: new_by.get(tag(m)) for m in old_ms if isinstance(m.get("id"), str)}
    out = {}
    for st, ids in sel.items():
        if not isinstance(ids, list):
            continue
        got = []
        for x in ids:
            y = remap.get(x, x) if x in remap else x
            if y and y in keep_ids and y not in got:
                got.append(y)
        if got or not ids:
            out[st] = got
    return None if out == sel else out


def note_found(rec, new):
    def tag(m):
        try:
            return (arrange._nfc(str(m.get("video") or "")).casefold(), round(float(m["start"]), 2), round(float(m["end"]), 2))
        except (KeyError, TypeError, ValueError):
            return None
    have = {tag(m) for m in new}
    ids = {m["id"] for m in new}
    before = rec.get("moments_found") if isinstance(rec.get("moments_found"), list) and rec.get("moments_found") else None
    if before is None:
        before = [m for m in reel_page.found_moments(rec) if not m.get("set")]
    kept = [m for m in before if isinstance(m, dict) and tag(m) not in have and m.get("id") not in ids]
    rec["moments_found"] = kept + [dict(m) for m in new]


def cmd_moments(kit, file, reel=None):
    reel, which = reel_words(kit, reel)
    if reel is None:
        return stop(which + " Nothing was saved.")
    try:
        d = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return stop(f"couldn't read the moments file ({e.__class__.__name__}). Nothing was saved.")
    vids = reel_page.list_videos(kit)
    if not vids:
        return stop("there's no footage in this shoot's Footage folder. Nothing was saved.")
    rows = arrange.sheet_rows(kit)
    on_sheet = {x["n"] for x in rows}
    pick, _marks = reel_pick(kit, reel)
    try:
        new, bts = check_moments(d, vids, on_sheet, pick)
    except Wrong as e:
        return stop(str(e) + " Nothing was saved.")
    stills = []
    with arrange.locked(reel_page.lock_path(kit)):
        rec, rows, stamp = reel_page.sync(kit)
        if not stamp:
            return stop("couldn't read this shoot's numbered list. Nothing was saved.")
        if {x["n"] for x in rows} != on_sheet:
            return stop("the shoot's numbered list changed while I checked. Run this again. Nothing was saved.")
        found_before = [m for m in reel_page.found_moments(rec) if not m.get("set")]
        try:
            turned = reel_page.reels.turned(rec, reel, reel_page.REEL_LIVE, reel_page.REEL_FIRST)
            turned.__enter__()
        except reel_page.reels.Wrong as e:
            return stop(str(e) + " Nothing was saved.")
        try:
            theirs = [m for m in reel_page.moments_of(rec) if m.get("by") == "you"]
            raw = rec.get("moments") if isinstance(rec.get("moments"), list) else []
            earlier = [m for m in raw if not any(m is t for t in theirs)]
            stay = []
            if reel_page.shares(kit):
                was = {m["id"]: m for m in reel_page.moments_of({"moments": earlier})}
                for m in new:
                    same = next((x for x in was.values() if (x["video"], round(float(x["start"]), 2), round(float(x["end"]), 2)) == (m["video"], m["start"], m["end"])), None)
                    if same and not any(n is not m and n["id"] == same["id"] for n in new):
                        m["id"] = same["id"]
                        if same.get("named") is True:
                            m.update(label=same.get("label") or "", named=True)
                stay = [x for x in was.values() if not any(x["id"] == m["id"] for m in new)
                        and (x.get("set") or x.get("named") is True or reel_page._uses(rec, x["id"], False) or not any(reel_page._same_clip(x, m) for m in new))]
                earlier = [m for m in earlier if not any(m is x for x in stay)]
            if earlier:
                rec.setdefault("earlier_looks", []).append({"when": time.time(), "moments": earlier})
            rec["moments"] = theirs + new + stay
            rec["moments_at"] = time.time()
            if bts is not None:
                rec["claude_bts"] = bts
            saved = rec.get("saved") if isinstance(rec.get("saved"), dict) else None
            moved = False
            if saved is not None:
                sel = carry_sel(saved, [m for m in earlier if isinstance(m, dict) and "start" in m and "end" in m and "id" in m],
                                new, {m["id"] for m in rec["moments"]})
                if sel is not None:
                    saved["sel"] = sel
                    saved["updated"] = time.time()
                    rec["rev"] = int(rec.get("rev") or 0) + 1
                    rec.pop("from", None)
                    moved = True
        finally:
            turned.__exit__(None, None, None)
        if not (isinstance(rec.get("moments_found"), list) and rec.get("moments_found")):
            rec["moments_found"] = found_before
        note_found(rec, new)
        if reel_page.shares(kit):
            reel_page.share_clips(rec, new, reel)
        reel_page._stamp_names(rec, rows, stamp)
        reel_page.save(kit, rec)
        for m in new:
            v = reel_page.video_by_name(kit, m["video"], vids)
            if v is not None:
                stills.append((m["id"], v, (m["start"] + m["end"]) / 2))
    made = 0
    if reel_page._video().can_look():
        for mid, v, at in stills:
            d_ = reel_page.foot_work(kit) / "moments" / mid
            if d_.is_dir() and any(x.lower().endswith(".jpg") for x in os.listdir(d_)):
                continue
            reel_page._moment_still(kit, mid, v, at)
            made += 1
    if which:
        say(which)
    say(f"Saved {len(new)} moment{'s' if len(new) != 1 else ''} for the reel page"
        + (f", after their own {len(theirs)}" if theirs else "") + (" and the photos for the reel with footage" if bts is not None else "") + ".")
    for k, m in enumerate(new, 1):
        say(f"  {k}. {m['video']}, {mmss(m['start'])} to {mmss(m['end'])} ({m['end'] - m['start']:.1f} s): {m['label'] or '(no label)'}"
            + (f", matched to photo {m['photo']}" if m["photo"] else ""))
    if bts is not None and not pick:
        say("NOTE: there is no photo pick for the reel without footage yet. Save the same photos with kit.py picks --reel, "
            "so the reel has the same photos with footage or without.")
    if stay:
        say(f"(The {len(stay)} clip{'s' if len(stay) != 1 else ''} found or changed earlier {'are' if len(stay) != 1 else 'is'} still on the page, after these.)")
    if moved:
        say("(A clip they had selected for a style is carried over to its new card; any that is gone was taken out of the selection.)")
    if earlier:
        say(f"(The {len(earlier)} moment{'s' if len(earlier) != 1 else ''} from my earlier look {'are' if len(earlier) != 1 else 'is'} kept in the record, not on the page.)")
    say("The page shows them by itself in a few seconds, under Clips from your videos (or Your clips).")
    return 0


PICK_STILLS = 8
NAMES_MOST = 200


def their_clips(rec):
    seen, out = set(), []
    first = reel_page.REEL_FIRST
    for vid, data in reel_page.reels.each(rec, reel_page.REEL_LIVE, first):
        name = reel_page.reels.name_of(rec, vid, first)
        for m in reel_page.moments_of(data):
            if m.get("by") == "you" and m["id"] not in seen:
                seen.add(m["id"])
                out.append((vid, name, m))
    return out


def cmd_picks(kit, all_of_them=False):
    vm = reel_page._video()
    with arrange.locked(reel_page.lock_path(kit)):
        rec = reel_page.load_strict(kit)
    clips = their_clips(rec)
    todo = [c for c in clips if all_of_them or c[2] in reel_page.unnamed_picks([c[2]])]
    if not clips:
        say("They haven't made any clips of their own yet (Start here and End here on the reel page's timeline).")
        return 0
    if not todo:
        say("Every clip they picked has a name.")
        return 0
    if not vm.can_look():
        say("NOTE: " + (this_computer.NO_STILLS_STOPPED_PC if vm.stopped_by_windows() else this_computer.NO_NAMES_PC))
        return EXIT_NO_SHEETS
    vids = reel_page.list_videos(kit)
    look = vm.fresh_folder(looks_dir(kit), "picks")
    say(f"{len(todo)} clip{'s' if len(todo) != 1 else ''} of theirs to name" + ("" if all_of_them else " (not named yet)")
        + f". One sheet each, in {look}:")
    made = 0
    for k, (vid, reel_name, m) in enumerate(todo, 1):
        v = reel_page.video_by_name(kit, m["video"], vids)
        s, e = float(m["start"]), float(m["end"])
        head = f"  {m['id']}  reel \"{reel_name}\"  {m.get('label') or '(no label)'}  {mmss(s)} to {mmss(e)} ({e - s:.1f} s)"
        if v is None:
            say(head + "  (its video isn't in the Footage folder now, so no sheet)")
            continue
        if v["facts"].get("refused"):
            say(head + f"  ({v['name']}: {v['facts']['refused']})")
            continue
        every = max(0.5, round((e - s) / PICK_STILLS, 1))
        times, t = [], s
        while t <= e + 1e-6 and len(times) < CLOSE_MOST:
            times.append(round(t, 3))
            t += every
        cols, cw, ch, per = layout(v["facts"].get("w") or 0, v["facts"].get("h") or 0)
        cells, r = take_stills(vm, dict(v, in_kit=kit), times, look, m["id"], (cols, cw, ch))
        if cells is None:
            say(head + f"  (no sheet: {r.get('words') or 'the stills could not be taken'})")
            continue
        i = next((n for n, x in enumerate(vids, 1) if x["key"] == v["key"]), 1)
        sheets = write_sheets(cells, look, i, dict(v, name=m["id"] + " " + v["name"]), (cols, cw, ch), per, what="pick")
        say(head + "  " + sheets[0]["path"] if sheets else head)
        made += 1
    (look / "picks.json").write_text(json.dumps({"kit": kit.name, "clips": [{"id": m["id"], "reel": vid, "video": m["video"], "start": m["start"],
                                                                              "end": m["end"], "label": m.get("label") or ""} for vid, _n, m in todo]},
                                                indent=1, ensure_ascii=False), encoding="utf-8")
    say(f"Read each sheet once, then save the names with: python3 footage.py describe \"{kit.name}\" --file names.json")
    return 0 if made else EXIT_NO_SHEETS


class WrongNames(Exception):
    pass


def check_names(d, known):
    if not isinstance(d, dict) or not isinstance(d.get("clips"), dict) or not d["clips"] or set(d) - {"clips"}:
        raise WrongNames('the names file needs {"clips": {"<clip id>": {"label": "..."}}}, one short name for each clip.')
    if len(d["clips"]) > NAMES_MOST:
        raise WrongNames(f"that's more than {NAMES_MOST} clips in one file.")
    out = {}
    for cid, w in d["clips"].items():
        if not isinstance(cid, str) or not reel_page.MOMENT_ID.fullmatch(cid):
            raise WrongNames(f"\"{str(cid)[:40]}\" isn't a clip id (they look like u1-81563a).")
        if cid not in known:
            raise WrongNames(f"clip {cid} isn't in any reel of this shoot. Run picks again and use the ids it prints.")
        if not isinstance(w, dict):
            raise WrongNames(f"{cid} needs {{\"label\": \"...\"}}.")
        if "about" in w:
            raise WrongNames(f"{cid} has an \"about\": a clip has no description, the short name is enough. Give each clip its label only.")
        if set(w) - {"label"}:
            raise WrongNames(f"{cid} has a field I don't know ({', '.join(sorted(set(w) - {'label'}))[:60]}). Each clip takes \"label\" only.")
        label = w.get("label")
        if not isinstance(label, str) or not label.strip():
            raise WrongNames(f"{cid} needs a label: a short plain name of what happens in it.")
        if "\n" in label.strip() or "\r" in label.strip():
            raise WrongNames(f"the label for {cid} runs over more than one line: one short line.")
        label = " ".join(label.split())
        if len(label) > LABEL_MAX:
            raise WrongNames(f"the label for {cid} is longer than {LABEL_MAX} characters ({len(label)}): keep it short.")
        out[cid] = label
    return out


def cmd_describe(kit, file):
    try:
        d = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return stop(f"couldn't read the names file ({e.__class__.__name__}). Nothing was saved.")
    with arrange.locked(reel_page.lock_path(kit)):
        rec = reel_page.load_strict(kit)
        known = {m["id"] for _v, _n, m in their_clips(rec)}
        try:
            names = check_names(d, known)
        except WrongNames as e:
            return stop(str(e) + " Nothing was saved.")
        changed, where = 0, {}
        for vid, reel_name, data in ((vid, reel_page.reels.name_of(rec, vid, reel_page.REEL_FIRST), data)
                                     for vid, data in reel_page.reels.each(rec, reel_page.REEL_LIVE, reel_page.REEL_FIRST)):
            for m in data.get("moments") or []:
                if isinstance(m, dict) and m.get("id") in names and m.get("by") == "you":
                    where.setdefault(m["id"], []).append(reel_name)
                    if m.get("label") != names[m["id"]] or m.get("named") is not True:
                        m["label"] = names[m["id"]]
                        m["named"] = True
                        changed += 1
        if changed:
            rec["moments_at"] = time.time()
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            reel_page.save(kit, rec)
    if not changed:
        say(f"Those {len(names)} clip{'s' if len(names) != 1 else ''} already {'have' if len(names) != 1 else 'has'} these names. Nothing was written.")
        return 0
    say(f"Named {len(names)} clip{'s' if len(names) != 1 else ''} ({changed} card{'s' if changed != 1 else ''} changed). The page shows them by itself in a few seconds.")
    for cid, label in names.items():
        say(f"  {cid}: {label}" + (f"  (in {', '.join(where[cid])})" if len(where.get(cid, [])) > 1 else ""))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("words")
    s.add_argument("--every", type=float, help="seconds between stills (her default goes by the video's length)")
    c = sub.add_parser("close")
    c.add_argument("words")
    c.add_argument("video", help="the video's key (from the scan) or its file name")
    c.add_argument("start")
    c.add_argument("end")
    c.add_argument("--every", type=float, default=CLOSE_EVERY)
    c.add_argument("--photo", type=int, help="put this finished photo first, to compare (The reveal only)")
    m = sub.add_parser("moments")
    m.add_argument("words")
    m.add_argument("--file", required=True)
    for x in (s, m):
        x.add_argument("--reel", help="when the shoot has several reels: the reel this is for, by its name "
                                      "(without it: the reel being worked on on the reel page)")
    pk = sub.add_parser("picks", help="their own clips that have no name yet, each with a sheet to read")
    pk.add_argument("words")
    pk.add_argument("--all", action="store_true", help="every clip of theirs, named or not")
    ds = sub.add_parser("describe", help="save a short name for each of their clips, from a file")
    ds.add_argument("words")
    ds.add_argument("--file", required=True)
    a = ap.parse_args()
    import fresh
    fresh.announce()
    kit, found = find(a.words)
    if kit is None:
        return stop(f"\"{found.name}\" isn't in Your Content, so the reel page can't show it.")
    if a.cmd == "scan" and a.every is not None and (not math.isfinite(a.every) or a.every < 0.5):
        return stop("--every is how many seconds between stills: 0.5 or more.")
    if a.cmd == "describe":
        try:
            return cmd_describe(kit, a.file)
        except arrange.Busy:
            return stop("this shoot's reel page is being written by something else right now. Nothing was changed. Try again in a moment.", 2)
        except reel_page.RecordUnreadable as e:
            return stop(_unreadable(kit, e), 2)
    try:
        vm = reel_page._video()
        with vm.turn(vm.TURN_WAIT, waiting=lambda: say(
                "(Another video is being got ready on this computer right now, most likely a preview on the reel page. "
                "Waiting for it to finish; this can take a few minutes for a long video.)")) as ok:
            if not ok:
                return stop("another video was still being got ready on this computer after " + str(vm.TURN_WAIT // 60)
                            + " minutes, so I didn't look. Nothing was changed. Run the same command again.", 2)
            if a.cmd == "scan":
                return cmd_scan(kit, a.every, a.reel)
            if a.cmd == "close":
                return cmd_close(kit, a.video, a.start, a.end, a.every, a.photo)
            if a.cmd == "picks":
                return cmd_picks(kit, a.all)
            return cmd_moments(kit, a.file, a.reel)
    except arrange.Busy:
        return stop("this shoot's reel page is being written by something else right now. Nothing was changed. Try again in a moment.", 2)
    except reel_page.RecordUnreadable as e:
        return stop(_unreadable(kit, e), 2)


if __name__ == "__main__":
    sys.exit(main())
