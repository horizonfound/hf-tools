#!/usr/bin/env python3
"""The home for posts: the Assistant folder, and finished photos brought into it."""
import argparse
import errno
import json
import os
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import exif_read
import groups as groups_mod
import sheet
import brand
import studio_file
import this_computer
import pictures
import record_file
this_computer.utf8_output()

DROP_NAME = "Drop a shoot here"
CONTENT_NAME = "Your Content"
OLD_CONTENT_NAMES = ("Your content", "Content")
HOME_NAME = "The Assistant"
PHOTO = {".jpg", ".jpeg", ".heic", ".png", ".webp"}
WORKING = {".tif": "TIFF", ".tiff": "TIFF", ".psd": "Photoshop file", ".psb": "Photoshop file", ".ai": "Illustrator file",
           ".lrcat": "Lightroom catalog", ".lrdata": "Lightroom catalog", ".xmp": "edit sidecar"}
RAW = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw"}
VIDEO = {".mp4", ".mov", ".m4v", ".avi"}
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
LIBRARY_SUFFIX = {".lrcat", ".lrdata", ".lrcat-data", ".photoslibrary", ".cocatalog", ".cocatalogdb"}


OUR_WORDS = {
    "log_unread": ("STOP: the Assistant's list of what it has copied out of the drop box can't be read right now, so "
                   "nothing was copied and nothing was changed. Try again in a moment. (The list is {file}.)"),
    "log_prev": ("(The list of what was copied out of the drop box could not be read, so the copy of it kept from "
                 "just before was used.)"),
    "unchecked": ("{n} of the {of} copies from the sort that was cut off could not be checked. The photos they were "
                  "copied from are not in the drop box any more, so there is nothing to check them against, and the "
                  "sort stopped before it had noted them as checked. They may not be whole: {names}. Open each one and "
                  "look before you rely on it, or put those photos back in the drop box, look again, and sort them "
                  "under another name."),
    "unchecked_also": "Also: {problem}",
    "brings_unread": ("(The list of copies that stopped part way can't be read, so this folder starts afresh in the drop "
                      "box. If part of it was copied in before, that part is there too, in another folder.)"),
    "sources_gone": " The photos it was copied from are not all in the drop box any more.",
    "shut": ("folder that couldn't be opened", "folders that couldn't be opened"),
    "shut_look": ("{n} in there couldn't be opened, so nothing in {it} was looked at and nothing in {it} will be copied: {names}. "
                  "Check that {it} can be opened in {app}, then look again."),
    "sorting": "STOP: photos are being copied out of the drop box right now. Nothing was changed. Try again in a moment.",
    "card_ask": (" Nothing was made. Ask them. Only if they say it is their own drive: studio_file.py set --mine "
                 "\"{drive}\", then run this again."),
    "only_here": " Still only in the drop box: {things}. Keep {those}.",
    "still_here_keep": (" What you dropped is still in the drop box, exactly as you dropped it: put it back where it "
                        "came from if you moved it in by accident."),
    "look_sorted_all": "Every photo in the drop box that can be sorted has already been copied into {content}{kits}. Nothing new to sort.",
    "photo_never": ("photo that hasn't been copied", "photos that haven't been copied"),
    "photo_changed": ("photo whose copy is gone or has changed since it was made", "photos whose copies are gone or have changed since they were made"),
    "content_gone": ("Your post kits folder, {content}, isn't where it was inside {home}. If you renamed or moved it, put "
                     "it back, or tell the Assistant where it is."),
    "kit_unread": ("(The record of the post kit \"{kit}\" can't be read right now, so it was left exactly as it is. Its "
                   "photos are in.)"),
    "icloud_photo": ("photo that is only in iCloud", "photos that are only in iCloud"),
    "icloud_left": "iCloud-only photo",
    "icloud_file": ("file that is only in iCloud", "files that are only in iCloud"),
    "icloud_look": ("{n} {are} only in iCloud, not on this computer, so {they} can't be copied yet. Download {them} in "
                    "{app} first, then look again."),
    "why_icloud": "it is only in iCloud, and it couldn't be fetched to this computer just now",
    "why_locked": "a file with that name there is locked, so it can't be changed",
    "found_ask": ("There is already {found}. Nothing was made. Ask them: use that one, or make a new one? Use it: "
                  "studio_file.py adopt --home \"{home}\", then run this again. A new one, only if they say so: "
                  "posts.py setup --where \"<drive or folder>\" --another"),
    "home_elsewhere": (" There is {found}. If that is the same drive under another name, ask them, and on their yes: "
                       "posts.py setup --home \"{home}\" (nothing is moved or copied)."),
    "home_other": ("Your Assistant folder isn't there right now. It is on a drive called {drive} that isn't plugged in. "
                   "The folder I can see in its place is on another drive ({found}), so nothing was changed. "
                   "Plug in the drive your post kits are on, then try again. If you want to use the folder on this drive "
                   "from now on instead, tell the Assistant."),
    "home_other_ask": " On their yes to the folder on this drive: posts.py setup --home \"{home}\" (nothing is moved or copied).",
    "library": {".photoslibrary": ("Photos library", "Photos libraries"), ".lrcat": ("Lightroom catalog", "Lightroom catalogs"),
                ".lrdata": ("Lightroom catalog", "Lightroom catalogs"), ".lrcat-data": ("Lightroom catalog", "Lightroom catalogs"),
                ".cocatalog": ("Capture One catalog", "Capture One catalogs"), ".cocatalogdb": ("Capture One catalog", "Capture One catalogs")},
}


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def rename_exact(h, old, new):
    def names():
        return set(os.listdir(h))
    if new in names() or old not in names():
        return new in names()
    try:
        (h / old).rename(h / new)
    except OSError:
        pass
    if new not in names() and old in names():
        spare = h / (new + ".renaming")
        if spare.name not in names():
            (h / old).rename(spare)
            try:
                spare.rename(h / new)
            except OSError:
                spare.rename(h / old)
                raise
    return new in names()


_LOOK_ONLY = False


def look_only():
    global _LOOK_ONLY
    _LOOK_ONLY = True
    studio_file.load = studio_file.peek


def home(look=False):
    global CONTENT_NAME
    look = look or _LOOK_ONLY
    sf = studio_file.peek() if look else studio_file.load()
    if not sf.get("posts", {}).get("home"):
        return None
    h = studio_file.home_today(sf)
    if look:
        if _LOOK_ONLY:
            try:
                there = os.listdir(h)
                CONTENT_NAME = next((n for n in (CONTENT_NAME, *OLD_CONTENT_NAMES) if n in there and (h / n).is_dir()), CONTENT_NAME)
            except OSError:
                pass
        return h
    try:
        if h.is_dir() and CONTENT_NAME not in os.listdir(h):
            for old in OLD_CONTENT_NAMES:
                if old in os.listdir(h) and (h / old).is_dir():
                    rename_exact(h, old, CONTENT_NAME)
                    break
    except OSError:
        pass
    return h


def current_dst(dst):
    for old in OLD_CONTENT_NAMES:
        if dst.startswith(old + "/"):
            return CONTENT_NAME + dst[len(old):]
    return dst


