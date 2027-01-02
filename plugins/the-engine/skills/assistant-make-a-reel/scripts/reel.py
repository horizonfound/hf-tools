#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import bisect
import errno
import json
import subprocess
import os
import re
import sys
import unicodedata
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "studio-manager" / "scripts"))
import beats_lite
import capcut
import timing
import record_file
import pictures
import sound
import this_computer
this_computer.utf8_output()
QUIT = capcut.QUIT

PHOTOS = {".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff"}
SONGS = {".mp3", ".m4a", ".aac", ".wav", ".aif", ".aiff", ".flac"}
HOME = Path(os.environ.get("STUDIO_HOME") or Path.home() / ".studio")
PER_SHEET = 48
EVEN_BPM = 100.0

REEL_WORK_IN_KIT = True
REEL_NAME = "folder"


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def slug(s):
    return re.sub(r"[^\w\-]+", "-", s.strip()).strip("-") or "reel"


def edited_photos(folder):
    folder = Path(folder)
    if not folder.is_dir() and _pointing(folder.parent):
        say(f"STOP: this post kit uses its photos where they are, so it has no Photos folder. Give --kit \"{folder.parent.name}\" "
            "(the kit's own folder) and the numbers are the ones on its list.")
        sys.exit(2)
    if not folder.is_dir():
        say(f"STOP: no folder at {folder}")
        sys.exit(2)
    out = [p for p in sorted(folder.iterdir(), key=lambda p: p.name.lower())
           if p.is_file() and p.suffix.lower() in PHOTOS and not p.name.startswith(".")]
    if not out:
        say(f"STOP: no photos in {folder}")
        sys.exit(2)
    return out


def _pointing(kit):
    if not kit:
        return False
    try:
        import kit_points
        return bool(kit_points.is_pointing(Path(kit).expanduser()))
    except (Exception, SystemExit):
        return False


def kit_reel_name(folder_name, short):
    return f"{short if REEL_NAME == 'short' else folder_name} reel"


def kit_workdir(kit):
    if not REEL_WORK_IN_KIT or not kit:
        return None
    k = Path(kit).expanduser()
    if not (k / ".kit").is_dir():
        return None
    d = k / ".kit" / "reels"
    d.mkdir(exist_ok=True)
    return d


def work_of(a):
    w = getattr(a, "work", None)
    if w:
        d = Path(w).expanduser()
        d.mkdir(parents=True, exist_ok=True)
        return d
    return workdir(a.shoot, a.folder, getattr(a, "kit", None))


def workdir(shoot, folder, kit=None):
    d = kit_workdir(kit)
    if d is not None:
        return d
    name = slug(shoot or Path(folder).name)
    if this_computer.WINDOWS:
        name = this_computer.unreserved(name)
    d = HOME / "reels" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _thumb(src, size, tmp):
    import sheet
    return sheet.thumb(src, size, tmp)


def _pictures_note():
    ok, why = pictures.ready()
    return None if ok else "NOTE: the sheet shows numbers but no photos. " + why


