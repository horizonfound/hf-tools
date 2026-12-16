#!/usr/bin/env python3
"""Round 16 (Nicole, Dec 4, "Yes, build it"): looking closer before a carousel is picked or designed, and checking
every slide before a design is saved. Three tools, run through ideas.py (closer, twins, proof):

  closer  Every photo of a kit at a bigger size, 12 to a sheet (the kit's own sheets have 48), numbered as the kit,
          into <kit>/.kit/closer/closer-1.png ... On a Mac the Mac's own Vision looks at the biggest face in each
          photo (peek_sheets.py's face check, the same numbers) and its words are on the sheet beside the number:
          "eyes open", "eyes closed or half" (Vision can't tell eyes closed on purpose from an in-between blink:
          on Naya, Dec 4, both measured 0.11 to 0.17, so this only says where to look), "looking away". Likely
          twins are marked on the sheet too ("TWIN 12").
  twins   Likely identical pairs in a kit, free: a small picture fingerprint of each photo (a difference hash, made
          from a 64 px grey copy, plain Python; on a Mac the copy is the Mac's own sips, on a PC Pillow, as every
          small picture here). Two photos of the same shape whose fingerprints differ in at most TWIN_MOST of 128
          places "look identical". A black and white copy of a colour photo is found too, and said.
  proof   A design's slides drawn as people will swipe them, from the real designer math (design_state's frames,
          each photo covering its frame at its ox, oy and zoom, design_js_model.layoutImg), into the scratch folder
          or <kit>/.kit/closer/proof-*.png, a few slides to a page with a gap between slides so a person cut at a
          seam shows. Words and logos are not drawn (the photos are what is checked).

What is worked out once per photo (its fingerprint, black and white or not, the face words) is kept in
<kit>/.kit/closer/look.json, keyed by the photo's name, size and time: a photo exported again is looked at again.
Nothing here changes, moves or renames a photo; the photos are only read."""

import itertools
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pictures  # noqa: E402
import sheet  # noqa: E402

PER_SHEET, COLS, CELL, LABEL, PAD = 12, 4, 480, 30, 10
TWIN_MOST = 12              # of 128: Naya (Dec 4) twins measured 0 to 9, the closest pair that isn't one 25
BW_MOST = 6                 # average colour spread (0 to 255) at or under which a photo is black and white
SAVE_EVERY, FACES_AT_ONCE = 25, 40      # ours (v39 fix): what is worked out is kept as it goes, so a run cut off carries on
LOOK_V = 2                  # 2: the eye words changed (Dec 4)
CORAL, GREY, RED, AMBER, GREEN = (240, 127, 90), (160, 160, 160), (235, 90, 80), (235, 190, 90), (150, 200, 150)


def say(msg):
    print(msg, flush=True)


def closer_dir(kit):
    return Path(kit) / ".kit" / "closer"


def _rows(kit):
    import arrange
    import kit as kit_mod
    rec = kit_mod.load_rec(kit)
    out = []
    for r in arrange.sheet_rows(kit):
        p = arrange.photo_path(kit, rec, r)
        if p is None:
            # ours (kit points): a post kit that points at its photos keeps its own small copies: with the drive
            # unplugged they are what is looked at (None for every other kit's photo, left out as before)
            import photo_words
            p = photo_words.pointed_copy(kit, r)
        if p is not None:
            out.append((r["n"], p, r))
    return out


def out_of_reach(kit, numbers=None):
    """ours (kit points): the photos a post kit points at that can't be looked at right now, not even from a small copy
    of the kit's own: ([their numbers here], True when plugging a drive in (or a download, or a moment) brings them
    back, the plain words). ([], False, "") for every other kit, and when every photo can be looked at. Checks only."""
    import arrange
    import kit_points
    import photo_words
    have = {n for n, _p, _r in _rows(kit)}
    out, by = [], {}
    for r in arrange.sheet_rows(kit):
        if r["n"] in have or (numbers is not None and r["n"] not in numbers):
            continue
        got = photo_words.pointed(kit, r)
        if got is not None:
            out.append(r["n"])
            by.setdefault(str(got[0]), (got[0], []))[1].append(got[1]["n"])
    words, wait = [], False
    for home, ns in by.values():
        g = kit_points.check(home, numbers=ns, vnames=[], ask_cloud=False)
        if not g["ok"]:
            words.append(g["words"])
            wait = wait or g["state"] == "unreadable" or any(x["state"] in ("away", "cloud") for x in g["stuck"])
        else:
            wait = True                     # it can be reached after all: the next look finds it
    return out, wait, " ".join(words)