def places():
    sf = studio_file.load()
    out, seen = [], set()
    sess = sf.get("drives", {}).get("session")
    if sess and Path(sess).is_dir():
        out.append({"path": sess, "name": Path(sess).name or drive_shown(sess), "why": "the drive your photos are on",
                    "recommended": True})
        seen.add(sess)
    for d in studio_file.drives():
        if d["path"] not in seen:
            out.append({"path": d["path"], "name": d["name"], "why": f"{d['free_gb']} GB free", "recommended": False})
            seen.add(d["path"])
    pics = this_computer.known_folder("Pictures")
    if pics.is_dir():
        out.append({"path": str(pics), "name": "Pictures", "why": f"on this {this_computer.COMPUTER}", "recommended": not out})
    if out and not any(o["recommended"] for o in out):
        out[0]["recommended"] = True
    return out


def drive_shown(path):
    for v in this_computer.volumes():
        if this_computer.same_place(v["path"], path):
            return v["shown"]
    return str(path)


def hide(p):
    this_computer.hide(p)


def named_place(where):
    if not str(where or "").strip():
        raise SystemExit(f"STOP: say which drive or folder \"{HOME_NAME}\" should go on. Nothing made.")
    p = this_computer.drive_root(where).expanduser()
    if p.is_dir():
        return p
    want = str(where).strip().strip("/\\" if this_computer.WINDOWS else "/").lower()
    for o in places():
        if o["name"].lower() == want:
            return Path(o["path"])
    if not this_computer.WINDOWS:
        vol = Path("/Volumes") / str(where).strip().strip("/")
        return vol if vol.is_dir() else p
    vol = this_computer.volume_by_name(where)
    if vol:
        return Path(vol["path"])
    first, _, rest = str(where).strip().replace("/", "\\").partition("\\")
    vol = this_computer.volume_by_name(first) if rest.strip("\\") else None
    if vol:
        inside = Path(vol["path"]) / rest.strip("\\")
        if inside.is_dir():
            return inside
    return p


def settings_unread():
    studio_file.peek()
    return studio_file.cant_read()


def found_before(h):
    if (studio_file.peek().get("posts") or {}).get("home"):
        return None
    if os.environ.get("STUDIO_HOME") and not os.environ.get("STUDIO_DRIVES_FOR_TESTS"):
        return None
    try:
        rows = [f for f in studio_file.find_existing() if f.get("home")]
    except Exception:
        return None
    for f in rows:
        try:
            if this_computer.same_place(f["home"], h) or os.path.samefile(f["home"], h):
                return None
        except OSError:
            continue
    return rows[0] if rows else None


def found_ask(row):
    return OUR_WORDS["found_ask"].format(found=row["words"], home=row["home"])


def setup(where=None, home_path=None, another=False):
    if settings_unread():
        raise SystemExit("STOP: " + studio_file.CANT_READ)
    h = Path(home_path) if home_path else named_place(where) / HOME_NAME
    if not h.parent.is_dir():
        raise SystemExit(f"STOP: {h.parent} isn't a folder I can see. Nothing made.")
    card = studio_file.is_card(h)
    if card is not None:
        raise SystemExit("STOP: " + studio_file.card_line(card) + OUR_WORDS["card_ask"].format(drive=card))
    row = None if another else found_before(h)
    if row:
        raise SystemExit("STOP: " + found_ask(row))
    for sub in (h, h / DROP_NAME, h / CONTENT_NAME, h / ".studio"):
        sub.mkdir(parents=True, exist_ok=True)
    hide(h / ".studio")
    sf = studio_file.load()
    sf["posts"] = {"home": str(h), "made": datetime.now().isoformat(timespec="seconds")}
    studio_file.keep_home_facts(sf, chosen=True)
    studio_file.save(sf)
    return h


def _home_word():
    return HOME_NAME[4:] if HOME_NAME.startswith("The ") else HOME_NAME


def content_gone(h):
    try:
        there = os.listdir(h)
    except OSError:
        return None
    if any(this_computer.name_key(n) in (CONTENT_NAME, *OLD_CONTENT_NAMES) for n in there) or (h / CONTENT_NAME).is_dir():
        return None
    if not kits_on_record(h):
        return None
    return OUR_WORDS["content_gone"].format(content=CONTENT_NAME, home=h.name)


def kits_on_record(h):
    def rows(p, key):
        try:
            d, _ = record_file.read(p, missing={})
        except record_file.Unreadable:
            return []
        got = d.get(key)
        return [x for x in got if isinstance(x, dict)] if isinstance(got, list) else []

    for name in (log_path(h).name, "new-shoots.json", "box-adds.json"):
        for run in rows(h / ".studio" / name, "runs"):
            if run.get("status") in (None, "copying"):
                continue
            if isinstance(run.get("kit"), str) and run["kit"]:
                return True
            if any(isinstance(s, dict) and s.get("folder") for s in run.get("shoots") or []):
                return True
    for x in rows(studio_file.HOME / "posting.json", "pieces"):
        if not isinstance(x.get("kit"), str) or not x["kit"]:
            continue
        inside = Path(x["kit"]).parent
        if this_computer.name_key(inside.name) not in (CONTENT_NAME, *OLD_CONTENT_NAMES):
            continue
        try:
            if os.path.samefile(inside.parent, h):
                return True
        except OSError:
            continue
    return False


def elsewhere_words():
    if os.environ.get("STUDIO_HOME") and not os.environ.get("STUDIO_DRIVES_FOR_TESTS"):
        return ""
    try:
        row = next((f for f in studio_file.find_existing() if f.get("home")), None)
    except Exception:
        return ""
    return OUR_WORDS["home_elsewhere"].format(found=row["words"], home=row["home"]) if row else ""


def home_other():
    sf = studio_file.peek()
    note = studio_file.home_on_other_drive(sf)
    if not note:
        return None
    row, _ = this_computer._volume_at(sf["posts"]["home"])
    return OUR_WORDS["home_other"].format(drive=note.get("shown") or note.get("name"), found=(row or {}).get("shown") or "another one")


def need_home():
    h = home()
    if not h and studio_file.cant_read():
        say("STOP: " + studio_file.CANT_READ)
        sys.exit(2)
    if not h:
        say(f"STOP: the {_home_word()} folder isn't set up yet. Run setup first (needs setup).")
        sys.exit(2)
    if not h.is_dir():
        say(f"STOP: the {_home_word()} folder should be at {h} but it isn't there. Is the drive plugged in?" + elsewhere_words())
        sys.exit(2)
    other = home_other()
    if other:
        say("STOP: " + other + OUR_WORDS["home_other_ask"].format(home=h))
        sys.exit(2)
    studio_file.learn_home_facts()
    gone = content_gone(h)
    if gone:
        say("STOP: " + gone)
        sys.exit(2)
    for sub in (h / DROP_NAME, h / CONTENT_NAME, h / ".studio"):
        sub.mkdir(parents=True, exist_ok=True)
    return h


def _shut_into(top, shut):
    if shut is None:
        return None

    def note(ex):
        rel = rel_or_none(getattr(ex, "filename", None), top)
        if rel is not None and rel not in shut:
            shut.append(rel)
    return note


def rel_or_none(path, top):
    try:
        rel = Path(path).relative_to(top).as_posix()
    except (TypeError, ValueError):
        return None
    return "" if rel == "." else rel


def walk(top, shut=None):
    out = []
    for root, dirs, files in os.walk(top, onerror=_shut_into(top, shut)):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and Path(d).suffix.lower() not in LIBRARY_SUFFIX)
        for f in sorted(files):
            if f.startswith(".") or f in SKIP_NAMES or f.endswith(".studio-partial"):
                continue
            p = Path(root) / f
            out.append(p.relative_to(top).as_posix())
    return out