def make_sheets(photos, out_dir, cell=200, per_row=6, labels=None, name="sheet"):
    import sheet
    tmp = out_dir / ".thumb.bmp"
    paths = []
    gap, tag = 8, 34
    for s in range(0, len(photos), PER_SHEET):
        chunk = photos[s:s + PER_SHEET]
        rows_n = (len(chunk) + per_row - 1) // per_row
        W = per_row * (cell + gap) + gap
        H = rows_n * (cell + gap) + gap
        cv = sheet.Canvas(W, H, bg=(30, 30, 30))
        for i, p in enumerate(chunk):
            n = labels[s + i] if labels else s + i + 1
            x = gap + (i % per_row) * (cell + gap)
            y = gap + (i // per_row) * (cell + gap)
            t = _thumb(p, cell, tmp)
            if t:
                w, h, rows = t
                cv.paste(x + (cell - w) // 2, y + (cell - h) // 2, w, h, rows)
            cv.rect(x, y, tag + 12 * len(str(n)), tag, (20, 20, 20))
            cv.text(x + 6, y + 6, str(n), scale=3, color=(240, 127, 90))
        out = out_dir / (f"{name}-{s // PER_SHEET + 1}.png" if name == "sheet" else f"{name}.png")
        sheet.write_png(out, W, H, cv.rows)
        paths.append(out)
    if tmp.exists():
        tmp.unlink()
    return paths


def _photo_key(name):
    return unicodedata.normalize("NFC", Path(str(name)).name)


def numbers_before(path):
    there, retired = list_before(path)
    out = dict(there)
    for k, n in retired.items():
        if k not in out and n not in set(out.values()):
            out[k] = n
    return out


def list_before(path):
    if not path:
        return {}, {}
    try:
        d = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
        rows = d.get("photos", []) if isinstance(d, dict) else []
        gone_rows = d.get("retired", []) if isinstance(d, dict) else []
    except (OSError, ValueError, AttributeError, TypeError):
        return {}, {}
    out, taken = {}, set()
    for x in sorted((x for x in rows if isinstance(x, dict) and type(x.get("n")) is int and x["n"] >= 1
                     and isinstance(x.get("file"), str) and x["file"]), key=lambda x: x["n"]):
        k = _photo_key(x["file"])
        if k in out or x["n"] in taken:
            continue
        out[k] = x["n"]
        taken.add(x["n"])
    retired = {}
    for x in sorted((x for x in gone_rows if isinstance(gone_rows, list) and isinstance(x, dict) and type(x.get("n")) is int and x["n"] >= 1
                     and isinstance(x.get("file"), str) and x["file"]), key=lambda x: x["n"]):
        k = _photo_key(x["file"])
        if k in out or k in retired or x["n"] in taken:
            continue
        retired[k] = x["n"]
        taken.add(x["n"])
    return out, retired


def number_photos(photos, before):
    by_key = {}
    for p in photos:
        by_key.setdefault(_photo_key(p.name), p)
    kept = [(n, by_key[k]) for k, n in before.items() if k in by_key]
    gone = sorted(n for k, n in before.items() if k not in by_key)
    nxt = max(before.values(), default=0) + 1
    seen = {k for k in before if k in by_key}
    new = [p for p in photos if _photo_key(p.name) not in seen]
    added = []
    for p in new:
        kept.append((nxt, p))
        added.append(nxt)
        nxt += 1
    kept.sort(key=lambda x: x[0])
    return kept, added, gone


BEFORE_UNREADABLE = "STOP: This post kit's photo list can't be read right now. Nothing was renumbered."


def cmd_sheet(a):
    if getattr(a, "before", None):
        state, d = record_file.look(Path(a.before).expanduser())
        if record_file.cant_read(state) or (state == "ok" and not isinstance(d.get("photos"), list)):
            say(BEFORE_UNREADABLE)
            sys.exit(2)
    photos = edited_photos(a.folder)
    wd = workdir(a.shoot, a.folder, a.kit)
    there_before, retired_before = list_before(getattr(a, "before", None))
    before = numbers_before(getattr(a, "before", None))
    numbered, added, gone_all = number_photos(photos, before)
    listing = []
    for n, p in numbered:
        w, h = capcut.photo_size(p)
        way = "tall" if h > w * 1.05 else "wide" if w > h * 1.05 else "square"
        listing.append({"n": n, "file": str(p), "w": w, "h": h, "way": way})
    out = {"folder": str(Path(a.folder)), "photos": listing}
    here = {_photo_key(p.name) for p in photos}
    out["retired"] = sorted(({"n": n, "file": k} for k, n in before.items() if k not in here), key=lambda x: x["n"])
    gone = sorted(n for k, n in there_before.items() if k not in here)
    back = sorted(n for k, n in retired_before.items() if k in here and n in {x[0] for x in numbered})
    if before:
        out["added"], out["gone"], out["back"] = added, gone, back
    (wd / "photos.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    sheets = []
    if not getattr(a, "no_sheets", False):
        try:
            sheets = make_sheets([p for _, p in numbered], wd, labels=[n for n, _ in numbered])
        except Exception as e:
            say(f"(could not draw the sheet: {e})")
    tall = sum(1 for x in listing if x["way"] == "tall")
    say(f"{len(photos)} edited photos ({tall} tall, {len(photos) - tall} wide or square).")
    if before:
        if added:
            say(f"New since the last list: {len(added)} photo{'s' if len(added) != 1 else ''}, numbered "
                + (f"{added[0]} to {added[-1]}" if len(added) > 1 else str(added[0])) + ". Every other photo keeps its number.")
        if gone:
            say(f"Gone since the last list: {len(gone)} photo{'s' if len(gone) != 1 else ''} (number{'s' if len(gone) != 1 else ''} "
                + ", ".join(str(n) for n in gone) + "); " + ("those numbers stay" if len(gone) != 1 else "that number stays") + " unused.")
        if back:
            say(f"Back since the last list: {len(back)} photo{'s' if len(back) != 1 else ''} (number{'s' if len(back) != 1 else ''} "
                + ", ".join(str(n) for n in back) + "), with the number" + ("s they" if len(back) != 1 else " it") + " had before.")
        if not added and not gone and not back:
            say("The same photos as the last list, with the same numbers.")
    for s in sheets:
        say(f"Sheet: {s}")
    note = _pictures_note() if sheets else None
    if note:
        say(note)
    say(f"List: {wd / 'photos.json'}")


def kit_numbers(kit, folder):
    if not kit:
        return None
    f = Path(kit).expanduser() / ".kit" / "sheet.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        rows = [x for x in d.get("photos", []) if isinstance(x, dict) and type(x.get("n")) is int and isinstance(x.get("file"), str)]
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    if rows and _pointing(kit):
        import kit_points
        return kit_points.with_files(Path(kit).expanduser(), rows)
    same = os.path.normcase
    if not rows or same(str(d.get("folder") or "")) != same(str(Path(folder))):
        return None
    if d.get("vault") is True:
        import vault
        return vault.with_files(Path(kit).expanduser(), rows)
    return [dict(x, file=str(Path(folder) / Path(x["file"]).name)) for x in rows]


def read_picks(a, n_clips=0):
    same = os.path.normcase
    kit_list = kit_numbers(getattr(a, "kit", None), a.folder)
    listing_file = work_of(a) / "photos.json"
    if kit_list is not None:
        listing = kit_list
    elif listing_file.is_file() and same(json.loads(listing_file.read_text(encoding="utf-8")).get("folder") or "") == same(str(Path(a.folder))):
        listing = json.loads(listing_file.read_text(encoding="utf-8"))["photos"]
    else:
        listing = [{"n": i, "file": str(p), "w": 0, "h": 0} for i, p in enumerate(edited_photos(a.folder), 1)]
    by_n = {x["n"]: x for x in listing}
    picks, hints, order = [], [], []
    for tok in re.split(r"[,\s]+", a.picks.strip()):
        if not tok:
            continue
        mc = re.fullmatch(r"[cC](\d+)", tok)
        if mc and n_clips:
            k = int(mc.group(1))
            if not 1 <= k <= n_clips:
                say(f"STOP: there is no clip {tok} in --clips (it holds {n_clips}: c1 to c{n_clips}).")
                sys.exit(2)
            order.append(("clip", k - 1))
            continue
        m = re.fullmatch(r"(\d+)([+-]?)", tok)
        if not m:
            say("STOP: --picks is the photo numbers in order, like 7,2,11,4 (a + or - after one is taken: the photographer's own Longer or Quicker, never yours)"
                + (", with the clips where they play: c1,7,2,c2,11,4" if n_clips else ""))
            sys.exit(2)
        order.append(("photo", len(picks)))
        picks.append(int(m.group(1)))
        hints.append(m.group(2) or None)
    bad = [n for n in picks if n not in by_n]
    if bad or not order:
        say(f"STOP: no photo numbered {', '.join(map(str, bad))} on the sheet." if bad else "STOP: no photos picked.")
        sys.exit(2)
    if n_clips:
        used = [k for kind, k in order if kind == "clip"]
        twice = sorted({k + 1 for k in used if used.count(k) > 1})
        unused = [k + 1 for k in range(n_clips) if k not in used]
        if twice:
            say(f"STOP: clip c{twice[0]} is in --picks more than once. Each clip plays once.")
            sys.exit(2)
        if unused:
            say(f"STOP: clip c{unused[0]} isn't in --picks. Put each clip where it plays, like c1,7,2,c2,11,4.")
            sys.exit(2)
    return by_n, picks, hints, order


def _strip_files(kit, rows):
    import arrange
    import kit_points
    out, none = [], []
    for x in rows:
        f = Path(x["file"])
        if not f.is_file():
            f = arrange.earlier_copy(kit, x, arrange.SIZES["s"]) or arrange.earlier_copy(kit, x, arrange.SIZES["l"])
        if f is None:
            none.append(x["n"])
        out.append(f)
    if none:
        say("STOP: " + (kit_points.check(kit, numbers=none, vnames=[])["words"] or "some of these photos can't be read right now."))
        sys.exit(2)
    return out


def cmd_strip(a):
    by_n, picks, _, _ = read_picks(a)
    wd = workdir(a.shoot, a.folder, a.kit)
    per_row = len(picks) if len(picks) <= 8 else (len(picks) + 1) // 2
    files = [by_n[n]["file"] for n in picks]
    if _pointing(a.kit):
        files = _strip_files(Path(a.kit).expanduser(), [by_n[n] for n in picks])
    out = make_sheets(files, wd, cell=260, per_row=per_row, labels=picks, name="strip")
    say(f"Strip: {out[0]}  (left to right, top row then bottom, the order the reel plays)")
    note = _pictures_note()
    if note:
        say(note)


CAPCUT_NOTE = ("CapCut's own songs come with CapCut's license: its regular songs are for personal, non-commercial "
               "posts, and its commercial songs are cleared for businesses only on CapCut and TikTok, not Instagram. "
               "Your call.")


def note_seen():
    try:
        import studio_file
        return bool(studio_file.load().get("capcut_music_noted"))
    except Exception:
        return False


def cmd_capcut_ok(a):
    import studio_file
    sf = studio_file.load()
    sf["capcut_music_noted"] = True
    try:
        studio_file.save(sf)
    except OSError as e:
        say("STOP: " + str(getattr(e, "words", None) or studio_file.OUR_WORDS["not_saved"]))
        sys.exit(2)
    say("Noted: they've seen the CapCut music license note.")


def cmd_songs(a):
    store = Path(a.store).expanduser() if a.store else capcut.default_store()
    cc = capcut.capcut_songs(store) if store.is_dir() else []
    if cc:
        say("Songs from CapCut's music, in your CapCut projects (newest first):")
        for i, x in enumerate(cc[:8], 1):
            secs = x["seconds"]
            say(f"  C{i}. {x['name']}  ({int(secs // 60)}:{int(secs % 60):02d})  in \"{x['project']}\""
                + ("" if x["present"] else "  (open that project in CapCut once so it downloads the song again)"))
        say("  License note: " + ("already shown and accepted." if note_seen() else "not shown yet. Say it before using one: " + CAPCUT_NOTE))
    home = Path.home()
    places = [Path(x).expanduser() for x in a.folders] + [this_computer.known_folder("Downloads"), this_computer.known_folder("Music"), this_computer.known_folder("Desktop")]
    found, seen = [], set()
    for top in places:
        if not top.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and not d.endswith((".app", ".photoslibrary"))
                           and d not in ("Music Library.musiclibrary", "node_modules")]
            if len(Path(dirpath).parts) - len(top.parts) > 3:
                dirnames[:] = []
            for fn in filenames:
                p = Path(dirpath) / fn
                if p.suffix.lower() in SONGS and not fn.startswith(".") and str(p) not in seen:
                    seen.add(str(p))
                    try:
                        found.append((p.stat().st_mtime, p))
                    except OSError:
                        pass
    if not found:
        if cc:
            return
        say("No song files found. Download the song you want (mp3 or m4a) and tell me, pick one in CapCut, "
            "or make the reel with no song.")
        sys.exit(7)
    found.sort(reverse=True)
    if cc:
        say("Song files on this computer:")
    for i, (mt, p) in enumerate(found[:12], 1):
        secs = capcut.song_length(p)
        say(f"{i:2}. {p.name}  ({int(secs // 60)}:{int(secs % 60):02d}, {time.strftime('%b %d', time.localtime(mt))})  {p.parent}")


FPS = 30


OWN_LEAST = 6


def own_lengths(items, cut_f, song_from, grid, end_f=None):
    T, half = list(grid.T), grid.half

    def at_beat(t):
        if t >= T[-1]:
            return len(T) - 1 + (t - T[-1]) / half
        if t <= T[0]:
            return (t - T[0]) / half
        i = bisect.bisect_right(T, t) - 1
        return i + (t - T[i]) / ((T[i + 1] - T[i]) or half)

    def time_of(x):
        if x >= len(T) - 1:
            return T[-1] + (x - (len(T) - 1)) * half
        if x <= 0:
            return T[0] + x * half
        i = int(x)
        return T[i] + (x - i) * (T[i + 1] - T[i])

    def moved(f, beats):
        if not beats:
            return f
        return int((time_of(at_beat(song_from + (f + 0.5) / FPS) + 2 * beats) - song_from) * FPS + 1e-6)
    out, beats, off = [0], 0, False
    for i, x in enumerate(items):
        s, natural = out[i], cut_f[i + 1] - cut_f[i]
        own = x.get("own") or {}
        clip = x["kind"] == "clip"
        most = int((float(x["length"]) - (float(own["s"]) if own.get("s") is not None else 0.0)) * FPS + 1e-6) if clip else None
        if own.get("d"):
            e, off = s + max(OWN_LEAST, int(round(float(own["d"]) * FPS))), True
        else:
            if off:
                beats, off = int(round((s - cut_f[i]) / FPS / grid.period)), False
            e = moved(cut_f[i + 1], beats)
            while e - s < max(OWN_LEAST, 0.7 * natural):
                beats += 1
                e = moved(cut_f[i + 1], beats)
        if clip and e - s > max(OWN_LEAST, most) and (own.get("d") or e - s > natural):
            e, off = s + max(OWN_LEAST, most), True
        out.append(e)
    if end_f is not None and out[-1] > end_f:
        if end_f - out[-2] < OWN_LEAST:
            return None
        out[-1] = end_f
    return out


def plan_reel(photos, song, feel="beat", song_start=None, fit=False, hints=None, variation=0, beat_file=None,
              song_length=None):
    vibe = timing.vibe_of(feel)
    if not vibe:
        return None, {"problem": f"STOP: no vibe called \"{feel}\". Pick one of: {', '.join(timing.VIBES)}."}
    hints = list(hints or [])
    items = []
    for k, p in enumerate(photos):
        kind = "clip" if p.get("kind") == "clip" else "photo"
        mark = (hints[k] if k < len(hints) else None) or p.get("mark") or ""
        items.append(dict(p, kind=kind, mark=mark if kind == "photo" else ""))
    if not items:
        return None, {"problem": "STOP: nothing to put in the reel yet."}
    if song:
        grid, why = timing.song_grid(song, beat_file)
        if grid is None:
            return None, {"problem": f"I couldn't find the beat in {Path(song).name}: {why}."}
        if song_length is None:
            song_length = capcut.song_length(song)
    else:
        grid = timing.even_grid(EVEN_BPM)
    got = timing.plan(items, grid, vibe, song_start, variation, song_length or 0.0)
    if not got["ok"]:
        return None, {"problem": got["stop"], "short_song": bool(got.get("short"))}
    holds, i0 = got["holds"], got["j0"]
    build = got.get("build") or {}
    n_build = int(build.get("n") or 0)
    left_out = 0
    if got.get("kept") is not None:
        left_out = got["left_out"]
        items = [items[k] for k in got["kept"]]
    beats = grid.T
    idx = [i0]
    for h in holds:
        idx.append(idx[-1] + h)
    times = got.get("times")
    if times:
        beats = times
        idx = list(range(len(times)))
        i0 = 0
    from_f = int(beats[i0] * FPS + 1e-6)
    if n_build:
        from_f = int(float(build.get("start") or 0.0) * FPS + 1e-6)
    song_from = from_f / FPS
    cut_f = [int((beats[i] - song_from) * FPS + 1e-6) for i in idx]
    if n_build:
        drop_f = cut_f[0]
        fl = int(build.get("flashes") or n_build)
        step = max(2, int(round(timing.BUILD_FLASH * FPS)))
        fl = max(0, min(fl, drop_f // step))
        marks = [k * step for k in range(fl)] + ([fl * step] if n_build > fl and fl * step < drop_f - 2 else [])
        n_build = len(marks)
        cut_f = marks + cut_f if n_build else cut_f
    cut_f[0] = 0
    if song and song_length and len(cut_f) > 1:
        end_f = int((float(song_length) - song_from) * FPS + 1e-6)
        end_f -= int(round(float(got.get("gave") or 0.0) * FPS))
        if end_f > cut_f[-1] and end_f - cut_f[-1] <= 3 * FPS:
            last = items[-1]
            if last["kind"] == "clip":
                room = min(float(last["seconds"]) + timing.CLIP_OVERSHOOT, float(last["length"]) - float(last["src"]))
                end_f = min(end_f, cut_f[-2] + int(room * FPS + 1e-6))
            cut_f[-1] = max(cut_f[-1], end_f)
    if got.get("last_alone") is not None and len(cut_f) == len(items) + 1:
        cut_f[-1] = timing.last_end(grid, cut_f[-2], cut_f[-1], got["last_alone"], song_from, FPS)
    natural_f = cut_f
    if any((x.get("own") or {}).get("d") for x in items) and len(cut_f) == len(items) + 1:
        end_f = int((float(song_length) - song_from) * FPS + 1e-6) if song and song_length else None
        cut_f = own_lengths(items, cut_f, song_from, grid, end_f)
        if cut_f is None:
            return None, {"problem": "STOP: Your reel is longer than your song now. Make something shorter, take something "
                                     "out, or use a longer song.", "short_song": True}
    out = []
    for x, a, b in zip(items, cut_f, cut_f[1:]):
        piece = {"path": x["path"], "w": x.get("w", 0), "h": x.get("h", 0), "start_f": a, "dur_f": b - a,
                 "start": round(a / FPS, 4), "dur": round((b - a) / FPS, 4), "fill": not fit}
        if x.get("frame") and x.get("kind") != "clip":
            piece["frame"] = x["frame"]
        if x["kind"] == "clip":
            length = float(x["length"])
            src = float(x["src"]) if (x.get("own") or {}).get("s") is None else float(x["own"]["s"])
            if piece["dur"] > length + 1e-6:
                over = piece["dur"] - length
                if over > timing.CLIP_OVERSHOOT + 1e-6:
                    which = x.get("label") or "a clip"
                    return None, {"problem": f"STOP: {which} ({Path(x['path']).name}) is only {length:.2f} seconds of "
                                             f"video, and nothing in a reel stays on screen for less than one beat "
                                             f"({piece['dur']:.2f} s here), even played a touch slower. Use a longer "
                                             f"video for it, or take it out."}
                piece["short_by"] = round(over, 3)
                src = 0.0
            elif src + piece["dur"] > length:
                src = max(0.0, length - piece["dur"] - 0.05)
            piece.update(clip=True, src=round(src, 3), length=length)
        out.append(piece)
    steps = [h // 2 if h % 2 == 0 else h / 2 for h in holds]
    if times:
        steps = [max(0.5, round(2 * (b - a) / grid.period) / 2) for a, b in zip(times, times[1:])]
    if n_build:
        steps = [round((cut_f[1] - cut_f[0]) / FPS / grid.period, 2)] * n_build + steps
    words, shortest, longest = timing.describe(items, steps, grid.period, vibe)
    early = [round((beats[i] - song_from) - f / FPS, 3) for i, f in zip(idx, natural_f[n_build:])]
    clips = [k + 1 for k, x in enumerate(items) if x["kind"] == "clip"]
    photo_no = 0
    wide, wide_at, wide_clips = [], [], []
    for at, x in enumerate(items, 1):
        is_wide = x.get("w", 0) > x.get("h", 0) * 1.05
        if x["kind"] == "photo":
            photo_no += 1
            if is_wide:
                wide.append(photo_no)
                wide_at.append(at)
        elif is_wide:
            wide_clips.append(at)
    facts = {"tempo": grid.tempo, "meter": grid.meter, "feel": vibe, "vibe": vibe, "feel_words": words,
             "shortest": shortest, "longest": longest, "beats": steps, "length": round(cut_f[-1] / FPS, 2),
             "song_from": round(song_from, 3) if song else None, "song_from_f": from_f if song else None,
             "cut_early_by": early, "beats_from": grid.beats_from, "wide": wide, "wide_at": wide_at,
             "wide_clips": wide_clips, "clips": clips,
             "photo_count": photo_no,
             "beats_line": ((f"Build-up: {fl if n_build else 0} quick flashes, then {n_build - fl} held to the drop, then " if n_build else "")
                            + timing.beats_line(items[n_build:], holds)),
             "hits_line": None if times else timing.hits_line(grid, i0, holds),
             "real_hits_line": timing.real_hits_times(grid, times) if times else timing.real_hits_line(grid, i0, holds),
             "kind_note": (f"I left out your last {'photo' if left_out == 1 else str(left_out) + ' photos'}: your song is "
                           f"{song_length or 0:.1f} seconds. A longer song, or fewer photos, fits them all.") if left_out
                          else timing.kind_note(items, vibe, song, song_length) if got["squeezed"] else None,
             "left_out": left_out,
             **({"clips_free": True} if got.get("clips_free") else {}),
             "own": sum(1 for x in items if (x.get("own") or {}).get("d")),
             "beat_times": [round(t - song_from, 3) for t in list(grid.T)[0::2] if -0.01 <= t - song_from <= cut_f[-1] / FPS + 12],
             "kept": got.get("kept")}
    return out, facts


def shoot_folder_name(night, shoot_id):
    try:
        from where import locate
        root, studio = locate(night)
        for x in json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]:
            if x["id"] == shoot_id and x.get("folder"):
                return Path(x["folder"]).name
    except (SystemExit, OSError, ValueError, KeyError):
        pass
    return None


def reel_name(a, photos):
    if a.name:
        return a.name
    if a.night and a.shoot_id:
        folder = shoot_folder_name(a.night, a.shoot_id)
        if folder:
            return f"{folder} reel"
    if a.shoot:
        try:
            import exif_read
            import studio_file
            naming = studio_file.load().get("naming", {})
            taken = sorted(t for t in ((exif_read.read(p["path"]) or {}).get("taken") for p in photos[:12]) if t)
            if naming.get("folder_pattern") and taken:
                return f"{studio_file.render(naming, a.shoot, taken[0])} reel"
        except Exception:
            pass
        return f"{a.shoot} reel"
    return f"{Path(a.folder).name} reel"


def read_clips(path):
    f = Path(path).expanduser()
    try:
        data = json.loads(f.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        say(f"STOP: I couldn't read the clips in {f.name} ({e}).")
        sys.exit(2)
    if isinstance(data, dict):
        data = data.get("clips")
    if not isinstance(data, list) or not data:
        say(f"STOP: {f.name} has no clips in it (a list of clips, each with path, src, seconds, w, h and length).")
        sys.exit(2)
    out = []
    for k, c in enumerate(data, 1):
        def num(key, *alt):
            for name in (key,) + alt:
                v = c.get(name) if isinstance(c, dict) else None
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
                    return float(v)
            return None
        src, secs, length = num("src", "start"), num("seconds"), num("length")
        p = c.get("path") if isinstance(c, dict) else None
        if not isinstance(p, str) or not p.strip() or src is None or secs is None or length is None:
            say(f"STOP: clip c{k} needs its video (path), where it starts (src), how long it is (seconds) and "
                f"how long the whole video is (length).")
            sys.exit(2)
        if src < 0 or secs <= 0 or length <= 0 or src + secs > length + 0.05:
            say(f"STOP: clip c{k} starts at {src:g} s and runs {secs:g} s, but its video is {length:g} s long, "
                f"so it would run past the end of its video.")
            sys.exit(2)
        w, h = num("w", "width"), num("h", "height")
        if not w or not h or w <= 0 or h <= 0:
            say(f"STOP: clip c{k} needs its video's size (w and h, in pixels), so it can fill the tall screen.")
            sys.exit(2)
        out.append({"kind": "clip", "path": str(Path(p).expanduser()), "src": src, "seconds": secs,
                    "w": int(w), "h": int(h), "length": length, "label": f"c{k}"})
    return out


def write_status(a, **what):
    if not getattr(a, "status", None):
        return
    f = Path(a.status).expanduser()
    tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
    try:
        old = json.loads(f.read_text(encoding="utf-8"))
        mine = {"for": old["for"]} if isinstance(old, dict) and isinstance(old.get("for"), str) else {}
    except (OSError, ValueError):
        mine = {}
    try:
        tmp.write_text(json.dumps(dict({"ok": False, "dry": bool(a.dry_run), "short_song": False, "project": None,
                                        "plan": None}, **mine, **what), indent=1), encoding="utf-8")
        this_computer.replace(tmp, f)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def pick_numbers(picks):
    out = []
    for tok in re.split(r"[,\s]+", (picks or "").strip()):
        m = re.fullmatch(r"(\d+)[+-]?", tok)
        if m:
            out.append(int(m.group(1)))
    return out


def _vault_use(a):
    if not a.kit or a.dry_run:
        return
    kit = Path(a.kit).expanduser()
    try:
        d = json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, AttributeError, TypeError):
        return
    if not isinstance(d, dict) or d.get("vault") is not True:
        return
    numbers = pick_numbers(a.picks)
    if not numbers:
        return
    import vault
    got = vault.use(kit, numbers)
    if not got["ok"]:
        say("STOP: " + got["words"])
        sys.exit(2)


def _points_use(a, clips):
    if a.dry_run or not _pointing(a.kit):
        return
    import kit_points
    kit = Path(a.kit).expanduser()
    used = {os.path.normcase(str(c.get("path") or "")) for c in clips}
    names = [v["name"] for v in kit_points.videos(kit, None) if os.path.normcase(str(v["path"])) in used]
    got = kit_points.check(kit, numbers=pick_numbers(a.picks), vnames=names)
    if not got["ok"]:
        say("STOP: " + got["words"])
        sys.exit(2)


def cmd_make(a):
    _vault_use(a)
    clips = read_clips(a.clips) if a.clips else []
    _points_use(a, clips)
    by_n, picks, hints, order = read_picks(a, len(clips))
    frames = {}
    if getattr(a, "frames", None):
        try:
            frames = json.loads(Path(a.frames).read_text(encoding="utf-8")) or {}
        except (OSError, ValueError):
            frames = {}
    photos = []
    for n in picks:
        x = by_n[n]
        w, h = (x["w"], x["h"]) if x.get("w") else capcut.photo_size(x["file"])
        photos.append(dict({"path": x["file"], "w": w, "h": h}, **({"frame": frames[str(n)]} if isinstance(frames.get(str(n)), dict) else {})))
    if clips:
        pieces_in = [dict(photos[k], kind="photo", mark=hints[k] or "") if kind == "photo" else dict(clips[k])
                     for kind, k in order]
        piece_hints = [hints[k] if kind == "photo" else None for kind, k in order]
    else:
        pieces_in, piece_hints = photos, hints
    if getattr(a, "lens", None):
        try:
            lens = json.loads(Path(a.lens).read_text(encoding="utf-8")) or {}
        except (OSError, ValueError):
            lens = {}
        for at, (kind, k) in enumerate(order):
            own = lens.get(("p:%d" % picks[k]) if kind == "photo" else ("c:%d" % (k + 1)))
            if isinstance(own, dict):
                pieces_in[at] = dict(pieces_in[at], own=own)
                if kind == "clip" and own.get("s") is not None:
                    pieces_in[at]["src"] = float(own["s"])
                if kind == "clip" and own.get("b") and not own.get("d"):
                    pieces_in[at]["keep"] = float(own["b"])
    picked = None
    if a.capcut_song:
        store = Path(a.store).expanduser() if a.store else capcut.default_store()
        want = a.capcut_song.strip().lower()
        cc = capcut.capcut_songs(store)
        picked = (next((x for x in cc if x["name"].lower() == want or x["material"].get("music_id") == want), None)
                  or next((x for x in cc if want in x["name"].lower()), None))
        if not picked:
            say(f"STOP: no song called \"{a.capcut_song}\" in your CapCut projects. "
                f"Add it to a project in CapCut, {QUIT} CapCut, and try again.")
            sys.exit(2)
        if not picked["present"]:
            say(f"STOP: CapCut doesn't have \"{picked['name']}\" downloaded right now. Open \"{picked['project']}\" "
                f"in CapCut once so it downloads the song again, {QUIT} CapCut, and try again.")
            sys.exit(2)
        song = picked["path"]
    else:
        song = None if (a.song or "none").lower() in ("none", "no", "") else str(Path(a.song).expanduser())
    if song and not Path(song).is_file():
        say(f"STOP: no song at {song}")
        sys.exit(2)
    beat_file = None
    if picked and picked.get("beats"):
        bp = (picked["beats"].get("ai_beats") or {}).get("beats_path")
        beat_file = bp if bp and Path(bp).is_file() else None
    if beat_file is None and song and a.beats:
        beat_file = a.beats if Path(a.beats).is_file() else None
    pieces, facts = plan_reel(pieces_in, song, a.pace, a.song_start, a.fit, piece_hints, a.variation, beat_file,
                              song_length=(picked["seconds"] if picked else None))
    if pieces is None:
        write_status(a, short_song=bool(facts.get("short_song")))
        say(facts["problem"])
        sys.exit(2)
    name = reel_name(a, photos)
    plan = {"name": name, "photos": pieces,
            "song": ({"path": song, "from": facts["song_from"], "from_f": facts["song_from_f"], "fade_out": 0.5,
                      "length": (picked["seconds"] if picked else capcut.song_length(song)),
                      "name": picked["name"] if picked else Path(song).name,
                      "capcut_material": picked["material"] if picked else None,
                      "capcut_beats": picked["beats"] if picked else None} if song else None),
            "hook": ({"text": a.hook, "dur": facts["length"], "dur_f": pieces[-1]["start_f"] + pieces[-1]["dur_f"]} if a.hook_whole
                     else {"text": a.hook, "dur": pieces[0]["dur"], "dur_f": pieces[0]["dur_f"]}) if a.hook else None}
    if plan["hook"] and a.hook_look:
        try:
            look = json.loads(a.hook_look)
        except ValueError:
            look = None
        if isinstance(look, dict):
            plan["hook"]["look"] = {k: look[k] for k in ("font", "style", "x", "y", "size") if k in look}
    wd = work_of(a)
    (wd / "reel.json").write_text(json.dumps({"plan": plan, "facts": facts}, indent=1), encoding="utf-8")
    plan_facts = {"clips": len(facts["clips"]), "photos": facts["photo_count"], "length": facts["length"],
                  "tempo": facts["tempo"], "song": bool(song), "song_from": facts["song_from"], "own": facts["own"], "beats": facts["beat_times"],
                  **({"clips_free": True} if facts.get("clips_free") else {})}
    shown = [order[k] for k in facts["kept"]] if facts["kept"] is not None else order
    if getattr(a, "texts", None):
        try:
            tx = json.loads(Path(a.texts).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            tx = None
        if isinstance(tx, dict) and isinstance(tx.get("lines"), list) and tx["lines"]:
            keys = [("p:%d" % picks[k]) if kind == "photo" else ("c:%d" % (k + 1)) for kind, k in shown]
            out = []

            def held(v, d):
                try:
                    v = d if isinstance(v, bool) else float(v)
                except (TypeError, ValueError):
                    return d
                return v if v == v and v not in (float("inf"), float("-inf")) else d
            for ln in tx["lines"]:
                if not isinstance(ln, dict) or not isinstance(ln.get("from"), str) or ln["from"] not in keys:
                    continue
                i = keys.index(ln["from"])
                j = keys.index(ln["to"]) if isinstance(ln.get("to"), str) and ln["to"] in keys else i
                i, j = min(i, j), max(i, j)
                if i >= len(pieces):
                    continue
                j = min(j, len(pieces) - 1)
                a_f = pieces[i]["start_f"]
                b_f = pieces[j]["start_f"] + pieces[j]["dur_f"]
                row = ln.get("r")
                out.append({"text": str(ln.get("t") or "").strip(), "start_f": a_f, "dur_f": b_f - a_f,
                            "row": row if type(row) is int and 0 <= row < 100 else 0})
            if out:
                plan["texts"] = [x for x in out if x["text"]]
                plan["text_pos"] = {"x": held(tx.get("x", 0.5), 0.5), "y": held(tx.get("y", 0.16), 0.16)}
                plan["text_size"] = held(tx.get("size", 1.0), 1.0)
                plan["text_font"] = tx.get("font") if isinstance(tx.get("font"), str) and tx.get("font") else "clean"
                (wd / "reel.json").write_text(json.dumps({"plan": plan, "facts": facts}, indent=1), encoding="utf-8")
    status_pieces = [dict({"kind": "photo", "n": picks[k]} if kind == "photo" else {"kind": "clip", "c": k + 1, "src": p["src"]},
                          start=p["start"], dur=p["dur"], fill=bool(p.get("fill", True)), **({"frame": p["frame"]} if p.get("frame") else {}))
                     for (kind, k), p in zip(shown, pieces)]
    status_song = ({"from": facts["song_from"], "length": plan["song"]["length"]} if song else None)
    when = ""
    if song:
        f = facts["song_from"]
        if f < 1:
            when = ", starting the song at the top"
        elif f < 60:
            when = f", starting the song {f:.0f} seconds in"
        else:
            when = f", starting the song at {int(f // 60)}:{int(f % 60):02d}"
    span = (f"{facts['shortest']:.1f} to {facts['longest']:.1f} seconds a photo"
            if facts["shortest"] != facts["longest"] else f"{facts['shortest']:.1f} seconds a photo")
    n_cl, n_ph = len(facts["clips"]), facts["photo_count"]
    what = (f"{n_cl} clip{'s' if n_cl != 1 else ''} and " if n_cl else "") + f"{n_ph} photo{'s' if n_ph != 1 else ''}"
    if song:
        say(f"Plan: {what}, {facts['length']:.1f} seconds, {facts['feel_words']} ({span}), {'every cut' if not facts['own'] else 'the cuts'} "
            f"on the beat{'' if not facts['own'] else ', except the lengths set by hand,'} at about {facts['tempo']:.0f} beats a minute{when}.")
    elif n_cl:
        say(f"Plan: {what}, {facts['length']:.1f} seconds, {facts['feel_words']} ({span}), no song: the cuts "
            f"follow an even {EVEN_BPM:.0f} beats a minute and the footage keeps its own sound.")
    else:
        say(f"Plan: {what}, {facts['length']:.1f} seconds, {facts['feel_words']} ({span}), "
            f"no song (add one in CapCut or Instagram).")
    if facts["kind_note"]:
        say(facts["kind_note"])
    for k, p in enumerate(pieces, 1):
        if p.get("clip"):
            say(f"  {k}. clip from {Path(p['path']).name} at {p['src']:.1f} s, {p['dur']:.1f} s long"
                + (f" (the whole video, {p['length']:.2f} s: it plays a touch slower to fill the beat)" if p.get("short_by") else ""))
    if facts["wide"] and not a.fit:
        if n_cl:
            say(f"Wide photos zoomed to fill the screen, by their place in the reel: "
                f"{', '.join(map(str, facts['wide_at']))} (slide them in CapCut if a face is cut off).")
        else:
            say(f"Wide photos zoomed to fill the screen: {', '.join(map(str, facts['wide']))} (slide them in CapCut if a face is cut off).")
    for k in ([] if a.fit else facts["wide_clips"]):
        say(f"The clip at {k} in the reel ({Path(pieces[k - 1]['path']).name}) is wide, so it's zoomed to fill the tall screen and loses its sides "
            f"(slide it in CapCut if anything important is cut off).")
    if a.dry_run:
        if facts["real_hits_line"]:
            say(facts["real_hits_line"])
        if facts["hits_line"]:
            say(facts["hits_line"])
        say(facts["beats_line"])
        say(f"Dry run: nothing written. The plan is in {wd / 'reel.json'}")
        write_status(a, ok=True, plan=plan_facts, pieces=status_pieces, song=status_song, variation=int(a.variation or 0))
        return
    store = Path(a.store).expanduser() if a.store else capcut.default_store()
    dest, draft = capcut.write(plan, store, a.ignore_open)
    if capcut.write.left_to_capcut:
        say(f"Made \"{dest.name}\" in CapCut. CapCut is open, so it will show up in your projects by itself in a "
            f"moment; if it isn't there, {QUIT} and reopen CapCut.")
    elif capcut.write.listed:
        say(f"Made \"{dest.name}\" in CapCut. Open CapCut and it's at the top of your projects.")
    else:
        say(f"Made \"{dest.name}\" in CapCut.")
    if capcut.write.note:
        say(capcut.write.note)
    if capcut.write.waiting:
        say(capcut.WAITING_HINT)
    write_status(a, ok=True, project=dest.name, plan=plan_facts, pieces=status_pieces, song=status_song,
                 variation=int(a.variation or 0), listed=bool(capcut.write.listed),
                 left_to_capcut=bool(capcut.write.left_to_capcut), waiting=bool(capcut.write.waiting))
    rec = json.loads((wd / "reel.json").read_text(encoding="utf-8"))
    rec["capcut_project"] = str(dest)
    (wd / "reel.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    try:
        pq = HERE.parent.parent / "studio-manager" / "scripts" / "posting_queue.py"
        if pq.exists() and a.shoot:
            subprocess.run([sys.executable, str(pq), "made", f"{a.shoot} reel", "--where", dest.name],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=20)
    except Exception:
        pass


def cmd_sound(a):
    src = Path(a.video).expanduser()
    if not src.is_file():
        say(f"STOP: no file at {src}")
        sys.exit(2)
    d = workdir(a.shoot, a.shoot)
    out = d / f"{src.stem} sound.m4a"
    n = 2
    while out.exists():
        out = d / f"{src.stem} sound {n}.m4a"
        n += 1
    out, how = sound.extract_audio(src, out)
    if not out:
        say("STOP: " + how)
        sys.exit(2)
    secs = capcut.song_length(str(out)) or 0
    say(f"Sound: {out}")
    say(f"{secs:.0f} seconds, pulled from \"{src.name}\". The recording is where it was, unchanged.")
    say("Use it with: reel.py make --song \"" + str(out) + "\" ...   (the script puts its own copy inside the CapCut project)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet")
    s.add_argument("--folder", required=True)
    s.add_argument("--shoot")
    t = sub.add_parser("strip")
    t.add_argument("--folder", required=True)
    t.add_argument("--picks", required=True)
    t.add_argument("--shoot")
    g = sub.add_parser("songs")
    g.add_argument("folders", nargs="*")
    g.add_argument("--store")
    sub.add_parser("capcut-ok", help="they read the CapCut music note and chose to go ahead")
    sd = sub.add_parser("sound", help="pull the sound out of a video or screen recording, to use as the song")
    sd.add_argument("--from", dest="video", required=True)
    sd.add_argument("--shoot", required=True)
    m = sub.add_parser("make")
    m.add_argument("--folder", required=True)
    m.add_argument("--picks", required=True)
    m.add_argument("--song", help="a song file, or none")
    m.add_argument("--capcut-song", help="the name of a song from CapCut's music, used in one of their CapCut projects")
    m.add_argument("--shoot")
    m.add_argument("--night", help="the backup the shoot came from, so the reel is named exactly like its folder")
    m.add_argument("--shoot-id", help="the shoot's id in that backup (s1, s2...)")
    m.add_argument("--name")
    m.add_argument("--hook")
    m.add_argument("--hook-whole", action="store_true", help="the words stay on the whole reel (B-roll's words on screen), not only the first piece")
    m.add_argument("--hook-look", help="how those words look on the page, as JSON: font, style, x, y, size (without it, CapCut's plain text in the middle)")
    m.add_argument("--texts", help="the reel's text on screen (the reel page's texts.json): each line on the photos or clips it sits on")
    m.add_argument("--clips", help="a JSON file of video clips (path, src, seconds, w, h, length), placed in --picks as c1, c2...")
    m.add_argument("--pace", "--vibe", dest="pace", choices=list(timing.VIBES) + list(timing.OLD_NAMES), default=timing.DEFAULT_PACE,
                   help="beat (On every beat), mixed (A little of everything), calm, build; "
                        "the old names still work: fast is beat, steady is calm")
    m.add_argument("--variation", type=int, default=0, help="another mix of the same picks and vibe (the page counts the reels already made)")
    m.add_argument("--song-start", type=float)
    m.add_argument("--fit", action="store_true", help="show whole wide photos with bars instead of filling the screen")
    m.add_argument("--dry-run", action="store_true")
    m.add_argument("--store")
    m.add_argument("--ignore-open", action="store_true")
    m.add_argument("--kit", help="the post kit this reel is for: its working files go in the kit's hidden .kit/reels")
    m.add_argument("--status", help="write what happened here as a small JSON, for the reel page")
    m.add_argument("--lens", help="a JSON file {\"p:12\" or \"c:1\": {d: seconds on screen, s: where in the video it starts}}: the lengths they set by hand")
    m.add_argument("--frames", help="a JSON file {photo number: {x, y, zoom}}: where each photo sits in the tall frame")
    m.add_argument("--beats", help="a beat list to cut this song on (times in the song file given), from the reel page or timing_fix.py")
    m.add_argument("--work", help="a working folder of this run's own (the reel page's preview), in place of the kit's .kit/reels")
    s.add_argument("--kit", help="the post kit these photos are for: the sheet and photos.json go in its .kit/reels")
    s.add_argument("--before", help="the numbered list from last time (a kit's .kit/sheet.json): every photo on it keeps "
                                    "its number, new ones take the next, a photo gone keeps its number unused")
    s.add_argument("--no-sheets", action="store_true", help="the numbered list only, no contact sheet drawn (the reel page's own re-list)")
    t.add_argument("--kit")
    a = ap.parse_args()
    {"sheet": cmd_sheet, "strip": cmd_strip, "songs": cmd_songs, "make": cmd_make,
     "capcut-ok": cmd_capcut_ok, "sound": cmd_sound}[a.cmd](a)


if __name__ == "__main__":
    main()