def _key(p, kit=None, row=None):
    if row is not None:
        import photo_words
        got = photo_words.pointed(kit, row)
        if got is not None and got[2]:
            return got[2]                   # ours (kit points): the same with the drive in, out or back, so nothing is looked at twice
    st = p.stat()
    return f"{p.name}|{st.st_size}|{st.st_mtime_ns}"


def _quick(kit, row, p):
    """ours (v39 fix): the kit's own 1600 px copy of a photo when it is made already (many times quicker to read than a
    full export), else the photo itself."""
    try:
        import arrange
        c = arrange.preview_file(kit, row, arrange.SIZES["l"], p)
        return c if c.is_file() else p
    except Exception:  # noqa: BLE001
        return p


def _read_look(kit):
    try:
        d = json.loads((closer_dir(kit) / "look.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d.get("v") == LOOK_V and isinstance(d.get("photos"), dict) else {"v": LOOK_V, "photos": {}}
    except (OSError, ValueError):
        return {"v": LOOK_V, "photos": {}}


def _write_look(kit, d):
    f = closer_dir(kit) / "look.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".look.json.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
    import this_computer
    this_computer.replace(tmp, f)


# ---------- the fingerprint ----------

def _cells(w, h, g, cw, ch):
    out = []
    for j in range(ch):
        y0, y1 = j * h // ch, max(j * h // ch + 1, (j + 1) * h // ch)
        row = []
        for i in range(cw):
            x0, x1 = i * w // cw, max(i * w // cw + 1, (i + 1) * w // cw)
            row.append(sum(g[y][x] for y in range(y0, y1) for x in range(x0, x1)) / ((y1 - y0) * (x1 - x0)))
        out.append(row)
    return out


def fingerprint(src):
    """(128-bit difference hash as hex, black and white?, wide?) of one photo, from a 64 px copy; None if unreadable."""
    t = pictures.thumb_rows(src, 64)
    if not t:
        return None
    w, h, rows = t
    grey, spread = [], 0
    for y in range(h):
        r = rows[y]
        line = []
        for x in range(w):
            R, G, B = r[3 * x], r[3 * x + 1], r[3 * x + 2]
            line.append((R * 299 + G * 587 + B * 114) / 1000)
            spread += abs(R - G) + abs(G - B)
        grey.append(line)
    a, b = _cells(w, h, grey, 9, 8), _cells(w, h, grey, 8, 9)
    bits = [a[j][i] > a[j][i + 1] for j in range(8) for i in range(8)] + [b[j][i] > b[j + 1][i] for j in range(8) for i in range(8)]
    return format(int("".join("1" if x else "0" for x in bits), 2), "032x"), spread / (2 * w * h) <= BW_MOST, w > h


def _known(kit, rows, faces=False):
    """{n: {"hash", "bw", "wide", "eyes"?}} for every photo, worked out where not kept yet (and kept)."""
    look = _read_look(kit)
    got, changed = {}, 0
    want_faces = []

    def keep():
        look["at"] = datetime.now().isoformat(timespec="seconds")
        _write_look(kit, look)
    for n, p, row in rows:
        k = _key(p, kit, row)
        e = look["photos"].get(str(n))
        if not (isinstance(e, dict) and e.get("key") == k and e.get("hash")):
            fp = fingerprint(_quick(kit, row, p))
            if fp is None:
                continue
            e = {"key": k, "hash": fp[0], "bw": fp[1], "wide": fp[2]}
            look["photos"][str(n)] = e
            changed += 1
            if changed % SAVE_EVERY == 0:
                keep()
        got[n] = e
        if faces and "eyes" not in e:
            want_faces.append((n, _quick(kit, row, p)))
    if changed:
        keep()
    for s in range(0, len(want_faces), FACES_AT_ONCE):
        some = want_faces[s:s + FACES_AT_ONCE]
        words = _face_words([p for _, p in some], closer_dir(kit))
        if words is None:
            break                                # this computer can't ask (a PC, or Vision failing)
        for (n, _), w in zip(some, words):
            look["photos"][str(n)]["eyes"] = w
        keep()
    return got


def twins(kit, rows=None, known=None):
    """[(a, b, distance, words)] of likely identical pairs, closest first."""
    rows = rows if rows is not None else _rows(kit)
    known = known if known is not None else _known(kit, rows)
    out = []
    for a, b in itertools.combinations(sorted(known), 2):
        ea, eb = known[a], known[b]
        if ea["wide"] != eb["wide"]:
            continue
        d = bin(int(ea["hash"], 16) ^ int(eb["hash"], 16)).count("1")
        if d <= TWIN_MOST:
            words = f"{a} and {b} look identical"
            if ea["bw"] != eb["bw"]:
                bw, col = (a, b) if ea["bw"] else (b, a)
                words = f"{bw} is the black and white of {col}"
            out.append((a, b, d, words))
    return sorted(out, key=lambda x: (x[2], x[0]))


# ---------- the Mac's face check, on small copies ----------

def _face_words(paths, work):
    """Words for the biggest face in each photo (a Mac), or None when this computer can't ask. The check looks at a
    700 px copy made for it (deleted afterwards), never the photo itself."""
    try:
        import this_computer
        if not this_computer.MAC:
            return None
        import peek_sheets
    except Exception:  # noqa: BLE001
        return None
    tmp = work / ".faces"
    tmp.mkdir(parents=True, exist_ok=True)
    copies = []
    try:
        for i, p in enumerate(paths):
            c = tmp / f"{i:04d}.jpg"
            copies.append(c if pictures.make_jpeg(p, c, 700) else None)
        ok = [c for c in copies if c is not None]
        raw = peek_sheets.look_at_faces(ok) if ok else []
        if raw is None:
            return None
        by = dict(zip(ok, raw))
        out = []
        for c in copies:
            m = peek_sheets.measure(by.get(c)) if c is not None else None
            out.append(_eyes(m, peek_sheets))
        return out
    finally:
        for c in copies:
            if c is not None:
                try:
                    c.unlink()
                except OSError:
                    pass
        try:
            tmp.rmdir()
        except OSError:
            pass


def _eyes(m, ps):
    if m is None or m["face"] < ps.SMALL_FACE:
        return ""
    if m.get("yaw") is not None and abs(m["yaw"]) > ps.TURNED_TOO_FAR:
        return "looking away"
    e = m.get("eyes")
    if e is None:
        return ""
    return "eyes closed or half" if e < ps.EYES_SHUT else "eyes open"


# ---------- the closer sheets ----------

def closer(kit):
    """Draw the closer sheets for a kit. (code, lines to say)."""
    ok, why = pictures.ready()
    if not ok:
        return 1, [f"STOP: {why}"]
    rows = _rows(kit)
    away, wait, words = out_of_reach(kit)
    if away and (wait or not rows):
        # ours (kit points): never a look at part of a shoot that reads as all of it: stopped before the last look's
        # sheets are cleared
        return 1, [f"STOP: {words or 'Try again in a moment.'} ({len(away)} of this shoot's photos can't be looked at until then, so no sheet was drawn"
                   " and nothing was changed.)"]
    if not rows:
        return 1, ["STOP: this kit's photos aren't numbered yet (kit.py sheet first)."]
    known = _known(kit, rows, faces=True)
    pairs = twins(kit, rows, known)
    twin_of = {}
    for a, b, _, _ in pairs:
        twin_of.setdefault(a, []).append(b)
        twin_of.setdefault(b, []).append(a)
    out_dir = closer_dir(kit)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("closer-*.png"):
        try:
            old.unlink()                                  # our own drawings of the last look, never a photo
        except OSError:
            pass
    tmp = out_dir / ".thumb.bmp"
    pages = []
    try:
        for s in range(0, len(rows), PER_SHEET):
            chunk = rows[s:s + PER_SHEET]
            nrows = (len(chunk) + COLS - 1) // COLS
            W = COLS * (CELL + PAD) + PAD
            H = nrows * (CELL + LABEL + PAD) + PAD
            cv = sheet.Canvas(W, H, bg=(30, 30, 30))
            for i, (n, p, row) in enumerate(chunk):
                x = PAD + (i % COLS) * (CELL + PAD)
                y = PAD + (i // COLS) * (CELL + LABEL + PAD)
                cv.rect(x, y, CELL, LABEL, (20, 20, 20))
                cv.text(x + 6, y + 5, str(n), scale=3, color=CORAL)
                e = known.get(n) or {}
                bits = []
                if e.get("eyes"):
                    bits.append((e["eyes"], GREEN if e["eyes"] == "eyes open" else AMBER))
                if n in twin_of:
                    bits.append(("TWIN " + " ".join(str(t) for t in twin_of[n]), RED))
                if e.get("bw"):
                    bits.append(("BW", GREY))
                tx = x + 6 + len(str(n)) * 18 + 14
                for words, color in bits:
                    if tx + len(words) * 12 > x + CELL:
                        break
                    cv.text(tx, y + 8, words, scale=2, color=color)
                    tx += len(words) * 12 + 14
                t = pictures.thumb_rows(_quick(kit, row, p), CELL, tmp)
                if t:
                    w, h, rws = t
                    cv.paste(x + (CELL - w) // 2, y + LABEL + (CELL - h) // 2, w, h, rws)
            page = out_dir / f"closer-{s // PER_SHEET + 1}.png"
            sheet.write_png(page, W, H, cv.rows)
            pages.append(page)
    finally:
        if tmp.exists():
            tmp.unlink()
    lines = [f"{len(rows)} photos, {PER_SHEET} to a sheet, numbered as the kit:"] + [f"Sheet: {p}" for p in pages]
    if not any((known.get(n) or {}).get("eyes") for n, _, _ in rows):
        lines.append("(No face check on this computer: the look is all there is.)")
    if away:                                              # ours (kit points)
        lines.append(f"NOT ON THESE SHEETS: photo{'s' if len(away) != 1 else ''} {', '.join(str(n) for n in away)}. {words}")
    lines += twin_lines(pairs)
    return 0, lines


def twin_lines(pairs):
    if not pairs:
        return ["TWINS: none found (no two photos look identical)."]
    return (["TWINS (likely identical: the same pose and expression a moment apart; only the best of each goes in, "
             "never both. Look to be sure):"] + [f"  {w}" for _, _, _, w in pairs])


# ---------- the proof ----------

def design_strip(kit, kind, state, scale=None, missed=None):
    """v41: a designer state's slides drawn side by side, as people swipe them: (the canvas, one slide's width and
    height, how many slides). What proof() and the ideas cards both draw from.
    ours (v41 fix) missed: a list that is given every photo number this could not draw (not on the sheet, or its
    file can't be read right now), so a caller that keeps the drawing can tell a whole one from one with holes."""
    import design
    K = design.KINDS[design.STORIES if kind == "stories" else design.CAROUSEL]
    SW, SH = K["w"], K["h"]
    s = scale or (0.4 if kind != "stories" else 0.28)
    sw, sh = int(SW * s), int(SH * s)
    n_sl = int(state["slides"])
    bg = state.get("bg") or "#ffffff"
    bgc = tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(bg, str) and len(bg) == 7 and bg.startswith("#") else (255, 255, 255)
    strip = sheet.Canvas(n_sl * sw, sh, bg=bgc)
    paths = {n: (p, r) for n, p, r in _rows(kit)}
    # (Nicole, Dec 15: Naya's carousels lost their first photo) the page draws several ideas' cards at once, each in
    # its own thread: one shared scratch file let them overwrite and delete each other's photo, so each gets its own
    import threading
    tmp = closer_dir(kit) / f".proof-{os.getpid()}-{threading.get_ident()}.bmp"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    _sweep_scratch(tmp.parent, PROOF_SCRATCH)           # ours (v42): one left by a drawing that was cut off
    try:
        for b in state["blocks"]:
            if b.get("type") == "text" or b.get("n") is None or b.get("logo"):
                continue
            if missed is not None:
                missed.append(b["n"])            # taken off again below, once it is really drawn
            if b["n"] not in paths:
                continue
            p, row = paths[b["n"]]
            pw, ph = row.get("w") or 0, row.get("h") or 0
            if not (pw > 0 and ph > 0):
                size = pictures.size_of(p)
                if not size:
                    continue
                pw, ph = size
            zoom = b.get("zoom") if (b.get("zoom") or 0) >= 1 else 1
            ox = b.get("ox", 0.5) if isinstance(b.get("ox"), (int, float)) else 0.5
            oy = b.get("oy", 0.5) if isinstance(b.get("oy"), (int, float)) else 0.5
            c = max(b["w"] / pw, b["h"] / ph) * zoom
            iw, ih = pw * c, ph * c
            left, top = (b["w"] - iw) * ox, (b["h"] - ih) * oy
            t = pictures.thumb_rows(p, max(2, round(max(iw, ih) * s)), tmp)
            if not t:
                continue
            tw, th, rws = t
            if (tw > th) != (pw > ph) and abs(tw - th) > 2:      # the list's size is the file's, the picture is turned upright
                pw, ph = ph, pw
                c = max(b["w"] / pw, b["h"] / ph) * zoom
                iw, ih = pw * c, ph * c
                left, top = (b["w"] - iw) * ox, (b["h"] - ih) * oy
                t = pictures.thumb_rows(p, max(2, round(max(iw, ih) * s)), tmp)
                if not t:
                    continue
                tw, th, rws = t
            fx, fy, fw, fh = round(b["x"] * s), round(b["y"] * s), max(1, round(b["w"] * s)), max(1, round(b["h"] * s))
            cx, cy = max(0, round(-left * s)), max(0, round(-top * s))
            cw, ch = min(fw, tw - cx), min(fh, th - cy)
            if cw <= 0 or ch <= 0:
                continue
            x0 = max(0, fx)
            skip = x0 - fx
            crop = [r[(cx + skip) * 3:(cx + cw) * 3] for r in rws[cy:cy + ch]]
            strip.paste(x0, fy, cw - skip, len(crop), crop)
            if missed is not None:
                missed.pop()
            bd = b.get("border") if isinstance(b.get("border"), dict) else None
            if bd and (bd.get("w") or 0) > 0 and isinstance(bd.get("color"), str) and len(bd["color"]) == 7:
                col = tuple(int(bd["color"][i:i + 2], 16) for i in (1, 3, 5))
                bw = max(1, round(min(bd["w"], b["w"] / 2, b["h"] / 2) * s))
                strip.rect(fx, fy, fw, bw, col)
                strip.rect(fx, fy + fh - bw, fw, bw, col)
                strip.rect(fx, fy, bw, fh, col)
                strip.rect(fx + fw - bw, fy, bw, fh, col)
    finally:
        if tmp.exists():
            tmp.unlink()
    return strip, sw, sh, n_sl


PROOF_SCRATCH = re.compile(r"\.proof-\d+-\d+\.bmp")
SLIDE_SCRATCH = re.compile(r"\..+-\d{1,2}\.\d+-\d+\.part\.(?:png|jpg)")
SCRATCH_OLD = 3600          # ours (v42): seconds before a scratch file of ours is taken to be left behind


def _sweep_scratch(folder, pattern):
    """ours (v42): every drawing has scratch files of its own (named by the program and the thread), so one cut off
    part way (the page server starting over after an update, the computer going to sleep) leaves its file behind.
    Only files named exactly the way ours are, in that one folder, and over an hour old, are removed; never a photo."""
    import time
    try:
        for f in Path(folder).iterdir():
            if pattern.fullmatch(f.name) and f.is_file() and not f.is_symlink() and time.time() - f.stat().st_mtime > SCRATCH_OLD:
                try:
                    f.unlink()
                except OSError:
                    pass
    except OSError:
        pass


def slide_jpegs(kit, kind, state, out_dir, stem, scale=None):
    """v41 (Nicole, Dec 14: the card showed the design wrong): each slide of a design as its own small JPEG, drawn
    exactly as proof() draws it, for an idea's card. Returns the files, in slide order. Only our own drawings are
    written or replaced (out_dir/<stem>-<n>.jpg), never a photo."""
    # ours (v41 fix): a photo that couldn't be read right now (its drive unplugged, an export still being written) was
    # simply left out, and the slides were kept with empty frames as the idea's card for good, also once the photo was
    # back. Nothing is kept unless every photo was drawn: the card shows the photos in order and this is tried again.
    missed = []
    strip, sw, sh, n_sl = design_strip(kit, kind, state, scale, missed)
    if missed:
        raise OSError("photo %s couldn't be drawn" % missed[0])
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _sweep_scratch(out_dir, SLIDE_SCRATCH)
    import threading
    import this_computer
    mine = f"{os.getpid()}-{threading.get_ident()}"
    files = []
    for k in range(n_sl):
        cv = sheet.Canvas(sw, sh)
        rows_k = [bytearray(r[k * sw * 3:(k + 1) * sw * 3]) for r in strip.rows]
        # (Nicole, Dec 14: "it's showing the photo from the previous card") a frame rounded to the pixel can reach one
        # pixel into the next slide: each slide's outer columns take the colour just inside them, so no sliver shows
        if sw > 4:
            for r in rows_k:
                r[0:3] = r[3:6]
                r[-3:] = r[-6:-3]
        cv.paste(0, 0, sw, sh, rows_k)
        # ours (v42): the chat and an open post kit page can draw the same idea's card at the same moment (two
        # programs). Each drawing's scratch picture and JPEG are its own, and the JPEG takes its real name only when
        # whole, so one drawing never removes the other's picture or leaves half a JPEG as the card.
        png = out_dir / f".{stem}-{k + 1}.{mine}.part.png"
        part = out_dir / f".{stem}-{k + 1}.{mine}.part.jpg"
        jpg = out_dir / f"{stem}-{k + 1}.jpg"
        sheet.write_png(png, sw, sh, cv.rows)
        try:
            if not pictures.make_jpeg(png, part, max(sw, sh), 82):
                raise OSError("no jpeg")
            this_computer.replace(part, jpg)
        finally:
            for f in (png, part):
                try:
                    f.unlink()
                except OSError:
                    pass
        files.append(jpg)
    return files


def proof(kit, kind, state, out_stem, scale=None):
    """Draw a designer state's slides as people swipe them. Returns the pages written. state: {"slides", "bg",
    "blocks"} (design_state's or a saved design's)."""
    strip, sw, sh, n_sl = design_strip(kit, kind, state, scale)
    for old in Path(out_stem).parent.glob(Path(out_stem).name + "-*.png"):
        try:
            old.unlink()                                  # our own drawing of an earlier proof, never a photo
        except OSError:
            pass
    per_row = 4 if kind != "stories" else 6
    per_page = per_row * 2
    gap, tag = 14, 30
    pages = []
    for pg in range(0, n_sl, per_page):
        sl = list(range(pg, min(n_sl, pg + per_page)))
        nrows = (len(sl) + per_row - 1) // per_row
        W = min(len(sl), per_row) * (sw + gap) + gap
        H = nrows * (sh + tag + gap) + gap
        cv = sheet.Canvas(W, H, bg=(30, 30, 30))
        for j, k in enumerate(sl):
            x = gap + (j % per_row) * (sw + gap)
            y = gap + (j // per_row) * (sh + tag + gap)
            cv.text(x, y + 4, str(k + 1), scale=3, color=CORAL)
            cv.paste(x, y + tag, sw, sh, [r[k * sw * 3:(k + 1) * sw * 3] for r in strip.rows])
        out = Path(f"{out_stem}-{pg // per_page + 1}.png")
        out.parent.mkdir(parents=True, exist_ok=True)
        sheet.write_png(out, W, H, cv.rows)
        pages.append(out)
    return pages