def only_in_icloud(top):
    out = []
    for root, dirs, files in os.walk(top):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and Path(d).suffix.lower() not in LIBRARY_SUFFIX)
        here = set(files)
        for f in sorted(files):
            if f.startswith(".") and f.endswith(".icloud") and len(f) > 8 and f[1:-7] not in here:
                out.append((Path(root) / f[1:-7]).relative_to(top).as_posix())
    return out


def icloud_words(n):
    one = n == 1
    return OUR_WORDS["icloud_look"].format(n=plural(n, "photo"), are="is" if one else "are", they="it" if one else "they",
                                           them="it" if one else "them", app=this_computer.FILES_APP) if n else ""


def shut_words(shut):
    if not shut:
        return ""
    names = [f'"{s.split("/")[-1]}"' if s else f'"{DROP_NAME}"' for s in shut]
    return OUR_WORDS["shut_look"].format(n="A folder" if len(shut) == 1 else f"{len(shut)} folders", it="it" if len(shut) == 1 else "them",
                                         names=", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else ""),
                                         app=this_computer.FILES_APP)


def kind(rel):
    ext = Path(rel).suffix.lower()
    if ext in PHOTO:
        return "photo"
    if ext in RAW:
        return "raw"
    if ext in VIDEO:
        return "video"
    if ext in WORKING:
        return "working"
    return "other"


def preview(src, dst, size=700):
    return groups_mod.make_preview(src, dst, size)


def thumb_rows(src, size, tmp):
    return sheet.thumb(src, size, tmp)


def save_text(path, text):
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    this_computer.replace(tmp, path)


def draw_sheet(studio, groups, per_row=4, size=220):
    tmp = studio / ".tmp.bmp"
    pad, label_w, row_h = 8, 70, size
    W = label_w + per_row * (size + pad) + pad
    H = len(groups) * (row_h + pad) + pad
    cv = sheet.Canvas(W, H)
    for i, g in enumerate(groups):
        y = pad + i * (row_h + pad)
        cv.rect(pad, y, label_w - pad, row_h, (40, 40, 40))
        cv.text(pad + 6, y + 8, g["id"][1:].lstrip("0") or "0", scale=3, color=(240, 127, 90))
        for j, pv in enumerate(g.get("previews", [])[:per_row]):
            t = thumb_rows(studio / "previews" / pv, size, tmp)
            if not t:
                continue
            w, h, rws = t
            if h > row_h:
                rws = rws[(h - row_h) // 2:(h - row_h) // 2 + row_h]
                h = row_h
            x = label_w + j * (size + pad)
            cv.paste(x + max(0, (size - w) // 2), y + max(0, (row_h - h) // 2), w, h, rws)
    out = studio / "sheet.png"
    sheet.write_png(out, W, H, cv.rows)
    if tmp.exists():
        tmp.unlink()
    return out


def size_is(p, size):
    try:
        return p.is_file() and p.stat().st_size == size
    except OSError:
        return False


def day_words(iso):
    d = datetime.fromisoformat(iso)
    return this_computer.strftime(d, "%B %-d, %Y")


def look(h, gap_minutes=120, previews_per=4):
    drop = h / DROP_NAME
    studio = h / ".studio" / "drop"
    studio.mkdir(parents=True, exist_ok=True)
    shut = []
    files = walk(drop, shut)
    not_here = [f for f in only_in_icloud(drop) if kind(f) == "photo"]
    if not files and (not_here or shut):
        for words in (icloud_words(len(not_here)), shut_words(shut)):
            if words:
                say(words)
        return None
    if not files:
        say("The drop box is empty. Drag a folder of finished photos into \"Drop a shoot here\" and say the word.")
        return None
    already = {}
    for run in read_log(h).get("runs", []):
        if run.get("status") == "done":
            for m in run.get("moves", []):
                if m.get("done") and m.get("size") is not None:
                    already[m["src"]] = (m["size"], m.get("mtime"), m["dst"])
        elif run.get("status") == "problems":
            for m in run.get("moves", []):
                if m.get("done") and m.get("sha256") and m.get("size") is not None and size_is(h / m["dst"], m["size"]):
                    already[m["src"]] = (m["size"], m.get("mtime"), m["dst"])
    done_before = []
    fresh = []
    for rel in files:
        a = already.get(rel)
        if a:
            try:
                st = (drop / rel).stat()
                if st.st_size == a[0] and int(st.st_mtime) == a[1] and (h / a[2]).exists():
                    done_before.append(rel)
                    continue
            except OSError:
                pass
        fresh.append(rel)
    files = fresh
    if not files:
        kits_named = sorted({already[r][2].split("/")[1] for r in done_before if "/" in already[r][2]})
        things, how_many = only_in_drop(h)
        if things:
            say(OUR_WORDS["look_sorted_all"].format(content=CONTENT_NAME, kits=f" ({', '.join(kits_named)})" if kits_named else "")
                + only_here_words(things, how_many))
            return None
        say(f"Everything in the drop box has already been copied into {CONTENT_NAME}" + (f" ({', '.join(kits_named)})" if kits_named else "") +
            ". Nothing new to sort. You can clear the drop box whenever you like.")
        return None
    top = sorted({rel.split("/")[0] for rel in files if "/" in rel})
    photos, raws, videos, working, others = [], [], [], [], []
    for rel in files:
        k = kind(rel)
        if k == "photo":
            ex = exif_read.read(drop / rel) or {}
            photos.append({"file": rel, "taken": ex.get("taken"), "camera": ex.get("camera"), "serial": ex.get("serial"), "lens": ex.get("lens")})
        elif k == "raw":
            raws.append(rel)
        elif k == "video":
            videos.append(rel)
        elif k == "working":
            working.append(rel)
        else:
            others.append(rel)
    groups, undated = groups_mod.find_groups(photos, gap_minutes)
    if groups:
        ok, words = pictures.ready()
        if not ok:
            say(f"STOP: {words} Nothing was copied or changed; once it is in, look again.")
            sys.exit(1)
    pv_dir = studio / "previews"
    if pv_dir.exists():
        try:
            shutil.rmtree(pv_dir)
        except OSError:
            shutil.rmtree(pv_dir, ignore_errors=True)
    pv_dir.mkdir(exist_ok=True)
    unshown = {}
    for g in groups:
        g["previews"] = []
        g["folders"] = sorted({f.split("/")[0] for f in g["files"] if "/" in f})
        for f in groups_mod.spread(g["files"], previews_per):
            dst = pv_dir / f"{g['id']}_{Path(f).stem}.jpg"
            if preview(drop / f, dst):
                g["previews"].append(dst.name)
            else:
                why = pictures.why_not(drop / f)
                if why:
                    unshown[why] = unshown.get(why, 0) + 1
    sheet_path = draw_sheet(studio, groups) if groups else None
    result = {"drop": str(drop), "looked": datetime.now().isoformat(timespec="seconds"), "gap_minutes": gap_minutes,
              "top_folders": top, "photos": len(photos), "groups": groups, "undated": undated,
              "raws": raws, "videos": videos, "working": working, "others": others, "sheet": str(sheet_path) if sheet_path else None,
              "already_copied": len(done_before)}
    if unshown:
        result["not_shown"] = unshown
    if not_here:
        result["not_here"] = not_here
    if shut:
        result["shut"] = shut
    save_text(studio / "look.json", json.dumps(result, indent=1, ensure_ascii=False))
    return result


def summary(r):
    lines = []
    n = r["photos"]
    what = f"{n:,} photo{'s' if n != 1 else ''}"
    if r["top_folders"]:
        what += " in " + (f"\"{r['top_folders'][0]}\"" if len(r["top_folders"]) == 1 else f"{len(r['top_folders'])} folders")
    lines.append(f"I looked through the {what} you dropped in." + (f" ({r['already_copied']} others in the drop box were copied into {CONTENT_NAME} earlier and are left out.)" if r.get("already_copied") else ""))
    gs = r["groups"]
    days = sorted({g["start"][:10] for g in gs})
    if len(gs) == 1:
        g = gs[0]
        lines.append(f"They're all from one day, {day_words(g['start'])}, {g['count']} photos over {g['minutes']} minutes. Looks like one shoot.")
    elif gs:
        lines.append(f"They're from {len(days)} different day{'s' if len(days) != 1 else ''}, in {len(gs)} groups:")
        for g in gs:
            gap = f", {g['gap_before_min']} min after the one before" if g.get("gap_before_min") else ""
            fold = f"  (from \"{g['folders'][0]}\")" if len(g.get("folders", [])) == 1 and len(r["top_folders"]) > 1 else ""
            lines.append(f"  {g['id']}  {day_words(g['start'])}  {groups_mod.clock(g['start'])} to {groups_mod.clock(g['end'])}  {g['count']:>4} photos{gap}{fold}")
    if r["undated"]:
        lines.append(f"{len(r['undated'])} photo{'s have' if len(r['undated']) != 1 else ' has'} no date on {'them' if len(r['undated']) != 1 else 'it'} (screenshots, or saved from somewhere): they can't be placed by time.")
    side = []
    if r["raws"]:
        side.append(plural(len(r["raws"]), "RAW file"))
    by_kind = {}
    for f in r.get("working", []):
        by_kind[WORKING.get(Path(f).suffix.lower(), "working file")] = by_kind.get(WORKING.get(Path(f).suffix.lower(), "working file"), 0) + 1
    for name, n in sorted(by_kind.items()):
        side.append(plural(n, name))
    if r["videos"]:
        side.append(plural(len(r["videos"]), "video"))
    if r["others"]:
        side.append(plural(len(r["others"]), "other file"))
    if side:
        lines.append("Left where they are, not copied: " + ", ".join(side) + f". {brand.name()} only copies finished photos (JPEGs, and phone photos), so nothing big or unfinished comes along.")
    for why, n in sorted((r.get("not_shown") or {}).items()):
        lines.append(f"{plural(n, 'photo')} could not be shown on the contact sheet: {why}")
    if r.get("not_here"):
        lines.append(icloud_words(len(r["not_here"])))
    if r.get("shut"):
        lines.append(shut_words(r["shut"]))
    if r["sheet"]:
        lines.append(f"Contact sheet, one row per group: {r['sheet']}")
    lines.append("")
    if len(gs) > 1:
        lines.append("The question to ask, with what each group is after reading the sheet:")
        lines.append("  What did you have in mind?  [Separate them into N shoots]  [One compilation from all of it]  [Just one of them]")
    elif gs:
        lines.append("One shoot: ask only what to call it (offer the folder name or the date), then sort.")
    else:
        lines.append("Nothing with a date in there. Ask what they'd like done with these, or leave them.")
    return "\n".join(lines)


def load_look(h):
    p = h / ".studio" / "drop" / "look.json"
    if not p.exists():
        say("STOP: look first (posts.py look), then sort.")
        sys.exit(2)
    return json.loads(p.read_text(encoding="utf-8"))


def parse_specs(specs):
    out = []
    for s in specs or []:
        if "=" in s:
            ids, name = s.split("=", 1)
        else:
            ids, name = s, ""
        out.append(([i.strip() for i in ids.split("+") if i.strip()], name.strip()))
    return out


def folder_name(name, when):
    naming = studio_file.load().get("naming", {})
    if not naming.get("folder_pattern"):
        naming = dict(studio_file.OFFERED[0])
    return studio_file.render(naming, name, when)


def date_name(g_list):
    folders = sorted({f for g in g_list for f in g.get("folders", [])})
    if len(folders) == 1:
        n = clean_name(re.sub(r"\b(final|export|exports|edited|edits|jpegs?|jpgs?|copy|new|v\d+|\d+)\b", " ", folders[0], flags=re.I))
        if n and not re.fullmatch(r"[\W\d_]*", n):
            return n[:1].upper() + n[1:]
    return "Shoot"


def plural(n, word):
    if n != 1 and word == OUR_WORDS["shut"][0]:
        return f"{n} {OUR_WORDS['shut'][1]}"
    return f"{n} {word}{'s' if n != 1 else ''}"


def clean_name(s):
    s = re.sub(r"[\\/:*?\"<>|]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s


def plan(h, r, mode, specs, one_name, undated_to):
    gs = {g["id"]: g for g in r["groups"]}
    shoots = []
    if mode == "one":
        if not r["groups"] and not (r["undated"] and undated_to == "own"):
            say("STOP: nothing with a date to sort.")
            sys.exit(2)
        if r["groups"]:
            shoots.append({"name": clean_name(one_name) or date_name(r["groups"]), "groups": [g["id"] for g in r["groups"]]})
    else:
        named = parse_specs(specs)
        used = set()
        for ids, name in named:
            bad = [i for i in ids if i not in gs]
            if bad:
                say(f"STOP: no group called {', '.join(bad)} in the last look.")
                sys.exit(1)
            shoots.append({"name": clean_name(name) or date_name([gs[i] for i in ids]), "groups": ids})
            used.update(ids)
        if mode == "separate":
            for g in r["groups"]:
                if g["id"] not in used:
                    shoots.append({"name": date_name([g]), "groups": [g["id"]]})
        elif not named:
            say("STOP: say which group (posts.py sort --only g01=Beach).")
            sys.exit(1)
    moves = []
    for s in shoots:
        files = [f for gid in s["groups"] for f in gs[gid]["files"]]
        first = min(gs[gid]["start"] for gid in s["groups"])
        s["date"] = first[:10]
        s["folder"] = folder_name(s["name"], first)
        s["photos"] = len(files)
        s["source_folders"] = sorted({f.split("/")[0] for f in files if "/" in f})
        for f in files:
            moves.append({"src": f, "dst": f"{CONTENT_NAME}/{s['folder']}/Photos/{Path(f).name}", "shoot": s["folder"]})
    if r["undated"] and undated_to and undated_to != "leave":
        if undated_to == "own":
            name = clean_name(one_name or "Undated photos")
            s = {"name": name, "groups": [], "date": datetime.now().strftime("%Y-%m-%d"), "folder": folder_name(name, datetime.now()),
                 "photos": len(r["undated"]), "source_folders": []}
            shoots.append(s)
            target = s["folder"]
        else:
            target = next((s["folder"] for s in shoots if undated_to in s["groups"]), None)
            if not target:
                say(f"STOP: --undated names {undated_to}, which isn't in this sort.")
                sys.exit(1)
        for f in r["undated"]:
            moves.append({"src": f, "dst": f"{CONTENT_NAME}/{target}/Photos/{Path(f).name}", "shoot": target})
    seen = Counter(m["dst"] for m in moves)
    for m in moves:
        if seen[m["dst"]] > 1 and "/" in m["src"]:
            sub = m["src"].rsplit("/", 1)[0].replace("/", "_")
            m["dst"] = m["dst"].rsplit("/", 1)[0] + f"/{sub}_{Path(m['src']).name}"
    def as_drive(dst):
        return this_computer.name_key(dst).casefold()
    wanted, given = {as_drive(m["dst"]) for m in moves}, set()
    for m in moves:
        if as_drive(m["dst"]) in given:
            top, name = m["dst"].rsplit("/", 1)
            stem, ext = os.path.splitext(name)
            n = 2
            while as_drive(f"{top}/{stem}-{n}{ext}") in wanted | given:
                n += 1
            m["dst"] = f"{top}/{stem}-{n}{ext}"
        given.add(as_drive(m["dst"]))
    return shoots, moves


def identity(p):
    st = p.stat()
    return [st.st_ino, st.st_size, int(st.st_mtime)]


def into_place(part, dst):
    return this_computer.rename_new(part, dst)


def could_not(ex):
    src = getattr(ex, "copying", None)
    if src is not None and this_computer.cloud_only(src):
        return OUR_WORDS["why_icloud"]
    for p in (getattr(ex, "filename", None), getattr(ex, "filename2", None)):
        if p and isinstance(ex, PermissionError) and this_computer.locked_mark(p):
            return OUR_WORDS["why_locked"]
    if isinstance(ex, PermissionError):
        if this_computer.WINDOWS:
            return ("another program has it open, or that folder can't be written to (close Lightroom or any "
                    f"{this_computer.FILES_APP} window showing it)")
        return (f"the {this_computer.COMPUTER} wouldn't let me read or write there ({ex.strerror or 'permission denied'}). "
                "If it's on the Desktop, in Documents or Downloads, or on an external drive, the Claude app may need "
                "permission in System Settings, Privacy & Security, Files & Folders")
    if getattr(ex, "errno", None) == errno.ENOSPC:
        return "the drive is full"
    return ex.strerror or str(ex)


class CopyHeld(Exception):
    def __init__(self, what, ex):
        self.what, self.ex = what, ex
        super().__init__(f"{what} could not be copied: {could_not(ex)}")

    def words(self):
        return (f"STOP: {self.what} could not be copied: {could_not(self.ex)}. Nothing is lost: what's copied so far "
                "is checked, and once that's sorted, running it again finishes the job.")


def copy_move(m, src, dst, problems):
    try:
        got = copy_checked(src, dst)
    except OSError as ex:
        raise CopyHeld(m["dst"], ex)
    m["done"] = got is not None
    if m["done"]:
        m["sha256"] = got
    else:
        problems.append(f"{m['dst']} did not match the original after copying")


MISMATCH = ".studio-mismatch"


def set_bad_copy_aside(dst, aside=None):
    where = Path(aside) if aside else dst.parent
    try:
        where.mkdir(parents=True, exist_ok=True)
        for i in range(1, 100):
            cand = where / fits(dst.name, MISMATCH + ("" if i == 1 else f" {i}"))
            if this_computer.rename_new(dst, cand):
                return True
    except OSError:
        pass
    return False


def drop_part(part):
    try:
        os.unlink(part)
    except FileNotFoundError:
        return
    except PermissionError:
        if os.path.islink(part) or os.lstat(part).st_nlink != 1 or not this_computer.clear_lock_mark(part):
            raise
        os.unlink(part)


def part_name(dst):
    if fits(dst.name, ".studio-partial") == dst.name + ".studio-partial":
        return dst.with_name(dst.name + ".studio-partial")
    import backup
    return backup.short_scratch(dst)


def fits(name, ending):
    if len((name + ending).encode("utf-16-le", "surrogatepass")) // 2 <= 255:
        return name + ending
    import backup
    return backup.aside_name(name, ending)


def copy_checked(src, dst, aside=None):
    import hashlib
    def sha(p):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    try:
        want = sha(src)
    except OSError as ex:
        ex.copying = str(src)
        raise
    part = part_name(dst)
    if dst.exists():
        try:
            this_computer.drop_old_name(part, dst)
        except OSError:
            pass
        return want if sha(dst) == want else None
    dst.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(part):
        drop_part(part)
    h = hashlib.sha256()
    try:
        with open(src, "rb") as f, open(part, "wb") as out:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
                out.write(chunk)
    except OSError as ex:
        try:
            drop_part(part)
        except OSError:
            pass
        ex.copying = str(src)
        raise
    if h.hexdigest() != want:
        drop_part(part)
        return None
    this_computer.copy_times(src, part)
    try:
        placed = into_place(part, dst)
    except OSError:
        try:
            drop_part(part)
        except OSError:
            pass
        raise
    if not placed:
        drop_part(part)
        return want if sha(dst) == want else None
    if sha(dst) != want:
        set_bad_copy_aside(dst, aside)
        return None
    return want


def log_path(h):
    return h / ".studio" / "drop-log.json"


class CantReadLog(Exception):
    def __init__(self, path):
        self.path = Path(path)
        super().__init__(OUR_WORDS["log_unread"].format(file=self.path))


_SAID_PREV = set()


def read_log(h):
    p = log_path(h)
    try:
        log, how = record_file.read(p, missing=None)
    except record_file.Unreadable:
        raise CantReadLog(p) from None
    if log is None:
        return {"runs": []}
    if how == "prev" and str(p) not in _SAID_PREV:
        _SAID_PREV.add(str(p))
        say(OUR_WORDS["log_prev"])
    for run in log.get("runs", []):
        for m in run.get("moves", []):
            if isinstance(m.get("dst"), str):
                m["dst"] = current_dst(m["dst"])
    return log


def write_log(h, log):
    record_file.write_whole(log_path(h), log, prev=True, indent=1, ensure_ascii=False)


def file_sha(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_proved_alone(m, dst):
    want = m.get("sha256")
    if not (isinstance(want, str) and want):
        return False
    try:
        return file_sha(dst) == want
    except OSError:
        return False


def finish_unfinished(h):
    log = read_log(h)
    finished = []
    for run in log["runs"]:
        if run.get("status") != "copying":
            continue
        problems, unchecked = [], []
        try:
            for m in run["moves"]:
                if m.get("done"):
                    continue
                src, dst = h / DROP_NAME / m["src"], h / m["dst"]
                if not src.exists():
                    if dst.exists():
                        if copy_proved_alone(m, dst):
                            m["done"] = True
                        else:
                            unchecked.append(m["dst"])
                    else:
                        problems.append(f"{m['src']} is gone from the drop box and was never copied")
                    continue
                copy_move(m, src, dst, problems)
        except CopyHeld:
            this_computer.flush_drive(h)
            write_log(h, log)
            raise
        this_computer.flush_drive(h)
        run["problems"] = problems
        if unchecked:
            run["unchecked"] = unchecked
        run["status"] = "problems" if problems or unchecked else "done"
        write_kits(h, run)
        finished.append(run)
    if finished:
        write_log(h, log)
    return finished


def only_in_drop(h, run=None):
    drop = h / DROP_NAME
    try:
        runs = [r for r in read_log(h).get("runs", []) if isinstance(r, dict)]
    except CantReadLog:
        runs = []
    if run is not None and not any(r is run for r in runs):
        runs.append(run)
    copied = {}
    for r in runs:
        for m in r.get("moves") or []:
            if (isinstance(m, dict) and m.get("done") and isinstance(m.get("sha256"), str) and m["sha256"]
                    and type(m.get("size")) is int and isinstance(m.get("src"), str) and isinstance(m.get("dst"), str)):
                copied.setdefault(m["src"], []).append((m["size"], m.get("mtime"), m["dst"]))

    def has_copy(rel):
        try:
            st = (drop / rel).stat()
        except OSError:
            return "no"
        state = "no"
        for size, mtime, dst in copied.get(rel, []):
            if st.st_size != size or int(st.st_mtime) != mtime:
                continue
            try:
                if (h / dst).is_file() and (h / dst).stat().st_size == size:
                    return "yes"
            except OSError:
                pass
            state = "copy"
        return state

    counts, libraries, shut = {}, {}, []
    for root, dirs, files in os.walk(drop, onerror=_shut_into(drop, shut)):
        keep = []
        for d in sorted(dirs):
            if d.startswith("."):
                continue
            if Path(d).suffix.lower() in LIBRARY_SUFFIX:
                words = OUR_WORDS["library"].get(Path(d).suffix.lower()) or ("library", "libraries")
                libraries[words] = libraries.get(words, 0) + 1
                continue
            keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            if f.startswith(".") or f in SKIP_NAMES or f.endswith(".studio-partial"):
                continue
            rel = (Path(root) / f).relative_to(drop).as_posix()
            state = has_copy(rel)
            if state == "yes":
                continue
            k = kind(rel)
            if k == "photo":
                key = ("1b", OUR_WORDS["photo_changed"]) if state == "copy" else ("1a", OUR_WORDS["photo_never"])
            elif k == "working":
                label = WORKING[Path(rel).suffix.lower()]
                key = ("2", (label, label + "s"))
            elif k == "raw":
                key = ("3", ("RAW file", "RAW files"))
            elif k == "video":
                key = ("4", ("video", "videos"))
            else:
                key = ("5", ("other file", "other files"))
            counts[key] = counts.get(key, 0) + 1
    for rel in only_in_icloud(drop):
        key = ("6", OUR_WORDS["icloud_photo" if kind(rel) == "photo" else "icloud_file"])
        counts[key] = counts.get(key, 0) + 1
    if shut:
        counts[("7", OUR_WORDS["shut"])] = len(shut)
    things = [f"{n} {one if n == 1 else many}" for (_, (one, many)), n in sorted(counts.items(), key=lambda kv: kv[0][0])]
    things += [(("an " if one[:1] in "AEIOU" else "a ") + one) if n == 1 else f"{n} {many}" for (one, many), n in libraries.items()]
    return things, sum(counts.values()) + sum(libraries.values())


def only_here_words(things, how_many):
    return OUR_WORDS["only_here"].format(things=", ".join(things), those="those" if how_many != 1 else "it") if things else ""


def unchecked_words(run):
    unchecked = [u for u in run.get("unchecked") or [] if isinstance(u, str)]
    if not unchecked:
        return ""
    by_kit = {}
    for u in unchecked:
        parts = u.split("/")
        by_kit.setdefault(parts[1] if len(parts) > 2 else "", []).append(parts[-1])
    shown, bits = 0, []
    for kit_name, names in by_kit.items():
        take = names[:max(0, 6 - shown)]
        shown += len(take)
        if take:
            bits.append((f"in \"{kit_name}\", " if kit_name else "") + ", ".join(take))
    names = "; ".join(bits) + (f" (and {len(unchecked) - shown} more)" if len(unchecked) > shown else "")
    return OUR_WORDS["unchecked"].format(n=len(unchecked), of=len(run.get("moves") or unchecked), names=names)


def say_unchecked(finished, but=None):
    for run in finished:
        if run is not but and run.get("unchecked"):
            say(unchecked_words(run))


def brings_path(h):
    return h / ".studio" / "drop" / "bring-stopped.json"


def stopped_brings(h):
    try:
        d, _ = record_file.read(brings_path(h), missing={}, prev_if_missing=False)
    except record_file.Busy:
        raise
    except record_file.Unreadable:
        say(OUR_WORDS["brings_unread"])
        return []
    got = d.get("brings")
    return [b for b in got if isinstance(b, dict)] if isinstance(got, list) else []


def note_bring(h, entry, keep=True):
    def change(d):
        got = d.get("brings")
        d["brings"] = [b for b in (got if isinstance(got, list) else [])
                       if not (isinstance(b, dict) and b.get("from") == entry["from"] and b.get("into") == entry["into"])]
        if keep:
            d["brings"].append(entry)
    p = brings_path(h)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            record_file.update(p, change, prev_if_missing=False, indent=1, ensure_ascii=False)
        except record_file.Busy:
            raise
        except record_file.Unreadable:
            d = {}
            change(d)
            record_file.write_whole(p, d, prev=True, indent=1, ensure_ascii=False)
    except OSError:
        pass


def bring(h, folder):
    src = Path(folder).expanduser()
    if not src.is_dir():
        say(f"STOP: {src} isn't a folder I can see.")
        return None
    try:
        (h / ".studio" / "drop").mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    with record_file.held(h / ".studio" / "drop" / "bring.lock", 0) as mine:
        return _bring(h, src, mine)


def _bring(h, src, mine):
    drop = h / DROP_NAME
    name = src.name or "Photos"
    where_from = str(src.resolve())
    try:
        stopped = stopped_brings(h)
    except record_file.Busy as ex:
        say("STOP: " + ex.words)
        return None

    def cut_off(b):
        if b.get("status") != "copying":
            return False
        return mine == "held" or (mine == "none" and type(b.get("pid")) is int and this_computer.still_running(b["pid"]) is False)

    def still_that_shoot(b):
        try:
            return all(size_is(src / rel, (drop / b["into"] / rel).stat().st_size)
                       for rel in walk(drop / b["into"]) if kind(rel) == "photo")
        except OSError:
            return False
    again = next((b for b in stopped if (b.get("status") == "stopped" or cut_off(b)) and b.get("into")
                  and this_computer.same_place(b.get("from", ""), where_from) and (drop / b["into"]).is_dir()
                  and still_that_shoot(b)), None)
    if again:
        dest = drop / again["into"]
    else:
        dest = drop / name
        n = 2
        taken = {b.get("into") for b in stopped if b.get("status") == "copying"} if mine is False else set()
        while dest.name in taken or (dest.exists() and any(dest.iterdir())):
            dest = drop / f"{name} {n}"
            n += 1
    entry = again or {"from": where_from, "into": dest.name}
    had_stopped = entry.get("status") == "stopped" or bool(entry.get("copied"))

    full = studio_file.own_disk_full()
    if full:
        say("STOP: " + full)
        return None
    shut = []
    files = walk(src, shut)
    total = sum(1 for rel in files if kind(rel) == "photo")
    if total and mine:
        entry.update({"status": "copying", "when": datetime.now().isoformat(timespec="seconds"), "of": total, "pid": os.getpid()})
        note_bring(h, entry)
    copied, skipped = 0, {}
    for rel in files:
        k = kind(rel)
        if k != "photo":
            label = {"raw": "RAW file", "video": "video", "working": WORKING.get(Path(rel).suffix.lower(), "working file")}.get(k, "other file")
            skipped[label] = skipped.get(label, 0) + 1
            continue
        try:
            got = copy_checked(src / rel, dest / rel)
        except OSError as ex:
            entry.pop("pid", None)
            entry.update({"status": "stopped", "when": datetime.now().isoformat(timespec="seconds"),
                          "copied": copied, "of": total})
            note_bring(h, entry)
            say(f"STOP: {rel} could not be copied: {could_not(ex)}. {copied} of {total} photos copied so far, each one "
                "checked; once that's sorted, running it again copies the rest into the same folder (nothing is copied "
                "twice). Your originals weren't moved.")
            return None
        if got is None:
            entry.pop("pid", None)
            entry["status"] = "did not match"
            if again or mine:
                note_bring(h, entry, keep=bool(again))
            say(f"STOP: {rel} did not match the original after copying. Nothing else was changed.")
            return None
        copied += 1
    away = sum(1 for rel in only_in_icloud(src) if kind(rel) == "photo")
    if away:
        skipped[OUR_WORDS["icloud_left"]] = away
    if shut:
        skipped[OUR_WORDS["shut"][0]] = len(shut)
    if copied:
        this_computer.flush_drive(h)
    entry.pop("pid", None)
    entry.update({"status": "finished", "finished": datetime.now().isoformat(timespec="seconds"), "copied": copied})
    if again or (total and mine):
        note_bring(h, entry, keep=had_stopped)
    return copied, skipped, dest


def write_kits(h, run):
    for s in run["shoots"]:
        kit = h / CONTENT_NAME / s["folder"]
        if not kit.exists():
            continue
        rec = kit / ".kit"
        rec.mkdir(exist_ok=True)
        hide(rec)
        photos = sorted(p.name for p in (kit / "Photos").iterdir() if p.is_file() and not p.name.startswith(".")
                        and not p.name.endswith(".studio-partial")) if (kit / "Photos").is_dir() else []
        first = {"name": s["name"], "date": s["date"], "folder": s["folder"], "source": "drop",
                 "dropped_as": s.get("source_folders", []), "photos": photos, "made": run["started"]}
        if os.path.lexists(rec / "kit.json"):
            bring_kit_up_to_date(kit, first)
        else:
            save_text(rec / "kit.json", json.dumps(first, indent=1, ensure_ascii=False))


def bring_kit_up_to_date(kit, first):
    import kit as kit_mod

    def note(rec):
        for key in ("source", "dropped_as", "photos"):
            rec[key] = first[key]
        for key in ("name", "date", "folder", "made"):
            rec.setdefault(key, first[key])
    if record_file.look(kit / ".kit" / "kit.json")[0] == "ok":
        try:
            kit_mod.update_rec(kit, note)
            return
        except (OSError, ValueError):
            pass
    say(OUR_WORDS["kit_unread"].format(kit=kit.name))


def tidy_drop(h):
    drop = h / DROP_NAME
    aside = h / ".studio" / "drop" / "set-aside"
    for root, dirs, files in os.walk(drop, topdown=False):
        rp = Path(root)
        for f in files:
            if f in SKIP_NAMES or f.startswith("._"):
                aside.mkdir(parents=True, exist_ok=True)
                name = f"{rp.relative_to(drop).as_posix().replace('/', '_')}_{f}".lstrip("._")
                dst, n = aside / name, 2
                while os.path.lexists(dst):
                    dst, n = aside / f"{n}_{name}", n + 1
                try:
                    into_place(rp / f, dst)
                except OSError:
                    pass
        if rp != drop:
            try:
                rp.rmdir()
            except OSError:
                pass


def put_look_away(h, run):
    this_computer.replace(h / ".studio" / "drop" / "look.json", h / ".studio" / "drop" / f"look-{run['started'].replace(':', '-')}.json")


def sorted_words(run, h=None):
    problems, shoots = run.get("problems") or [], run["shoots"]
    if run.get("unchecked"):
        say("STOP: " + unchecked_words(run))
        if problems:
            say(OUR_WORDS["unchecked_also"].format(problem=problems[0] + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else "")))
        return 1
    if problems:
        say("STOP: " + problems[0] + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""))
        return 1
    n = sum(s["photos"] for s in shoots)
    done = (f"Done. Copied {n} photos into {CONTENT_NAME}: " + "; ".join(f"\"{s['folder']}\" ({s['photos']})" for s in shoots)
            + ". Every copy was checked against the original.")
    still_there = h is None or all((h / DROP_NAME / m["src"]).exists() for m in run.get("moves") or [] if isinstance(m.get("src"), str))
    things, how_many = only_in_drop(h, run) if h is not None else ([], 0)
    if not still_there:
        say(done + OUR_WORDS["sources_gone"] + only_here_words(things, how_many))
        return 0
    if things:
        say(done + OUR_WORDS["still_here_keep"] + only_here_words(things, how_many))
        return 0
    say(done + " What you dropped is still in the drop box, exactly as you dropped it:"
        " put it back where it came from if you moved it in by accident, or clear it out whenever you like.")
    return 0


def do_sort(h, mode, specs, one_name, undated_to, dry_run):
    full = None if dry_run else studio_file.own_disk_full()
    if full:
        say("STOP: " + full)
        return 1
    try:
        finished = finish_unfinished(h)
    except CopyHeld as held:
        say(held.words())
        return 1
    if finished:
        say("Finished a sort that was cut off earlier.")
    drop = h / DROP_NAME
    try:
        r = load_look(h)
        shoots, moves = plan(h, r, mode, specs, one_name, undated_to)
    except SystemExit:
        say_unchecked(finished)
        raise
    want = [(m["src"], m["dst"]) for m in moves]
    same = next((run for run in finished if [(m.get("src"), m.get("dst")) for m in run.get("moves", [])] == want), None)
    say_unchecked(finished, but=same if not dry_run else None)
    if same is not None and not dry_run:
        put_look_away(h, same)
        return sorted_words(same, h)
    gone = [m["src"] for m in moves if not (drop / m["src"]).exists()]
    if gone:
        say(f"STOP: {len(gone)} of the photos from the last look aren't in the drop box any more (first: {gone[0]}). Look again.")
        return 1
    clashes = sorted({m["shoot"] for m in moves if (h / CONTENT_NAME / m["shoot"]).exists()})
    if clashes:
        say(f"STOP: there's already a folder in {CONTENT_NAME} called " + " and ".join(f"\"{c}\"" for c in clashes) + ". Give this one another name; nothing was copied.")
        return 6
    say("The plan:")
    for s in shoots:
        say(f"  {s['folder']}   {s['photos']} photos")
    left = len(r["undated"]) if undated_to in (None, "leave") else 0
    stay = left + len(r["raws"]) + len(r["videos"]) + len(r.get("working", [])) + len(r["others"])
    if stay:
        say(f"  Left in the drop box: " + ", ".join(x for x in [
            plural(left, "undated photo") if left else "", plural(len(r["raws"]), "RAW file") if r["raws"] else "",
            plural(len(r.get("working", [])), "working file (TIFF, Photoshop, catalogs)") if r.get("working") else "",
            plural(len(r["videos"]), "video") if r["videos"] else "", plural(len(r["others"]), "other file") if r["others"] else ""] if x))
    if dry_run:
        say("Dry run: nothing copied.")
        return 0
    for m in moves:
        try:
            st = (drop / m["src"]).stat()
            m["size"], m["mtime"] = st.st_size, int(st.st_mtime)
        except OSError:
            pass
    log = read_log(h)
    run = {"started": datetime.now().isoformat(timespec="seconds"), "mode": mode, "status": "copying", "shoots": shoots, "moves": moves}
    log["runs"].append(run)
    write_log(h, log)
    problems = []
    try:
        for m in moves:
            copy_move(m, drop / m["src"], h / m["dst"], problems)
    except CopyHeld as held:
        this_computer.flush_drive(h)
        write_log(h, log)
        say(held.words())
        return 1
    this_computer.flush_drive(h)
    run["problems"] = problems
    run["status"] = "problems" if problems else "done"
    write_kits(h, run)
    write_log(h, log)
    put_look_away(h, run)
    return sorted_words(run, h)


SHOWN_NAME_MAX = 60
SHOWN_NAME_UNSEEN = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200b\u2060\ufeff\u00ad")


def clean_shown_name(text):
    if not isinstance(text, str):
        return None
    import unicodedata
    text = unicodedata.normalize("NFC", text)
    text = "".join(" " if (unicodedata.category(c) in ("Cc", "Zl", "Zp") or c in SHOWN_NAME_UNSEEN) else c for c in text)
    text = re.sub(r"\s+", " ", text).strip()
    if not any(unicodedata.category(c) not in ("Cf", "Mn", "Me", "Zs") for c in text):
        return ""
    return text


def shown_name(rec, fallback=""):
    rec = rec if isinstance(rec, dict) else {}
    s = clean_shown_name(rec.get("shown_name"))
    if s:
        return s[:SHOWN_NAME_MAX]
    n = rec.get("name")
    return str(n) if isinstance(n, str) and n else str(fallback or "")


def kit_rec(d):
    p = Path(d) / ".kit" / "kit.json"
    try:
        info = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(info, dict):
            return info, "ok"
        how = "unread"
    except (FileNotFoundError, NotADirectoryError):
        how = "none"
    except ValueError:
        how = "unread"
    except OSError:
        return {}, "unread"
    state, was = record_file.look(record_file.prev_path(p), dict, 0.0)
    return (was, "prev") if state == "ok" else ({}, how)


def kits(h, vault=False, single=False):
    out = []
    if h is None:
        return out
    c = h / CONTENT_NAME
    if not c.is_dir():
        return out
    for d in sorted(c.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        rec = d / ".kit" / "kit.json"
        info = {}
        if not rec.exists() and (d / ".kit" / "single-post").exists():
            continue
        info, how = kit_rec(d)
        is_vault = info.get("vault") is True
        is_single = info.get("single") is True
        if how in ("unread", "none") and not is_vault:
            try:
                import vault as vault_mod
                is_vault = vault_mod._vault_unread(d)
                is_single = is_single or (how == "unread" and (d / ".kit" / "single-post").exists())
            except (Exception, SystemExit):
                pass
        if is_vault and not vault:
            continue
        if is_single and not single:
            continue
        photos = len([p for p in (d / "Photos").iterdir() if p.is_file() and not p.name.startswith(".")]) if (d / "Photos").is_dir() else 0
        if info.get("points") is True or (not info and (d / ".kit" / "kit-points.json").exists()):
            try:
                import kit_points
                photos = kit_points.count(d)[0] or len(kit_points._listed_ids(d))
            except (Exception, SystemExit):
                pass
        day = info.get("date")
        if not day and isinstance(info.get("made"), str):
            day = info["made"][:10]
        out.append({"folder": d.name, "path": str(d), "name": shown_name(info, d.name), "date": day, "photos": photos,
                    "made": info["made"] if isinstance(info.get("made"), str) else "",
                    "kit": (d / ".kit" / "Post kit.html").exists() or (d / "Post kit.html").exists()})
        if is_vault:
            out[-1]["vault"] = True
        if is_single:
            out[-1]["single"] = True
    out.sort(key=lambda k: (k["date"] if isinstance(k["date"], str) else "", k["made"], k["folder"]), reverse=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("places")
    st = sub.add_parser("setup"); st.add_argument("--where"); st.add_argument("--home")
    st.add_argument("--another", action="store_true", help="only when they said so: a new Assistant folder although one from before was found")
    sub.add_parser("show"); sub.add_parser("list")
    lk = sub.add_parser("look"); lk.add_argument("--gap", type=float, default=120); lk.add_argument("--previews", type=int, default=4)
    br = sub.add_parser("bring", help="copy the finished photos from a folder into the drop box (originals untouched)")
    br.add_argument("folder")
    so = sub.add_parser("sort")
    so.add_argument("--separate", action="store_true"); so.add_argument("--one"); so.add_argument("--only", action="store_true")
    so.add_argument("specs", nargs="*"); so.add_argument("--undated", default="leave"); so.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        return run_command(a)
    except CantReadLog as e:
        say(str(e))
        return 1


def run_command(a):
    if a.cmd == "bring":
        h = need_home()
        got = bring(h, a.folder)
        if not got:
            return 1
        copied, skipped, dest = got
        left = ", ".join(plural(n, k) for k, n in sorted(skipped.items()))
        label = Path(a.folder).name or str(a.folder)
        if not copied:
            say(f"No finished photos (JPEGs) in \"{label}\", so nothing was copied."
                + (f" It only has {left}." if left else " The folder is empty."))
        else:
            say(f"Copied {copied} finished photo{'s' if copied != 1 else ''} from \"{label}\" into the drop box, every one checked. Your originals weren't moved."
                + (f" Left behind, not copied: {left}." if left else ""))
        say(json.dumps({"copied": copied, "skipped": skipped, "dest": str(dest)}))
        return 0 if copied else 3
    if a.cmd == "places":
        for p in places():
            say(f"{'* ' if p['recommended'] else '  '}{p['name']}: {p['path']}  ({p['why']})")
        return 0
    if a.cmd == "setup":
        if not (a.where or a.home):
            say("STOP: say where (--where <a drive or folder>, or --home <the exact folder>).")
            return 1
        try:
            h = setup(a.where, a.home, another=a.another)
        except OSError as e:
            say("STOP: " + (getattr(e, "words", None) or could_not(e)))
            return 1
        say(f"Made \"{HOME_NAME}\" at {h}, with \"{DROP_NAME}\" and \"{CONTENT_NAME}\" inside. Remembered.")
        return 0
    if a.cmd == "show":
        h = home()
        if not h and studio_file.cant_read():
            say("STOP: " + studio_file.CANT_READ)
            return 2
        if not h:
            say(f"No {HOME_NAME} folder yet (needs setup).")
            return 2
        say(f"{HOME_NAME} folder: {h}" + ("" if h.is_dir() else "  (not there right now; drive unplugged?)"))
        if h.is_dir():
            waiting = walk(h / DROP_NAME) if (h / DROP_NAME).is_dir() else []
            say(f"Drop a shoot here: {len(waiting)} file{'s' if len(waiting) != 1 else ''} waiting" if waiting else "Drop a shoot here: empty")
            ks = kits(h)
            say(f"{CONTENT_NAME}: {len(ks)} shoot{'s' if len(ks) != 1 else ''}")
        return 0
    if a.cmd == "list":
        h = home(look=True) if home_other() else need_home()
        ks = kits(h)
        if not ks:
            say("Nothing in Content yet.")
            return 2
        for k in ks:
            say(f"  {k['folder']}   {k['photos']} photos" + ("   post kit made" if k["kit"] else ""))
        return 0
    if a.cmd in ("look", "sort"):
        h = need_home()
        try:
            (h / ".studio" / "drop").mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        with record_file.held(h / ".studio" / "drop" / "sort.lock", 0) as mine:
            if mine is False:
                say(OUR_WORDS["sorting"])
                return 1
            return look_or_sort(h, a)


def look_or_sort(h, a):
    if a.cmd == "look":
        try:
            finished = finish_unfinished(h)
            if finished:
                say("Finished a sort that was cut off earlier.")
            say_unchecked(finished)
        except CopyHeld as held:
            say(held.words())
            return 1
        r = look(h, a.gap, a.previews)
        if r is None:
            return 2
        say(summary(r))
        return 0
    if a.cmd == "sort":
        mode = "one" if a.one is not None else "only" if a.only else "separate" if a.separate else None
        if not mode:
            say("STOP: say how: --separate, --one \"<name>\", or --only g01=<name>.")
            return 1
        return do_sort(h, mode, a.specs, a.one, a.undated, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
