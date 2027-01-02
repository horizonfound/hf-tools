#!/usr/bin/env python3
"""The post kit: one shoot's photos, and the reels, carousels and stories made from them."""
import argparse
import contextlib
import errno
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import exif_read
import brand
import look
import pictures
import posts
import record_file
import studio_file
import this_computer

REEL_PY = HERE.parent.parent / "assistant-make-a-reel" / "scripts" / "reel.py"
PHOTO = posts.PHOTO
SINGLE = (1080, 1350)
CAROUSEL = (1080, 1350)
STORY = (1080, 1920)
COVER = (1080, 1920)
GRID = (1080, 1440)
WIDEST = 1.91
PAD_DARK = "1A1A1C"
PAD_WHITE = "FFFFFF"
TOP_BIAS = 0.4
CAROUSEL_MOST = 20
KINDS = ("reel", "carousel", "singles", "stories")


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def rec_path(kit):
    return kit / ".kit" / "kit.json"


REC_WORDS = {
    "busy": "The record of \"{kit}\" couldn't be opened just now, so I stopped there. Your photos were not touched. Try again in a moment.",
    "damaged": ("The record of \"{kit}\" is damaged, so I stopped there. Your photos and everything made from them were "
                "not touched. Tell the Assistant, and it'll put it right."),
    "way_on": ("  With their yes: `kit.py mend \"{kit}\"` keeps the damaged record aside and writes a fresh one from what "
               "is beside it (its photos, its numbers, the reels on its reel page and its designs stay as they are)."),
    "mended_prev": "Put back the record of \"{kit}\" from the save just before. The damaged one is kept beside it.",
    "mended": ("Wrote a fresh record for \"{kit}\". The damaged one is kept beside it. Its photos, their numbers, the reels on its "
               "reel page and its designs are as they were. The fresh one doesn't know a name they gave the post kit, the photos that were "
               "picked for it, or which saved slides and stories its page shows: they can rename it and save the slides again. "
               "A reel made from the chat may show as not made; its CapCut project is untouched."),
    "way_on_lost": ("  Tell them first what the fresh one won't know: a name they gave the post kit, the photos picked for it, which "
                    "saved slides and stories its page shows, and a reel made from the chat (its CapCut project is untouched)."),
    "mended_prev_none": "The record of \"{kit}\" was missing. Put it back from the save just before.",
    "mended_none": ("The record of \"{kit}\" was missing, so a fresh one was written. Its photos, their numbers, the reels on its "
                    "reel page and its designs are as they were. The fresh one doesn't know a name they gave the post kit, the photos that "
                    "were picked for it, or which saved slides and stories its page shows: they can rename it and save the slides again. "
                    "A reel made from the chat may show as not made; its CapCut project is untouched."),
    "mended_date": "It doesn't know the day of the shoot either: neither the folder's name nor the photos say, so it is listed as made today.",
    "no_record": "\"{kit}\" has no record and nothing of a post kit in it. Nothing was changed.",
    "why": "this post kit's own record can't be read",
    "reads": "The record of \"{kit}\" reads fine. Nothing was changed.",
}


class RecordUnread(record_file.Unreadable, ValueError):

    def __init__(self, kit, damaged):
        super().__init__(rec_path(Path(kit)))
        self.kit, self.damaged = Path(kit), damaged
        self.words = REC_WORDS["damaged" if damaged else "busy"].format(kit=self.kit.name)

    def __str__(self):
        return self.words


_REC_BAD = {}


def _look_rec(kit):
    p = rec_path(Path(kit))
    try:
        st = p.stat()
        version = (st.st_mtime_ns, st.st_size)
    except OSError:
        version = None
    known = version is not None and _REC_BAD.get(str(p)) == version
    state, rec = record_file.look(p, dict, 0.0 if known else 0.6)
    if state == "ok":
        _REC_BAD.pop(str(p), None)
        return rec, "ok"
    if record_file.cant_read(state):
        if len(_REC_BAD) > 200:
            _REC_BAD.clear()
        _REC_BAD[str(p)] = version
        if state == "busy":
            return None, "busy"
    before, was = record_file.look(record_file.prev_path(p), dict, 0.0)
    if before == "ok":
        return was, "prev"
    return None, "none" if state == "missing" else "damaged"


def load_rec(kit):
    rec, how = _look_rec(kit)
    if how in ("busy", "damaged"):
        raise RecordUnread(kit, how == "damaged")
    return rec if rec is not None else {}


def _plain_stop(kind, e, tb, _was=sys.excepthook):
    if not isinstance(e, RecordUnread):
        return _was(kind, e, tb)
    say("STOP: " + e.words)
    if e.damaged:
        say(REC_WORDS["way_on"].format(kit=e.kit.name))
        say(REC_WORDS["way_on_lost"])


sys.excepthook = _plain_stop


def hidden(kit):
    d = kit / ".kit"
    d.mkdir(exist_ok=True)
    posts.hide(d)
    return d


OWN_FILES = ("Post kit.html", "Captions and hooks.txt", "Reel.txt")


def own_file(kit, name):
    return hidden(kit) / name


def page_path(kit):
    return own_file(kit, "Post kit.html")


def tidy_own_files(kit):
    moved = []
    for name in OWN_FILES:
        old = kit / name
        if old.is_file():
            new = own_file(kit, name)
            if new.exists():
                new = own_file(kit, f"{Path(name).stem} (older){Path(name).suffix}")
                if new.exists():
                    continue
            try:
                this_computer.rename(old, new)
            except (FileExistsError, this_computer.HeldOpen):
                continue
            moved.append(name)
    return moved


def save_rec(kit, rec):
    record_file.write_whole(hidden(kit) / "kit.json", rec, prev=True, indent=1, ensure_ascii=False)


def _drop_scratch(tmp):
    try:
        tmp.unlink()
    except OSError:
        pass


def _write_text_whole(path, text):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _rec_or_none(kit):
    try:
        r = load_rec(kit)
        return r if isinstance(r, dict) else {}
    except (OSError, ValueError):
        return {}


def find_kit(words):
    p = Path(words)
    if p.is_dir() and (p / ".kit").is_dir():
        return p
    h = posts.need_home()
    content = h / posts.CONTENT_NAME
    if (content / words).is_dir():
        return content / words
    w = [x for x in re.split(r"[^a-z0-9]+", words.lower()) if x]
    def _shown(d):
        try:
            return posts.shown_name(load_rec(d), "").lower()
        except (OSError, ValueError, AttributeError):
            return ""
    dirs = [d for d in content.iterdir() if d.is_dir() and not d.name.startswith(".")]
    hits = [d for d in dirs if all(x in d.name.lower() for x in w) or (w and all(x in _shown(d) for x in w))]
    exact = [d for d in hits if _shown(d) == words.strip().lower() or str(_rec_or_none(d).get("name") or "").lower() == words.strip().lower()]
    if len(exact) == 1:
        return exact[0]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        say(f"STOP: nothing in Content matches \"{words}\". (posts.py list shows what's there.)")
        sys.exit(2)
    say(f"STOP: \"{words}\" could mean more than one: " + ", ".join(d.name for d in sorted(hits)) + ". Say which.")
    sys.exit(1)


def photos_dir(kit, rec=None):
    rec = rec or load_rec(kit)
    if rec.get("photos_dir"):
        return Path(rec["photos_dir"])
    return kit / "Photos"


def photo_files(folder):
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PHOTO and not p.name.startswith("."))


def is_vault(rec):
    return isinstance(rec, dict) and rec.get("vault") is True


def is_single(rec):
    return isinstance(rec, dict) and rec.get("single") is True


SHOWN_BEFORE_KEEP = 12
RENAME_LOCK_WAIT = 10.0
RENAME_WORDS = {
    "empty": "Type a name first.",
    "long": "That name is too long. Keep it under {n} letters.",
    "vault": "My vault keeps its name.",
    "busy": "This post kit is busy right now. Try again in a moment.",
    "unread": "I can't read this post kit's record right now, so nothing was changed.",
    "not_text": "That didn't arrive the way it should have. Reload the page and try again.",
}


class RenameTrouble(Exception):

    def __init__(self, why, **fill):
        self.why = why
        super().__init__(RENAME_WORDS[why].format(**fill))


def shown_name(kit, rec=None):
    if rec is None:
        try:
            rec = load_rec(kit)
        except (OSError, ValueError):
            rec = {}
    return posts.shown_name(rec, short_name(Path(kit).name))


def set_shown_name(kit, name):
    kit = Path(kit)
    new = posts.clean_shown_name(name)
    if new is None:
        raise RenameTrouble("not_text")
    if not new:
        raise RenameTrouble("empty")
    if len(new) > posts.SHOWN_NAME_MAX:
        raise RenameTrouble("long", n=posts.SHOWN_NAME_MAX)
    with _held(kit / ".kit" / "kit.lock", RENAME_LOCK_WAIT) as got:
        if got is False:
            raise RenameTrouble("busy")
        try:
            if not rec_path(kit).is_file():
                raise RenameTrouble("unread")
            rec = load_rec(kit)
        except (OSError, ValueError):
            raise RenameTrouble("unread") from None
        if not isinstance(rec, dict):
            raise RenameTrouble("unread")
        if is_vault(rec):
            raise RenameTrouble("vault")
        now = shown_name(kit, rec)
        if new == now:
            return {"name": now, "changed": False}
        before = [x for x in (rec.get("shown_names_before") if isinstance(rec.get("shown_names_before"), list) else [])
                  if isinstance(x, dict)]
        before.append({"name": now, "until": datetime.now().isoformat(timespec="seconds")})
        rec["shown_names_before"] = before[-SHOWN_BEFORE_KEEP:]
        rec["shown_name"] = new
        save_rec(kit, rec)
        return {"name": new, "changed": True}


def photo_list(kit, rec=None):
    rec = rec if rec is not None else load_rec(kit)
    if is_vault(rec):
        import vault
        return vault.files(kit)
    if is_pointing(kit, rec):
        import kit_points
        return kit_points.files_here(kit)
    return photo_files(photos_dir(kit, rec))


def is_pointing(kit, rec=None):
    import kit_points
    return kit_points.is_pointing(kit, rec)


def photo_count(kit, rec=None):
    rec = rec if rec is not None else load_rec(kit)
    if is_pointing(kit, rec):
        import kit_points
        return kit_points.count(kit)[0]
    return len(photo_list(kit, rec))


def _vault_rows(kit, rows):
    if any(isinstance(x, dict) and isinstance(x.get("kit"), str) for x in rows):
        import vault
        return vault.with_files(kit, rows)
    if any(isinstance(x, dict) and isinstance(x.get("kp"), str) for x in rows):
        import kit_points
        return kit_points.with_files(kit, rows)
    return rows


LONG_WORDS = ("on a PC a file's full address, counting the drive, every folder on the way and its own name, can be "
              "at most 260 characters")


def _scratch(p):
    p = Path(p)
    return p.with_name(f".part-{os.getpid()}-{p.name}")


def _too_long(shown=(), own=()):
    if not this_computer.WINDOWS:
        return []
    return ([Path(p) for p in shown if this_computer.path_too_long(p)]
            + [Path(p) for p in own if this_computer.records_path_too_long(p)])


PICKER_LONGEST = f"0000-1600-000000-{'0' * 10}-{'0' * 19}.failed"


def _kit_too_long(kit):
    return bool(this_computer.path_too_long(kit, folder=True)
                or _too_long(own=[kit / ".kit" / f".Captions and hooks.txt.{os.getpid()}.tmp",
                                  _scratch(kit / ".kit" / "slides-new" / LONGEST_STAMP / "Slide 01 ().jpg"),
                                  kit / ".kit" / "previews" / PICKER_LONGEST]))


def _stop_kit_too_long(night=False):
    fix = ("The kit takes its name from the shoot's folder, so a shorter name for the shoot (rename it)"
           if night else "A shorter name for the kit (--name)")
    say(f"STOP: that kit's folder would sit too deep in folders for this {this_computer.COMPUTER}: {LONG_WORDS}, "
        f"and the kit's own files, inside it, need room too. {fix}, or the {brand.short()} folder nearer the top "
        "of the drive, puts it right. Nothing was made.")
    sys.exit(1)


def start_from_folder(folder, name=None):
    folder = Path(folder)
    if not folder.is_dir():
        say(f"STOP: {folder} isn't a folder I can see.")
        sys.exit(2)
    files = photo_files(folder)
    if not files:
        say(f"STOP: no finished photos (JPEG, HEIC, PNG, TIFF) in {folder}.")
        sys.exit(2)
    h = posts.need_home()
    taken = sorted(t for t in ((exif_read.read(f) or {}).get("taken") for f in files[:200]) if t)
    when = taken[0] if taken else datetime.fromtimestamp(files[0].stat().st_mtime).isoformat()
    nm = posts.clean_name(name or posts.date_name([{"folders": [folder.name]}]))
    folder_name = posts.folder_name(nm, when)
    kit = h / posts.CONTENT_NAME / folder_name
    if kit.exists() and not (kit / ".kit").is_dir():
        say(f"STOP: there's already a folder in Content called \"{folder_name}\" that isn't a kit. Give this one another name.")
        sys.exit(6)
    if not kit.exists() and _kit_too_long(kit):
        _stop_kit_too_long()
    kit.mkdir(parents=True, exist_ok=True)
    first = {"name": nm, "date": when[:10], "folder": folder_name, "source": "folder", "made": datetime.now().isoformat(timespec="seconds")}

    def note(rec):
        if not rec:
            rec.update(first)
        rec["photos_dir"] = str(folder)
        rec["photos"] = [f.name for f in files]
    update_rec(kit, note)
    return kit


def start_from_night(night, shoot_id, folder=None, only_new=False):
    from where import locate
    import find_exports
    root, studio = locate(night)
    shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    s = next((x for x in shoots if x["id"] == shoot_id), None)
    if not s:
        say(f"STOP: no shoot {shoot_id} in that backup.")
        sys.exit(1)
    names = json.loads((studio / "names.json").read_text(encoding="utf-8")) if (studio / "names.json").exists() else {}
    name = names.get(shoot_id) or s.get("name") or s.get("suggested") or shoot_id
    if folder is None:
        remembered = studio_file.load().get("exports") or []
        _, _, found = find_exports.find(root, studio, shoot_id, remembered)
        if not found or not found[0].get("folder"):
            say("STOP: I couldn't find the edited photos for this shoot. Where did you export them? (exit 7)")
            sys.exit(7)
        folder = found[0]["folder"]
    folder = Path(folder)
    sh_folder = s.get("folder")
    folder_name = Path(sh_folder).name if sh_folder else posts.folder_name(name, s.get("start") or datetime.now().isoformat())
    h = posts.need_home()
    kit = h / posts.CONTENT_NAME / folder_name
    if only_new and kit.exists():
        if rec_path(kit).is_file():
            return kit
        if not unfinished(kit):
            say(f"STOP: there's already a folder in Content called \"{folder_name}\" that isn't a kit. Nothing was changed.")
            sys.exit(6)
    if not kit.exists() and _kit_too_long(kit):
        _stop_kit_too_long(night=True)
    kit.mkdir(parents=True, exist_ok=True)
    names_now = [f.name for f in photo_files(folder)]

    def note(rec):
        if not rec:
            rec.update({"name": name, "date": _shoot_day(find_exports, root, studio, shoot_id, s), "folder": folder_name, "source": "backup",
                        "made": datetime.now().isoformat(timespec="seconds")})
        rec.update({"night": str(night), "shoot_id": shoot_id, "photos_dir": str(folder), "photos": names_now})
    update_rec(kit, note)
    return kit


def unfinished(kit):
    try:
        inside = [n for n in os.listdir(kit) if n not in posts.SKIP_NAMES]
        if not inside:
            return True
        if inside != [".kit"] or (Path(kit) / ".kit").is_symlink():
            return False
        return all(n == "kit.lock" or n in posts.SKIP_NAMES or re.fullmatch(r"kit\.json\.\d+\.tmp", n) for n in os.listdir(Path(kit) / ".kit"))
    except OSError:
        return False


def _shoot_day(find_exports, root, studio, shoot_id, s):
    day = str(s.get("start") or "")[:10]
    if day:
        return day
    try:
        _, _, photos = find_exports.shoot_photos(root, studio, shoot_id)
        return min((str(p["taken"])[:10] for p in photos if p.get("taken")), default="")
    except (Exception, SystemExit):
        return ""


LIST_PREV = "sheet.prev.json"
LIST_WORDS = {
    "unread": "STOP: This post kit's photo list can't be read right now. Nothing was renumbered.",
    "busy": " Something else has it open. Try again in a moment.",
    "offer": " The list from the time before is kept and can be read ({n} photos): kit.py sheet \"{kit}\" --from-before goes back to it (a photo added since then may get another number; the list that can't be read is kept beside it).",
    "no_offer": " There is no list from the time before to go back to. Numbering the photos again from 1 is the only way on, and the picks, reels and designs of this shoot could then show other photos: only if they say so, kit.py sheet \"{kit}\" --number-again.",
    "not_needed": "STOP: This post kit's photo list reads fine, so nothing was changed. Run kit.py sheet without {flag}.",
    "changed": "STOP: This post kit's photo list couldn't be read while it was being made again. Nothing was renumbered. Try again in a moment.",
}


def list_state(kit):
    return _list_at(Path(kit) / ".kit" / "sheet.json")


def _list_at(p):
    state, d = record_file.look(p)
    return ("damaged", None) if state == "ok" and not isinstance(d.get("photos"), list) else (state, d)


def list_unread(kit):
    rec = _rec_or_none(kit)
    if is_vault(rec) or is_pointing(kit, rec):
        return False
    return record_file.cant_read(list_state(kit)[0])


def _list_way_on(kit, state, way):
    prev = Path(kit) / ".kit" / LIST_PREV
    if state in ("ok", "missing"):
        say(LIST_WORDS["not_needed"].format(flag="--from-before" if way == "before" else "--number-again"))
        return None
    if state == "busy":
        say(LIST_WORDS["unread"] + LIST_WORDS["busy"])
        return None
    was, d = _list_at(prev)
    if way == "before" and was == "ok":
        return "before", prev
    if way == "again" and was != "ok":
        return "again", None
    say(LIST_WORDS["unread"] + (LIST_WORDS["offer"].format(n=len(d["photos"]), kit=Path(kit).name) if was == "ok"
                                else LIST_WORDS["no_offer"].format(kit=Path(kit).name)))
    return None


def sheet(kit, quick=False, way=None):
    rec = load_rec(kit)
    if is_vault(rec):
        import vault
        try:
            res = vault.relist(kit, quick=quick)
        except vault.Trouble as e:
            say(f"STOP: {e}")
            return 1
        vault._say_relist(res)
        say(f"List: {kit / '.kit' / 'sheet.json'}")
        _photo_words_started(kit)
        return 0
    if is_pointing(kit, rec):
        import kit_points
        try:
            res = kit_points.relist(kit)
        except kit_points.Trouble as e:
            say(f"STOP: {e}")
            return 1
        n = res["rows"]
        say(f"{n} photo{'s' if n != 1 else ''} on the list, from this post kit's own record (its photos stay where they are)."
            + (f" New since the last list: {len(res['added'])}, numbered {res['added'][0]} to {res['added'][-1]}. Every other photo keeps its number."
               if res["added"] else ""))
        say(f"List: {kit / '.kit' / 'sheet.json'}")
        _photo_words_started(kit)
        return 0
    folder = photos_dir(kit, rec)
    args = [sys.executable, str(REEL_PY), "sheet", "--folder", str(folder), "--shoot", rec.get("name", kit.name)]
    if quick:
        args.append("--no-sheets")
    state, last = list_state(kit)
    before = kit / ".kit" / "sheet.json" if state == "ok" else None
    if state == "missing" and not way and _list_at(kit / ".kit" / LIST_PREV)[0] == "ok":
        before = kit / ".kit" / LIST_PREV
        last = _list_at(before)[1]
    if way or record_file.cant_read(state):
        got = _list_way_on(kit, state, way)
        if got is None:
            return 2
        before = got[1]
        last = _list_at(before)[1] if before else None
    if before:
        args += ["--before", str(before)]
    r = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace")
    say(r.stdout.strip())
    if r.returncode != 0:
        say(r.stderr.strip())
        return 2 if before and r.returncode == 2 and "Nothing was renumbered." in r.stdout else 1
    m = re.search(r"List: (.+)", r.stdout)
    if m and Path(m.group(1).strip()).exists():
        listing = json.loads(Path(m.group(1).strip()).read_text(encoding="utf-8"))
        if last and any(isinstance(x, dict) and type(x.get("n")) is int and x["n"] >= 1 and isinstance(x.get("file"), str)
                        and x["file"] for x in last["photos"]) and "added" not in listing:
            say(LIST_WORDS["changed"])
            return 2
        tmp = kit / ".kit" / f"sheet.json.{os.getpid()}.tmp"
        try:
            shutil.copyfile(m.group(1).strip(), tmp)
            _keep_list_before(kit)
            this_computer.replace(tmp, kit / ".kit" / "sheet.json")
        except record_file.Busy:
            _drop_scratch(tmp)
            say(LIST_WORDS["unread"] + LIST_WORDS["busy"])
            return 2
        except BaseException:
            _drop_scratch(tmp)
            raise
        count = len(listing["photos"])

        def note(r):
            r["numbered"] = count
        update_rec(kit, note)
    _photo_words_started(kit)
    return 0


def _keep_list_before(kit):
    p = Path(kit) / ".kit" / "sheet.json"
    state, _ = list_state(kit)
    if state == "missing":
        return
    if state == "busy":
        raise record_file.Busy(p)
    raw = p.read_bytes()
    if state == "ok":
        to = p.with_name(LIST_PREV)
        tmp = p.with_name(f"{LIST_PREV}.{os.getpid()}.tmp")
        try:
            tmp.write_bytes(raw)
            this_computer.replace(tmp, to)
        except BaseException:
            _drop_scratch(tmp)
            raise
        return
    with open(p.with_name(f"sheet.damaged-{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}.json"), "xb") as f:
        f.write(raw)


def _photo_words_started(kit):
    try:
        import photo_words
        photo_words.opened(kit)
    except (Exception, SystemExit):
        pass


def numbered(kit):
    p = kit / ".kit" / "sheet.json"
    if not p.exists():
        say("STOP: make the sheet first (kit.py sheet), so the picks have numbers.")
        sys.exit(2)
    if list_unread(kit):
        say("STOP: " + LIST_WORDS["unread"].strip())
        sys.exit(2)
    return {x["n"]: x for x in _vault_rows(kit, json.loads(p.read_text(encoding="utf-8"))["photos"])}


def parse_nums(s):
    return [int(x) for x in re.findall(r"\d+", s or "")]


def parse_reel(s):
    nums, marks = [], {}
    for n, m in re.findall(r"(\d+)([+-]?)", s or ""):
        nums.append(int(n))
        if m:
            marks[str(int(n))] = m
    return nums, marks


def reel_picks_text(rec):
    marks = rec.get("reel_marks") or {}
    return ",".join(f"{n}{marks.get(str(n), '') if marks.get(str(n)) in ('+', '-') else ''}" for n in rec.get("picks", {}).get("reel") or [])


_PC_IN_DOUBLE = set('$`"\\“”„')
_PC_IN_SINGLE = set("'‘’‚‛")


def _pc_arg(text):
    text = str(text)
    if not _PC_IN_DOUBLE.intersection(text):
        return f'"{text}"'
    if not _PC_IN_SINGLE.intersection(text):
        return f"'{text}'"
    return "'" + "".join(c + c if c in _PC_IN_SINGLE else c for c in text) + "'"


def _pc_both_ways(text):
    text = str(text)
    return bool(_PC_IN_DOUBLE.intersection(text) and _PC_IN_SINGLE.intersection(text))


REEL_EARLIER_KEPT = 12
MARKS_THEIRS = "reel_marks_theirs"


def theirs_from_now(known, marks, old_marks, earlier):
    return not known and bool(marks or old_marks or any(isinstance(t, str) and re.search(r"[+-]", t) for t in earlier or []))


def note_earlier_reel(rec, new_nums, new_marks):
    old = reel_picks_text(rec)
    if not old:
        return
    marks = new_marks or {}
    new = ",".join(f"{n}{marks.get(str(n), '') if marks.get(str(n)) in ('+', '-') else ''}" for n in new_nums)
    if old == new:
        return
    kept = [t for t in (rec.get("reel_earlier") if isinstance(rec.get("reel_earlier"), list) else []) if isinstance(t, str) and t != old]
    rec["reel_earlier"] = (kept + [old])[-REEL_EARLIER_KEPT:]


def set_picks(kit, singles, stories, carousel, reel, cover=None):
    by_n = numbered(kit)
    out = {}

    def note(rec):
        picks = rec.get("picks", {})
        for key, val in (("singles", singles), ("stories", stories), ("carousel", carousel), ("reel", reel), ("cover", cover)):
            if val is None:
                continue
            marks = None
            if key == "reel":
                ns, marks = parse_reel(val)
            else:
                ns = parse_nums(val)
            if key == "cover":
                ns = ns[:1]
            bad = [n for n in ns if n not in by_n]
            if bad:
                say(f"STOP: no photo numbered {bad[0]} on the sheet.")
                sys.exit(1)
            if key == "carousel" and len(ns) > CAROUSEL_MOST:
                say(f"STOP: Instagram allows up to {CAROUSEL_MOST} photos in a carousel, and this pick has {len(ns)}. Nothing was changed.")
                sys.exit(1)
            if key == "reel":
                if theirs_from_now(rec.get(MARKS_THEIRS), marks, rec.get("reel_marks"), rec.get("reel_earlier")):
                    rec[MARKS_THEIRS] = True
                note_earlier_reel(rec, ns, marks)
            picks[key] = ns
            if marks is not None:
                rec["reel_marks"] = marks
        rec["picks"] = picks
        out["picks"] = picks
    update_rec(kit, note)
    return out["picks"]


def cmd_picks(kit, a):
    reel, later = a.reel, None
    if a.for_reel and a.reel is None:
        say("STOP: --for-reel goes with --reel (the pick it is for). Nothing was changed."); return 1
    if a.reel is not None:
        import reel_page
        vid, why = reel_page.which_reel(kit, a.for_reel)
        if vid is None:
            say(f"STOP: {why} Nothing was changed."); return 1
        why = reel_page.no_photos_here(kit, vid)
        if why:
            say(f"STOP: {why} Nothing was changed."); return 1
        vs, cur = reel_page.reel_names(kit)
        if vid != "v1":
            by_n = numbered(kit)
            ns, _marks = parse_reel(a.reel)
            bad = [n for n in ns if n not in by_n]
            if bad:
                say(f"STOP: no photo numbered {bad[0]} on the sheet."); return 1
            if len(set(ns)) != len(ns):
                say("STOP: a photo is in that pick twice. Nothing was changed."); return 1
            if len(ns) > reel_page.MAX_PICKS:
                say("STOP: " + reel_page.OUR_WORDS["too_many"] + " Nothing was changed."); return 1
            reel, later = None, vid
        else:
            reel = reel_page.with_their_marks(kit, reel)
            before = reel_page.assistants_orders(kit, vid)
    p = set_picks(kit, a.singles, a.stories, a.carousel, reel, a.cover) if any(
        v is not None for v in (a.singles, a.stories, a.carousel, reel, a.cover)) else load_rec(kit).get("picks", {})
    shown = {k: len(v) for k, v in p.items() if v and not (later and k == "reel")}
    line = ", ".join(f"{k} {n}" for k, n in shown.items())
    if a.reel is not None and not later:
        try:
            import reel_page
            reel_page.assistant_picked(kit, "v1", before)
        except (Exception, SystemExit) as e:
            say(f"  (The reel page could not be set to the Assistant's pick just now: {e.__class__.__name__}. "
                "Pressing \"Let the Assistant choose\" on the page shows it.)")
    if later:
        import reel_page
        try:
            n, name = reel_page.set_assistant_pick(kit, later, a.reel)
        except ValueError as e:
            say(f"STOP: {e} The reel's pick was not changed."); return 1
        except arrange_busy() as e:
            say("STOP: this shoot's reel page is being written by something else right now. The reel's pick was not changed. Try again in a moment."); return 2
        except reel_page.RecordUnreadable as e:
            say(f"STOP: {reel_page.chat_words(kit, e)} The reel's pick was not changed."); return 2
        say("Picks: " + (line + ", " if line else "") + f"reel {n} (for \"{name}\", one of this shoot's {len(vs)} reels)")
        _say_photo_note(kit, later)
        return 0
    if a.reel is not None and len(vs) > 1:
        say("Picks: " + line + f" (the reel pick is for \"{next(v['name'] for v in vs if v['id'] == 'v1')}\", one of this shoot's {len(vs)} reels)")
        _say_photo_note(kit, "v1")
        return 0
    say("Picks: " + line)
    if a.reel is not None:
        _say_photo_note(kit, "v1")
    return 0


def _say_photo_note(kit, vid):
    try:
        import reel_page
        note = reel_page.photo_note(reel_page.as_reel(reel_page.load(kit), vid).get("saved"))
    except Exception:
        return
    if note:
        say("Their note for this reel's photos: " + " / ".join(note.splitlines()))
        say("The pick should hold only what that note allows (reel_page.py note prints it before you pick).")


def arrange_busy():
    import arrange
    return arrange.Busy


def size_of(p):
    got = pictures.size_of(p)
    if got or not pictures.use_sips():
        return got
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:
        return None


def _pad_rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


def place(tmp, dst):
    return this_computer.rename_new(Path(tmp), Path(dst))


def _finish_shape(tmp, dst, ok, replace):
    if ok and replace:
        this_computer.replace(tmp, dst)
        return True
    if ok and place(tmp, dst):
        return True
    try:
        if tmp.exists():
            tmp.unlink()
    except OSError:
        pass
    return bool(ok) and dst.is_file()


def shape(src, dst, box, how, pad=PAD_DARK, bias=TOP_BIAS, replace=False):
    W, H = box
    dst = Path(dst)
    tmp = _scratch(dst)
    size = size_of(src)
    if not size:
        return False
    w, h = size
    if how == "crop":
        scale = max(W / w, H / h)
    else:
        scale = min(W / w, H / h, 1.0)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    cut_y = max(0, nh - H) if how == "crop" else 0
    cut_x = max(0, nw - W) if how == "crop" else 0
    off_y, off_x = round(cut_y * bias), cut_x // 2
    if pictures.use_sips():
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "92", "--resampleHeightWidth", str(nh), str(nw)]
        if how == "crop" and (cut_y or cut_x):
            cmd += ["--cropOffset", str(off_y), str(off_x), "--cropToHeightWidth", str(H), str(W)]
        elif how == "pad":
            cmd += ["--padToHeightWidth", str(H), str(W), "--padColor", pad]
        cmd += [str(src), "--out", str(tmp)]
        try:
            r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
            ok = r.returncode == 0 and tmp.is_file() and tmp.stat().st_size > 0
        except OSError:
            ok = False
        return _finish_shape(tmp, dst, ok, replace)
    try:
        Image = pictures._pillow()
        im = pictures._open(src, 2 * max(nw, nh)) if Image is not None else None
        if im is None:
            return _finish_shape(tmp, dst, False, replace)
        icc = im.info.get("icc_profile")
        im = im.resize((nw, nh), pictures._const(Image, "Resampling", "LANCZOS"))
        if how == "crop" and (cut_y or cut_x):
            im = im.crop((off_x, off_y, off_x + W, off_y + H))
        elif how == "pad":
            bg = Image.new("RGB", (W, H), _pad_rgb(pad))
            bg.paste(im, ((W - nw) // 2, (H - nh) // 2))
            im = bg
        kw = {"quality": 92}
        if icc:
            kw["icc_profile"] = icc
        im.save(tmp, "JPEG", **kw)
        return _finish_shape(tmp, dst, True, replace)
    except Exception:
        return _finish_shape(tmp, dst, False, replace)


def fit(src, dst, box, pad=None):
    return shape(src, dst, box, "pad" if pad else "fit", pad or PAD_DARK, replace=True)


def single(src, dst):
    size = size_of(src)
    if not size:
        return False
    w, h = size
    if h > w * 1.05:
        return shape(src, dst, SINGLE, "crop")
    if w > h * WIDEST:
        return shape(src, dst, (1080, round(1080 / WIDEST)), "crop")
    return shape(src, dst, (1080, 1080), "fit")


def slide(src, dst, pad=PAD_WHITE):
    size = size_of(src)
    if not size:
        return False
    w, h = size
    if h > w * 1.05:
        return shape(src, dst, CAROUSEL, "crop")
    return shape(src, dst, CAROUSEL, "pad", pad)


SLIDE_NAME = re.compile(r"^Slide (\d\d) \((.+)\)\.jpg$")
MOVED = "moved.json"
LONGEST_STAMP = "0000-00-00 000000 99"


def _test_stop(name):
    if os.environ.get("ARRANGE_TEST_STOP") != name:
        return
    once = os.environ.get("ARRANGE_TEST_STOP_ONCE")
    if once:
        if os.path.exists(once):
            return
        Path(once).write_text(name, encoding="utf-8")
    os._exit(9)


def _nf(name):
    return unicodedata.normalize("NFC", name)


def _fold(name):
    return _nf(name).casefold()


def _listing(folder):
    try:
        return set(os.listdir(folder))
    except OSError:
        return set()


def _names(folder):
    return {_nf(n): n for n in _listing(folder)}


def _has(folder, name):
    return _nf(name) in _names(folder)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_whole(path, obj):
    _write_text_whole(path, json.dumps(obj, indent=1, ensure_ascii=False))


@contextlib.contextmanager
def _held(lock_file, wait):
    try:
        f = open(lock_file, "ab")
    except OSError:
        f = None
    got = "held"
    end = time.time() + wait
    while f is not None:
        mine = this_computer.try_lock(f)
        if mine:
            break
        if mine is False:
            if time.time() > end:
                got = False
                break
            time.sleep(0.05)
            continue
        f.close()
        f = None
    if f is None:
        got = "none"
    try:
        yield got
    finally:
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


REC_LOCK_WAIT = 10.0


def update_rec(kit, change):
    with _held(kit / ".kit" / "kit.lock", REC_LOCK_WAIT):
        rec = load_rec(kit)
        change(rec)
        save_rec(kit, rec)
        return rec


def mend(kit):
    kit = Path(kit)
    with _held(kit / ".kit" / "kit.lock", REC_LOCK_WAIT):
        rec, how = _look_rec(kit)
        if how == "ok":
            return "ok"
        if how == "none" and not any((kit / ".kit" / n).is_file() for n in ("sheet.json", "single-post", "vault.json", "kit-points.json")):
            return "none"
        if how == "busy":
            raise RecordUnread(kit, False)
        if how in ("damaged", "none"):
            rec = _fresh_rec(kit)
        there = rec_path(kit).exists()
        save_rec(kit, rec)
        return ("prev" if there else "prev_gone") if how == "prev" else "gone" if how == "none" else "fresh"


def _fresh_rec(kit):
    hid, folder = kit / ".kit", kit.name
    rec = {"name": folder, "date": None, "folder": folder, "source": "mended", "photos": [],
           "made": datetime.now().isoformat(timespec="seconds")}
    for pattern, order in ((r"^(\d{4})-(\d\d)-(\d\d)[ _-]+(.+)$", (1, 2, 3, 4)), (r"^(.+)[ _-]+(\d\d)-(\d\d)-(\d\d)$", (4, 2, 3, 1))):
        m = re.match(pattern, folder)
        if m:
            y, mo, d, name = (m.group(i) for i in order)
            try:
                rec["date"] = date(int(y) + (2000 if len(y) == 2 else 0), int(mo), int(d)).isoformat()
                rec["name"] = name
            except ValueError:
                pass
            break
    if (hid / "vault.json").is_file():
        return {"name": "My vault", "vault": True, "folder": folder, "source": "vault", "made": rec["made"]}
    if (hid / "single-post").is_file():
        rec["single"] = True
        import single_posts
        if (hid / "single-posts.json").is_file() or single_posts._marked(kit):
            rec["singles"] = True
    if (hid / "kit-points.json").exists():
        rec["points"] = True
    state, lst = record_file.look(hid / "sheet.json", dict, 0.0)
    if state == "ok" and not rec.get("points"):
        rows = [x for x in lst.get("photos") or [] if isinstance(x, dict) and isinstance(x.get("file"), str)]
        rec["photos"] = [Path(x["file"]).name for x in rows]
        rec["numbered"] = len(rows)
        at = lst.get("folder")
        if isinstance(at, str) and at and not (kit / "Photos").is_dir():
            rec["photos_dir"] = at
    if rec["date"] is None and state == "ok" and not rec.get("singles"):
        found = [Path(x["file"]) for x in lst.get("photos") or [] if isinstance(x, dict) and isinstance(x.get("file"), str)]
        taken = sorted(t for t in ((exif_read.read(f) or {}).get("taken") for f in found[:200] if f.is_file() and not this_computer.cloud_only(f)) if t)
        if taken:
            rec["date"] = str(taken[0])[:10]
    return rec


NAME_KEYS = ("shown_name", "shown_names_before")


def save_rec_keeping_name(kit, rec):
    with _held(kit / ".kit" / "kit.lock", 10.0):
        try:
            now = load_rec(kit)
        except (OSError, ValueError):
            now = None
        if isinstance(now, dict) and now:
            for key in NAME_KEYS:
                if key in now:
                    rec[key] = now[key]
                else:
                    rec.pop(key, None)
        save_rec(kit, rec)


def _pid_gone(pid):
    if pid <= 0:
        return False
    return this_computer.still_running(pid) is False


PART_NAME = re.compile(r"^\.part-(\d+)-")


def _sweep_parts(folder):
    for name in _listing(folder):
        m = PART_NAME.match(name)
        if not m:
            continue
        p = Path(folder) / name
        try:
            stale = _pid_gone(int(m.group(1))) or (this_computer.WINDOWS and time.time() - p.stat().st_mtime > 86400)
            if stale and p.is_file() and not p.is_symlink():
                p.unlink()
        except OSError:
            pass


def _sheet_or_none(kit):
    try:
        return {x["n"]: x for x in _vault_rows(kit, json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _moving(kit):
    older = kit / ".kit" / "slides-older"
    out = []
    for d in sorted(_listing(older)):
        try:
            j = json.loads((older / d / MOVED).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(j, dict) and j.get("state") == "moving":
            out.append(d)
    return out


def carousel_plan(kit, rec=None, nums=None):
    rec = rec if rec is not None else load_rec(kit)
    by_n = _sheet_or_none(kit)
    if not by_n:
        return {"ok": False, "why": "sheet", "photos": []}
    nums = list(nums if nums is not None else (rec.get("picks") or {}).get("carousel") or [])
    bad = [n for n in nums if n not in by_n]
    if bad:
        return {"ok": False, "why": "photo", "photos": bad}
    folder = photos_dir(kit, rec)
    wanted, src, n_of = [], {}, {}
    for i, n in enumerate(nums, 1):
        listed = Path(by_n[n]["file"])
        name = f"Slide {i:02d} ({listed.stem}).jpg"
        here = folder / listed.name
        wanted.append(name)
        if isinstance(by_n[n].get("kit"), str) or isinstance(by_n[n].get("kp"), str):
            src[name] = listed
        else:
            src[name] = here if here.is_file() else listed
        n_of[name] = n
    have = _names(kit / "Carousel")
    wanted_nf = {_nf(n) for n in wanted}
    ours = {_nf(x) for x in (rec.get("made_pieces") or {}).get("carousel") or []}
    stems = {_nf(Path(x["file"]).stem) for x in by_n.values()}
    aside = []
    for key in sorted(have):
        if key.startswith(".") or not key.endswith(".jpg") or key in wanted_nf or "(Canva)" in key:
            continue
        m = SLIDE_NAME.match(key)
        if key in ours or (m and m.group(2) in stems):
            aside.append(have[key])
    make = [n for n in wanted if _nf(n) not in have]
    staying = {_fold(a): a for a in have.values() if a not in aside}
    clash = [staying[_fold(n)] for n in make if _fold(n) in staying]
    return {"ok": True, "nums": nums, "wanted": wanted, "src": src, "n_of": n_of,
            "make": make, "aside": aside, "clash": clash, "moving": _moving(kit)}


def carousel_in_order(kit, nums):
    try:
        rec = load_rec(kit)
        plan = carousel_plan(kit, rec, nums)
        return bool(plan.get("ok") and nums and not plan["make"] and not plan["aside"] and not plan["moving"]
                    and list((rec.get("picks") or {}).get("carousel") or []) == list(nums)
                    and list((rec.get("made_pieces") or {}).get("carousel") or []) == plan["wanted"])
    except (OSError, ValueError, TypeError, KeyError):
        return False


def carousel_shown(kit, rec=None):
    rec = rec if rec is not None else load_rec(kit)
    car = kit / "Carousel"
    have = _names(car)
    sets = [x for x in (rec.get("laid_out") or []) if isinstance(x, dict)]
    cs = rec.get("carousel_set")
    if isinstance(cs, dict) and cs.get("kind") == "laid-out":
        sets = sets + [cs]
    in_sets = {_nf(str(n)) for x in sets for n in (x.get("files") or [])}
    listed = sorted((have[k] for k in have if k.lower().endswith(".jpg") and not k.startswith(".")),
                    key=lambda n: ("(Canva)" not in n, n))
    if isinstance(cs, dict) and cs.get("kind") == "laid-out" and cs.get("files"):
        mine = [_nf(str(n)) for n in cs["files"]]
        fetched = str(((rec.get("canva") or {}).get("fetched") or {}).get("Carousel") or "")
        if all(n in have for n in mine) and not (fetched and fetched > str(cs.get("shown") or cs.get("saved") or "")):
            return {"kind": "laid-out", "files": [car / have[n] for n in mine], "base": str(cs.get("base") or ""),
                    "others": len([n for n in listed if _nf(n) not in set(mine)]), "laid_out": 0,
                    "design": cs["design"] if isinstance(cs.get("design"), str) else None}
    plain = [n for n in listed if _nf(n) not in in_sets]
    return {"kind": "listing", "files": [car / n for n in plain], "base": "", "others": 0, "laid_out": len(listed) - len(plain)}


def carousel_files(kit, rec=None):
    return carousel_shown(kit, rec)["files"]


MAKE_PLAIN_STORIES = True


def stories_shown(kit, rec=None):
    rec = rec if rec is not None else load_rec(kit)
    folder = kit / "Stories"
    have = _names(folder)
    sets = [x for x in (rec.get("stories_laid_out") or []) if isinstance(x, dict)]
    cs = rec.get("stories_set")
    if isinstance(cs, dict) and cs.get("kind") == "laid-out":
        sets = sets + [cs]
    in_sets = {_nf(str(n)) for x in sets for n in (x.get("files") or [])}
    listed = sorted((have[k] for k in have if k.lower().endswith(".jpg") and not k.startswith(".")),
                    key=lambda n: ("(Canva)" not in n, n))
    if isinstance(cs, dict) and cs.get("kind") == "laid-out" and cs.get("files"):
        mine = [_nf(str(n)) for n in cs["files"]]
        fetched = str(((rec.get("canva") or {}).get("fetched") or {}).get("Stories") or "")
        if all(n in have for n in mine) and not (fetched and fetched > str(cs.get("shown") or cs.get("saved") or "")):
            return {"kind": "laid-out", "files": [folder / have[n] for n in mine], "base": str(cs.get("base") or ""),
                    "others": len([n for n in listed if _nf(n) not in set(mine)]), "laid_out": 0,
                    "design": cs["design"] if isinstance(cs.get("design"), str) else None}
    plain = [n for n in listed if _nf(n) not in in_sets]
    return {"kind": "listing", "files": [folder / n for n in plain], "base": "", "others": 0, "laid_out": len(listed) - len(plain)}


def canva_behind(rec):
    c = (rec.get("canva") or {}).get("carousel")
    if not isinstance(c, dict) or not c:
        return False
    if isinstance(c.get("picks"), list):
        return list(c["picks"]) != list((rec.get("picks") or {}).get("carousel") or [])
    changed, made = rec.get("carousel_changed"), c.get("made")
    if changed and made:
        return str(changed) > str(made)
    return bool(changed)


def _move_one(src, dst):
    in_src = _has(src.parent, src.name)
    in_dst = _has(dst.parent, dst.name)
    if in_src and in_dst:
        try:
            same = os.path.samefile(src, dst)
        except OSError:
            same = False
        if not same:
            return "clash"
        os.unlink(src)
        return "moved"
    if in_dst:
        return "there"
    if not in_src:
        return "gone"
    return "moved" if place(src, dst) else "clash"


def _undo_move(kit, stamp, j, blocked):
    older = kit / ".kit" / "slides-older" / stamp
    new = kit / ".kit" / "slides-new" / stamp
    car = kit / "Carousel"
    made_sums = j.get("made_sums") or {}
    to = j.get("aside_to") or {}
    for name in j.get("place") or []:
        if _has(car, name) and not _has(new, name):
            if made_sums.get(name) and _sha(car / name) == made_sums[name]:
                new.mkdir(parents=True, exist_ok=True)
                _move_one(car / name, new / name)
    left = []
    for name in j.get("aside") or []:
        if _move_one(older / to.get(name, name), car / name) == "clash":
            left.append(name)
    j["state"] = "undone"
    j["blocked_by"] = blocked
    j["left_aside"] = left
    j["finished"] = datetime.now().isoformat(timespec="seconds")
    _write_whole(older / MOVED, j)
    return {"undone": True, "blocked": blocked, "left": left}


def _finish_move(kit, stamp):
    older = kit / ".kit" / "slides-older" / stamp
    new = kit / ".kit" / "slides-new" / stamp
    car = kit / "Carousel"
    j = json.loads((older / MOVED).read_text(encoding="utf-8"))
    sums = j.get("sums") or {}
    made_sums = j.get("made_sums") or {}
    gone = list(j.get("gone") or [])
    differs = list(j.get("differs") or [])
    to = dict(j.get("aside_to") or {})
    for i, name in enumerate(j.get("aside") or []):
        got = _move_one(car / name, older / to.get(name, name))
        if got == "clash":
            k = 2
            while _has(older, f"{Path(name).stem} ({k}).jpg"):
                k += 1
            to[name] = f"{Path(name).stem} ({k}).jpg"
            j["aside_to"] = to
            _write_whole(older / MOVED, j)
            got = _move_one(car / name, older / to[name])
        if got == "gone":
            if name not in gone:
                gone.append(name)
            continue
        if got == "clash":
            raise OSError(f"could not set {name} aside")
        if sums.get(name) and name not in differs and _sha(older / to.get(name, name)) != sums[name]:
            differs.append(name)
        if i == 0:
            _test_stop("mid-aside")
    _test_stop("after-aside")
    for i, name in enumerate(j.get("place") or []):
        got = _move_one(new / name, car / name)
        if got == "there" and made_sums.get(name) and _sha(car / name) != made_sums[name]:
            got = "clash"
        if got in ("clash", "gone"):
            j["gone"], j["differs"] = gone, differs
            in_way = _names(car).get(_nf(name)) or next((a for a in _listing(car) if _fold(a) == _fold(name)), name)
            return _undo_move(kit, stamp, j, in_way if got == "clash" else "")
        if i == 0:
            _test_stop("mid-place")
    _test_stop("after-place")
    wanted = list(j.get("wanted") or [])
    changed = bool(j.get("place") or j.get("aside"))
    theirs = _theirs_in_move(kit, stamp, dict(j, gone=gone, differs=differs, aside_to=to))

    def note(rec):
        note_theirs(rec, theirs)
        made = dict(rec.get("made_pieces") or {})
        made["carousel"] = wanted
        rec["made_pieces"] = made
        if changed:
            rec["carousel_changed"] = datetime.now().isoformat(timespec="seconds")
            if isinstance(rec.get("carousel_set"), dict) and rec["carousel_set"].get("kind") == "laid-out":
                rec["carousel_set"] = {"kind": "plain", "at": rec["carousel_changed"]}

    update_rec(kit, note)
    _test_stop("after-record")
    write_page(kit)
    _refresh_posting(kit)
    j["state"] = "done"
    j["gone"], j["differs"] = gone, differs
    j["finished"] = datetime.now().isoformat(timespec="seconds")
    _write_whole(older / MOVED, j)
    try:
        os.rmdir(new)
    except OSError:
        pass
    return None


SET_ASIDE = "set_aside_theirs"
ASIDE_ROOTS = {"slides-older": "Carousel", "canva-older": ""}
ASIDE_WORDS = {
    "said": ("{n} of the files set aside {was} not the Assistant's own work (a slide they had changed, or a file of theirs): {names}. "
             "Tell them, and ask whether they want {it} back: kit.py set-aside \"{kit}\" --bring-back \"{first}\"."),
    "page": {1: " One file you had changed or added yourself was set aside, not deleted. Tell the Assistant if you want it back.",
             2: " {n} files you had changed or added yourself were set aside, not deleted. Tell the Assistant if you want them back."},
    "none": "Nothing of theirs is set aside in this post kit.",
    "head": "Theirs, set aside in \"{kit}\":",
    "row": "  \"{name}\", from {folder}, {when}{more}",
    "row_back": "; put back as \"{back}\"",
    "row_gone": "; no longer in the hidden folder",
    "unsure": "Set aside too, and I can't tell whether they changed {them} ({they} from before that was kept track of): {names}.",
    "ours": "{n} of the Assistant's own earlier file{s} {is_} set aside there as well.",
    "no_such": "STOP: nothing called \"{name}\" is set aside in this post kit. Nothing was changed.",
    "already": "\"{name}\" is back already: \"{back}\" in {folder}. Nothing was changed.",
    "moving": "STOP: this post kit's slides are part way through a change. Run kit.py build \"{kit}\" first. Nothing was changed.",
    "busy": "STOP: this post kit's slides are being changed right now. Nothing was changed. Try again in a moment.",
    "long": "STOP: the name it would get is too long for this {computer}. Nothing was changed.",
    "trouble": "STOP: it couldn't be put back ({why}). Nothing was lost.",
    "back": ("Put back: \"{back}\" in {folder}. It has a name of its own, so a new order or a fresh export leaves it where it is; "
             "while it is in that folder the post kit shows it with the others."),
}


def aside_words(kit, names, page=False):
    n = len(names)
    if not n:
        return ""
    if page:
        return ASIDE_WORDS["page"][1 if n == 1 else 2].format(n=n)
    shown = ", ".join(f'"{x}"' for x in names[:6]) + (f" and {n - 6} more" if n > 6 else "")
    return ASIDE_WORDS["said"].format(n=n, was="was" if n == 1 else "were", names=shown, it="it" if n == 1 else "any of them", kit=kit.name, first=names[0])


def note_theirs(rec, rows):
    if not rows:
        return
    have = [x for x in rec.get(SET_ASIDE) or [] if isinstance(x, dict)]
    rec[SET_ASIDE] = have + [r for r in rows if not any(x.get("kept") == r["kept"] for x in have)]


def aside_from_a_stop(kit, rec):
    coming = (rec.get("canva") or {}).get("coming") if isinstance(rec.get("canva"), dict) else None
    rows = [x for c in (coming.values() if isinstance(coming, dict) else []) if isinstance(c, dict) and isinstance(c.get("aside"), list) for x in c["aside"]]
    return [x for x in rows if isinstance(x, dict) and isinstance(x.get("kept"), str) and isinstance(x.get("name"), str)
            and (kit / ".kit" / x["kept"]).is_file()]


def _theirs_on_record(kit):
    try:
        rec = load_rec(kit)
        got = rec.get(SET_ASIDE)
        late = aside_from_a_stop(kit, rec)
    except (OSError, ValueError):
        return []
    if late:
        got = got if isinstance(got, list) else []
        got = got + [x for x in late if not any(isinstance(y, dict) and y.get("kept") == x["kept"] for y in got)]
    return [x for x in got if isinstance(x, dict) and isinstance(x.get("kept"), str) and isinstance(x.get("name"), str)] if isinstance(got, list) else []


def theirs_last_time(kit):
    last = max(_listing(kit / ".kit" / "slides-older"), default="")
    return [x["name"] for x in _theirs_on_record(kit) if last and x["kept"].startswith(f"slides-older/{last}/") and not x.get("back")]


def _journals(kit):
    older = kit / ".kit" / "slides-older"
    out = []
    for d in sorted(_listing(older)):
        try:
            j = json.loads((older / d / MOVED).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(j, dict):
            out.append((d, j))
    return out


def _slides_made(kit):
    out = {}
    for _, j in _journals(kit):
        for name, sha in (j.get("made_sums") or {}).items():
            out.setdefault(_nf(name), set()).add(sha)
    return out


def _theirs_in_move(kit, stamp, j):
    older = kit / ".kit" / "slides-older" / stamp
    names = [n for n in j.get("aside") or [] if n not in (j.get("gone") or [])]
    made = _slides_made(kit) if names else {}
    out = []
    for name in names:
        kept = older / (j.get("aside_to") or {}).get(name, name)
        if _nf(name) not in made or not _has(older, kept.name):
            continue
        sha = _sha(kept) if name in (j.get("differs") or []) or not (j.get("sums") or {}).get(name) else j["sums"][name]
        if sha not in made[_nf(name)]:
            out.append({"name": name, "kept": f"slides-older/{stamp}/{kept.name}", "from": "Carousel",
                        "when": datetime.now().isoformat(timespec="seconds"), "sha256": sha})
    return out


def set_aside_rows(kit):
    rows = [dict(x, whose="theirs", there=(kit / ".kit" / x["kept"]).is_file()) for x in _theirs_on_record(kit)]
    seen = {_nf(r["kept"]) for r in rows}
    made = _slides_made(kit)
    try:
        sums = (load_rec(kit).get("canva") or {}).get("sums") or {}
    except (OSError, ValueError, AttributeError):
        sums = {}
    canva = {s for names in sums.values() if isinstance(names, dict) for shas in names.values() for s in (shas if isinstance(shas, list) else [])}
    for root, folder in ASIDE_ROOTS.items():
        for d in sorted(_listing(kit / ".kit" / root)):
            here = kit / ".kit" / root / d
            try:
                back = {v: k for k, v in (json.loads((here / MOVED).read_text(encoding="utf-8")).get("aside_to") or {}).items()}
            except (OSError, ValueError, AttributeError):
                back = {}
            for f in sorted(_listing(here)):
                kept = f"{root}/{d}/{f}"
                if f == MOVED or f.startswith(".") or _nf(kept) in seen or not (here / f).is_file():
                    continue
                name = back.get(f, f)
                try:
                    sha = _sha(here / f)
                except OSError:
                    continue
                if folder:
                    whose = "unsure" if _nf(name) not in made else "ours" if sha in made[_nf(name)] else "theirs"
                else:
                    whose = "ours" if sha in canva else "unsure"
                rows.append({"name": name, "kept": kept, "from": folder or d.split(" ")[0], "sha256": sha, "whose": whose, "there": True,
                             "when": datetime.fromtimestamp((here).stat().st_mtime).isoformat(timespec="seconds")})
    return sorted(rows, key=lambda r: str(r.get("when") or ""), reverse=True)


def set_aside(kit):
    rows = set_aside_rows(kit)
    theirs = [r for r in rows if r["whose"] == "theirs"]
    unsure = [r["name"] for r in rows if r["whose"] == "unsure"]
    ours = sum(1 for r in rows if r["whose"] == "ours")
    say(ASIDE_WORDS["head"].format(kit=kit.name) if theirs else ASIDE_WORDS["none"])
    twice = [_nf(r["name"]) for r in theirs]
    for r in theirs:
        more = (ASIDE_WORDS["row_back"].format(back=r["back"]) if r.get("back") else "" if r["there"] else ASIDE_WORDS["row_gone"])
        if twice.count(_nf(r["name"])) > 1:
            more += f"  (--bring-back \"{r['kept']}\")"
        say(ASIDE_WORDS["row"].format(name=r["name"], folder=r["from"], when=str(r.get("when") or "")[:16].replace("T", " "), more=more))
    if unsure:
        one = len(unsure) == 1
        say(ASIDE_WORDS["unsure"].format(them="it" if one else "them", they="it is" if one else "they are",
                                         names=", ".join(f'"{n}"' for n in unsure[:12]) + (f" and {len(unsure) - 12} more" if len(unsure) > 12 else "")))
    if ours:
        say(ASIDE_WORDS["ours"].format(n=ours, s="" if ours == 1 else "s", is_="is" if ours == 1 else "are"))
    return 0


def _back_name(folder, name):
    p = Path(name)
    stem = re.sub(r"\s*\(Canva\)", "", p.stem, flags=re.I).strip() + " yours"
    taken = {_fold(n) for n in _listing(folder)}
    out, k = stem + p.suffix, 2
    while _fold(out) in taken:
        out, k = f"{stem} {k}{p.suffix}", k + 1
    return out


def bring_back(kit, name):
    with _held(hidden(kit) / "slides.lock", REC_LOCK_WAIT) as mine:
        if not mine:
            say(ASIDE_WORDS["busy"])
            return 1
        if _moving(kit):
            say(ASIDE_WORDS["moving"].format(kit=kit.name))
            return 1
        rows = set_aside_rows(kit)
        hits = ([r for r in rows if _nf(r["kept"]) == _nf(name)]
                or [r for whose in ("theirs", "unsure", "ours") for r in rows if r["whose"] == whose and _fold(r["name"]) == _fold(name)])
        if not hits:
            say(ASIDE_WORDS["no_such"].format(name=name))
            return 2
        r = hits[0]
        folder, src = kit / r["from"], kit / ".kit" / r["kept"]
        back = None
        if r["there"]:
            back = next((f for f in sorted(_listing(folder)) if this_computer.drop_old_name(src, folder / f)), None)
        else:
            back = next((f for f in sorted(_listing(folder)) if f == r.get("back")), None) or next(
                (f for f in sorted(_listing(folder)) if " yours" in f and (folder / f).is_file() and _sha(folder / f) == r.get("sha256")), None)
            if back is None:
                say(ASIDE_WORDS["no_such"].format(name=name))
                return 2
        try:
            if back is None:
                folder.mkdir(exist_ok=True)
                back = _back_name(folder, r["name"])
                if _too_long(shown=[folder / back]):
                    say(ASIDE_WORDS["long"].format(computer=this_computer.COMPUTER))
                    return 1
                if not place(src, folder / back):
                    say(ASIDE_WORDS["busy"])
                    return 1
                _test_stop("after-bring-back")
                said = ASIDE_WORDS["back"].format(back=back, folder=r["from"])
            else:
                said = ASIDE_WORDS["already"].format(name=r["name"], back=back, folder=r["from"])

            def note(rec):
                note_theirs(rec, [{k: r.get(k) for k in ("name", "kept", "from", "when", "sha256")}])
                for x in rec[SET_ASIDE]:
                    if x.get("kept") == r["kept"]:
                        x["back"] = back
            if r.get("back") != back:
                update_rec(kit, note)
                write_page(kit)
                _refresh_posting(kit)
        except OSError as e:
            say(ASIDE_WORDS["trouble"].format(why=_plain_os(e)))
            return 1
    say(said)
    return 0


MAKING_YOUNG = 600.0


def _clear_making(kit, sure=True, only=None):
    root = kit / ".kit" / "slides-new"
    moving = set(_moving(kit))
    for d in sorted(_listing(root)):
        folder = root / d
        if d in moving or folder.is_symlink() or not folder.is_dir() or (only is not None and d != only):
            continue
        if only is None and not sure:
            try:
                if time.time() - folder.stat().st_mtime < MAKING_YOUNG:
                    continue
            except OSError:
                continue
        for name in _listing(folder):
            p = folder / name
            if (SLIDE_NAME.match(_nf(name)) or PART_NAME.match(name)) and p.is_file() and not p.is_symlink():
                try:
                    p.unlink()
                except OSError:
                    pass
        try:
            os.rmdir(folder)
        except OSError:
            pass


def _refresh_posting(kit):
    try:
        import posting_queue as pq
        return pq.refresh_kit_carousel(kit)
    except (Exception, SystemExit):
        return False


SLIDES_WAIT = 120.0


def _plain_os(e):
    if isinstance(e, RecordUnread):
        return REC_WORDS["why"]
    winerror = getattr(e, "winerror", None) if this_computer.WINDOWS else None
    if isinstance(e, this_computer.HeldOpen) or winerror in (32, 33):
        return ("another program has one of these pictures open (a photo viewer, or a folder window showing it), "
                "so close that first")
    if winerror == 5:
        return ("another program may have one of this kit's files open (a photo viewer, or a folder window showing "
                "it), so close that first; if nothing has, a folder in this kit can't be written to")
    if e.errno == errno.ENOSPC:
        return "the drive is full"
    if e.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        return "a folder in this kit can't be written to"
    if e.errno in (errno.ENOENT, errno.ENOTDIR, errno.EIO, errno.ENXIO):
        return "the kit's folder can't be reached (is the drive plugged in?)"
    return "the drive refused (" + (e.strerror or e.__class__.__name__).lower() + ")"


def rebuild_carousel(kit, nums=None, say_status=None, take=None):
    blank = {"state": "problem", "count": 0, "made": 0, "aside": 0}
    try:
        lock_file = hidden(kit) / "slides.lock"
    except OSError as e:
        return dict(blank, why="write", detail=_plain_os(e))
    with _held(lock_file, SLIDES_WAIT) as mine:
        if not mine:
            return dict(blank, why="busy")
        known = {x["kept"] for x in _theirs_on_record(kit)}
        try:
            res = _rebuild_carousel(kit, nums, say_status, sure=(mine == "held"))
        except OSError as e:
            try:
                moving = bool(_moving(kit)) or not (kit / ".kit").is_dir()
            except OSError:
                moving = True
            return dict(blank, why="move" if moving else "write", detail=_plain_os(e))
        theirs = [x["name"] for x in _theirs_on_record(kit) if x["kept"] not in known]
        if theirs:
            res["theirs"] = theirs
        if take is not None and res["state"] in ("done", "same"):
            take()
        return res


def _rebuild_carousel(kit, nums=None, say_status=None, sure=True):
    out = {"state": "same", "count": 0, "made": 0, "aside": 0}
    finished = 0
    undone = None
    plan = carousel_plan(kit, None, nums)
    if not plan.get("ok") and plan.get("why") == "sheet":
        return dict(out, state="problem", why="sheet")
    older_root = kit / ".kit" / "slides-older"
    for stamp in _moving(kit):
        got = _finish_move(kit, stamp)
        if got:
            undone = got
        finished += 1
    _clear_making(kit, sure)
    rec = load_rec(kit)
    if is_vault(rec):
        import vault
        order = list(nums if nums is not None else (rec.get("picks") or {}).get("carousel") or [])
        got = vault.use(kit, [n for n in order if type(n) is int])
        if not got["ok"]:
            return dict(out, state="problem", why="vault", detail=got["words"], photos=[x["n"] for x in got["stuck"] if type(x.get("n")) is int])
    if is_pointing(kit, rec):
        import kit_points
        order = list(nums if nums is not None else (rec.get("picks") or {}).get("carousel") or [])
        got = kit_points.check(kit, numbers=[n for n in order if type(n) is int], vnames=[])
        if not got["ok"]:
            return dict(out, state="problem", why="points", detail=got["words"], photos=[x["n"] for x in got["stuck"] if type(x.get("n")) is int])
    plan = carousel_plan(kit, rec, nums)
    if not plan.get("ok"):
        return dict(out, state="problem", why=plan.get("why"), photos=plan.get("photos") or [])
    wanted = plan["wanted"]
    out["count"] = len(wanted)
    if not wanted:
        return dict(out, state="none")
    if not plan["make"] and not plan["aside"]:
        if list((rec.get("made_pieces") or {}).get("carousel") or []) != wanted:
            def note(r):
                made = dict(r.get("made_pieces") or {})
                made["carousel"] = wanted
                r["made_pieces"] = made
            update_rec(kit, note)
            write_page(kit)
            finished += 1
        return dict(out, state="done" if finished else "same")
    if plan["clash"]:
        return dict(out, state="problem", why="clash", files=plan["clash"], put_back=bool(undone), left=(undone or {}).get("left") or [])
    need = plan["make"]
    ready, words = pictures.ready() if need else (True, "")
    if not ready:
        return dict(out, state="problem", why="tools", detail=words)
    run = kit / ".kit" / "slides-new" / LONGEST_STAMP
    aside_to = kit / ".kit" / "slides-older" / LONGEST_STAMP
    long_shown = [name for name in need if _too_long(shown=[kit / "Carousel" / name])]
    if long_shown:
        return dict(out, state="problem", why="long", photos=[plan["n_of"][name] for name in long_shown], files=long_shown)
    long_own = ([name for name in need if _too_long(own=[run / name, _scratch(run / name)])]
                + [name for name in plan["aside"] if _too_long(own=[aside_to / f"{Path(name).stem} (99).jpg"])])
    if long_own:
        return dict(out, state="problem", why="long", deep=True,
                    photos=[plan["n_of"][name] for name in long_own if name in plan["n_of"]], files=long_own)
    cant = [plan["n_of"][name] for name in need if not plan["src"][name].is_file() or not size_of(plan["src"][name])]
    if cant:
        first = next(plan["src"][name] for name in need if plan["n_of"][name] == cant[0])
        why_not = pictures.why_not(first) if first.is_file() else None
        return dict(out, state="problem", why="photo", photos=cant, **({"detail": why_not} if why_not else {}))
    stamp = datetime.now().strftime("%Y-%m-%d %H%M%S")
    k = 1
    while (kit / ".kit" / "slides-new" / stamp).exists() or (older_root / stamp).exists():
        k += 1
        stamp = datetime.now().strftime("%Y-%m-%d %H%M%S") + f" {k}"
    new = kit / ".kit" / "slides-new" / stamp
    hidden(kit)
    new.mkdir(parents=True)
    pad = rec.get("slide_background", PAD_WHITE)
    done = [0]

    def make(name):
        ok = slide(plan["src"][name], new / name, pad)
        done[0] += 1
        if say_status:
            say_status(done[0], len(need))
        return name, ok

    failed = []
    if need:
        with ThreadPoolExecutor(max_workers=4) as ex:
            for name, ok in ex.map(make, need):
                if not ok or not _has(new, name):
                    failed.append(plan["n_of"][name])
    if failed:
        _clear_making(kit, only=stamp)
        first = next(plan["src"][name] for name in need if plan["n_of"][name] == failed[0])
        why_not = pictures.why_not(first)
        return dict(out, state="problem", why="make", photos=failed, **({"detail": why_not} if why_not else {}))
    _test_stop("after-make")
    car = kit / "Carousel"
    car.mkdir(exist_ok=True)
    older = older_root / stamp
    older.mkdir(parents=True)
    journal = {"state": "moving", "aside": plan["aside"], "place": need, "wanted": wanted, "picks": plan["nums"],
               "picks_before": list((rec.get("picks") or {}).get("carousel") or []),
               "sums": {name: _sha(car / name) for name in plan["aside"]},
               "made_sums": {name: _sha(new / name) for name in need},
               "at": datetime.now().isoformat(timespec="seconds")}
    _write_whole(older / MOVED, journal)
    _test_stop("after-journal")
    got = _finish_move(kit, stamp)
    if got:
        _clear_making(kit, only=stamp)
        if got.get("blocked"):
            return dict(out, state="problem", why="clash", files=[got["blocked"]], put_back=True, left=got.get("left") or [])
        return dict(out, state="problem", why="redo", left=got.get("left") or [])
    return dict(out, state="done", made=len(need), aside=len(plan["aside"]))


def carousel_trouble(res):
    why, photos = res.get("why"), res.get("photos") or []
    which = "photo " + ", ".join(str(n) for n in photos) if photos else "a photo"
    more = f" {res['detail']}" if res.get("detail") and why in ("photo", "make") else ""
    if why == "photo":
        return f"(could not make the carousel slides: {which} can't be read right now. The Carousel folder was left as it was.{more})"
    if why == "make":
        return f"(could not make the carousel slides: {which} couldn't be sized. The Carousel folder was left as it was.{more})"
    if why == "long" and res.get("deep"):
        return (f"(could not make the carousel slides: this kit's folder sits too deep in folders for the slides to be made "
                f"on this {this_computer.COMPUTER}. The new slides are made, and the earlier ones set aside, in the kit's "
                f"hidden folder first, under longer names than the ones in the Carousel folder, and {LONG_WORDS}. The "
                "Carousel folder was left as it was. A shorter name for this kit's folder, shorter photo names, or the "
                f"{brand.short()} folder nearer the top of the drive puts it right.)")
    if why == "long":
        return (f"(could not make the carousel slides: the slide for {which} would have a name too long for this "
                f"{this_computer.COMPUTER} to open: {LONG_WORDS}. The Carousel folder was left as it was. Shorter photo "
                "names, or a shorter name for this kit's folder, put it right.)")
    if why == "tools":
        return f"(could not make the carousel slides: {res.get('detail') or 'pictures cannot be made on this computer yet.'} The Carousel folder was left as it was.)"
    if why == "sheet":
        return "(could not make the carousel slides: the numbered list can't be read. The Carousel folder was left as it was.)"
    if why == "vault":
        return f"(could not make the carousel slides: {res.get('detail') or 'a photo the vault points at cannot be used right now.'} The Carousel folder was left as it was.)"
    if why == "points":
        return f"(could not make the carousel slides: {res.get('detail') or 'a photo of this post kit cannot be reached right now.'} The Carousel folder was left as it was.)"
    if why == "busy":
        return "(the carousel's slides are being changed by something else right now. Nothing was changed; try again in a moment.)"
    if why == "write":
        return f"(could not make the carousel slides: {res.get('detail') or 'the drive refused'}. The Carousel folder was left as it was.)"
    if why == "clash":
        files = ", ".join(f'"{n}"' for n in res.get("files") or []) or "a file"
        left = res.get("left") or []
        if res.get("put_back"):
            return (f"(could not change the carousel slides: {files} is in the Carousel folder under a name a new slide needs. "
                    "The earlier slides were put back, so the Carousel folder is as it was" +
                    (f", except {len(left)} earlier slide{'s' if len(left) != 1 else ''} whose name had been taken, kept in the kit's hidden folder (.kit/slides-older)" if left else "") +
                    ". Ask them to rename or move that file, then run this again.)")
        return (f"(could not make the carousel slides: {files} in the Carousel folder has a name a new slide needs "
                "(this drive takes capital and small letters for the same). The Carousel folder was left as it was. "
                "Ask them to rename or move that file, then run this again.)")
    if why == "redo":
        return ("(the carousel's slides were not changed: a slide that had just been made was no longer in the kit's hidden folder "
                "when it was needed. The earlier slides were put back, so the Carousel folder is as it was. Run this again.)")
    return f"(the carousel's slides were not finished: {res.get('detail') or 'something was in the way'}. Nothing was lost; run this again to finish.)"


def build(kit):
    rec = load_rec(kit)
    picks = rec.get("picks", {})
    if not picks:
        say("STOP: no picks yet (kit.py picks).")
        return 2
    cover_n = picks.get("cover") or (picks.get("reel") or [None])[:1]
    cover_n = cover_n[0] if isinstance(cover_n, list) else cover_n
    if is_vault(rec):
        import vault
        wanted = [n for key in ("carousel", "singles", "stories", "reel") for n in (picks.get(key) or []) if type(n) is int]
        if type(cover_n) is int:
            wanted.append(cover_n)
        got = vault.use(kit, sorted(set(wanted)))
        if not got["ok"]:
            say(f"STOP: {got['words']} Nothing was made.")
            return 2
    if is_pointing(kit, rec):
        import kit_points
        wanted = [n for key in ("carousel", "singles", "stories", "reel") for n in (picks.get(key) or []) if type(n) is int]
        if type(cover_n) is int:
            wanted.append(cover_n)
        got = kit_points.check(kit, numbers=sorted(set(wanted)), vnames=[])
        if not got["ok"]:
            say(f"STOP: {got['words']} Nothing was made.")
            return 2
    by_n = numbered(kit)
    made = {}
    ready, words = pictures.ready()
    if not ready:
        say(f"STOP: {words} Nothing was made.")
        return 1
    planned = [kit / key.capitalize() / f"{prefix} {i:02d} ({Path(by_n[n]['file']).stem}).jpg"
               for key, prefix in (("singles", "Single"), ("stories", "Story"))
               for i, n in enumerate(picks.get(key) or [], 1) if n in by_n]
    if cover_n:
        planned += [kit / "Covers" / "Reel cover.jpg", kit / "Covers" / "Reel cover, as the grid shows it.jpg"]
    names = [p.name for p in planned if _too_long(shown=[p])]
    if names:
        say(f"STOP: {len(names)} of this kit's pictures would have a name too long for this {this_computer.COMPUTER} to "
            f"open (\"{names[0]}\"" + (f" and {len(names) - 1} more" if len(names) > 1 else "") + f"): {LONG_WORDS}. "
            "Shorter photo names, or a shorter name for this kit's folder, put it right. Nothing was made.")
        return 1
    names = [p.name for p in planned if _too_long(own=[_scratch(p)])]
    if names:
        say(f"STOP: this kit's folder sits too deep in folders for its pictures to be made on this {this_computer.COMPUTER} "
            f"(\"{names[0]}\"" + (f" and {len(names) - 1} more" if len(names) > 1 else "") + "): each picture is made "
            f"first under a slightly longer working name, and {LONG_WORDS}. Shorter photo names, a shorter name for this "
            f"kit's folder, or the {brand.short()} folder nearer the top of the drive puts it right. Nothing was made.")
        return 1
    car = rebuild_carousel(kit) if picks.get("carousel") else None
    makers = {"singles": (lambda a, b: single(a, b), "Single"),
              "stories": (lambda a, b: shape(a, b, STORY, "pad", PAD_DARK), "Story")}
    for key, (maker, prefix) in makers.items():
        ns = picks.get(key) or []
        if not ns or (key == "stories" and not MAKE_PLAIN_STORIES):
            continue
        out = kit / key.capitalize()
        out.mkdir(exist_ok=True)
        _sweep_parts(out)
        files = []
        for i, n in enumerate(ns, 1):
            src = Path(by_n[n]["file"])
            dst = out / f"{prefix} {i:02d} ({src.stem}).jpg"
            if dst.exists() or maker(src, dst):
                files.append(dst.name)
            else:
                why_not = pictures.why_not(src) if src.is_file() else None
                say(f"(could not size {src.name} for {key})" + (f" {why_not}" if why_not else ""))
        made[key] = files
    if cover_n:
        out = kit / "Covers"
        out.mkdir(exist_ok=True)
        _sweep_parts(out)
        src = Path(by_n[cover_n]["file"])
        full, grid = out / "Reel cover.jpg", out / "Reel cover, as the grid shows it.jpg"
        ok = (full.exists() or shape(src, full, COVER, "crop")) and (grid.exists() or shape(full, grid, GRID, "crop", bias=0.5))
        if not ok:
            failed = full if full.exists() else src
            why_not = pictures.why_not(failed) if failed.is_file() else None
            if why_not:
                say(f"(could not make the reel cover from {src.name}) {why_not}")
        made["covers"] = [full.name, grid.name] if ok else []
    def note(r):
        r["made_pieces"] = {**r.get("made_pieces", {}), **made}
        r["built"] = datetime.now().isoformat(timespec="seconds")

    rec = update_rec(kit, note)
    lines = {k: f"{k.capitalize()}: {len(fs)} made." for k, fs in made.items()}
    if car is not None:
        if car["state"] == "problem":
            lines["carousel"] = carousel_trouble(car)
        else:
            lines["carousel"] = f"Carousel: {car['count']} made." + (
                f" ({car['aside']} earlier slide{'s' if car['aside'] != 1 else ''} set aside in the kit's hidden folder, not deleted.)" if car.get("aside") else "")
    for k in ("singles", "carousel", "stories", "covers"):
        if k in lines:
            say(lines[k])
    if car and car.get("theirs"):
        say(aside_words(kit, car["theirs"]))
    if picks.get("reel") and is_pointing(kit, rec):
        say("Reel: the pick is saved; the reel is made on the reel page (parts/reel-page.md, \"The reel's page\").")
    elif picks.get("reel"):
        if this_computer.WINDOWS:
            vals = [Path(photos_dir(kit, rec)).as_posix(), rec.get("name")]
            if rec.get("night"):
                vals += [Path(rec["night"]).as_posix(), rec["shoot_id"]]
            say(REEL_LINE + _pc_arg(reel_picks_text(rec))
                + f" --folder {_pc_arg(vals[0])}" + (f" --shoot {_pc_arg(vals[1])}" if vals[1] else "")
                + (f" --night {_pc_arg(vals[2])} --shoot-id {_pc_arg(vals[3])}" if rec.get("night") else "")
                + (" (one of these has an apostrophe and also a $, a backtick, a backslash or a quote mark in it, so "
                   "it is written here the PowerShell way; in Git Bash, quote it as on a Mac: parts/on-a-pc.md)"
                   if any(_pc_both_ways(v) for v in vals) else ""))
        else:
            say(REEL_LINE + reel_picks_text(rec) + f" --folder \"{photos_dir(kit, rec)}\" --shoot \"{rec.get('name')}\""
                + (f" --night \"{rec['night']}\" --shoot-id {rec['shoot_id']}" if rec.get("night") else ""))
    write_page(kit)
    return 0


REEL_LINE = ("Reel: the pick is saved; the reel is made on the reel page (parts/reel-page.md, \"The reel's page\"), not "
             "here. Only when the page can't be used: reel.py make with these picks: ")


def note_reel(kit, project_name, picks=None, picks_text=None):
    if picks_text:
        picks = parse_reel(picks_text)[0]

    def note(rec):
        rec["reel"] = {"project": project_name, "picks": picks or rec.get("picks", {}).get("reel", []), "made": datetime.now().isoformat(timespec="seconds")}
        if picks_text:
            rec["reel"]["picks_text"] = picks_text
        elif not picks:
            rec["reel"]["picks_text"] = reel_picks_text(rec)
    rec = update_rec(kit, note)
    _write_text_whole(own_file(kit, "Reel.txt"), f"The reel for this shoot is the CapCut project \"{project_name}\".\nOpen CapCut, style it the way you like, and export it from there.\n"
                      + ("Photos in it, in order: " + ", ".join(str(n) for n in rec["reel"]["picks"]) + "\n" if rec["reel"]["picks"] else ""))
    write_page(kit)


def voice():
    v = studio_file.load().get("voice", {})
    return {k: x for k, x in v.items() if k != "hashtags"} if isinstance(v, dict) else {}


def set_voice(sample=None, never=None, audience=None):
    sf = studio_file.load()
    v = sf.setdefault("voice", {})
    if sample is not None:
        v["samples"] = [s.strip() for s in re.split(r"\n\s*\n", sample.strip()) if s.strip()]
    if never is not None:
        v["never"] = [s.strip() for s in re.split(r"\n\s*\n", never.strip()) if s.strip()]
    if audience:
        v["audience"] = audience
    sf["voice"] = v
    studio_file.save(sf)
    return v


def told_text(kit):
    p = kit / ".kit" / "told.json"
    if not p.exists():
        return ""
    raw = p.read_text(encoding="utf-8")
    return json.loads(raw).get("text", "") if raw.strip() else ""


def told(kit, text):
    p = kit / ".kit" / "told.json"
    old = told_text(kit)
    t = (old + "\n" + text.strip()).strip() if old else text.strip()
    _write_whole(p, {"text": t, "at": datetime.now().isoformat(timespec="seconds")})


def time_words(times):
    if not times:
        return ""
    hs = [int(t[11:13]) for t in times]
    mid = sum(hs) / len(hs)
    return "in the morning" if mid < 11 else "around midday" if mid < 14 else "in the afternoon" if mid < 17 else "in the evening"


def facts(kit):
    rec = load_rec(kit)
    files = photo_list(kit, rec)
    exifs = [exif_read.read(f) or {} for f in files[:120]]
    times = sorted(e["taken"] for e in exifs if e.get("taken"))
    lenses = sorted({e["lens"] for e in exifs if e.get("lens")})
    cams = sorted({e["camera"] for e in exifs if e.get("camera")})
    out = {
        "name": rec.get("name"), "folder": kit.name, "date": rec.get("date"), "photos": photo_count(kit, rec),
        "day": this_computer.strftime(datetime.fromisoformat(times[0]), "%A, %B %-d, %Y") if times else "",
        "time_of_day": time_words(times), "span_minutes": round((datetime.fromisoformat(times[-1]) - datetime.fromisoformat(times[0])).total_seconds() / 60) if len(times) > 1 else 0,
        "lenses": lenses, "cameras": cams,
        "they_said": told_text(kit),
        "picks": rec.get("picks", {}), "numbered_list": str(kit / ".kit" / "sheet.json"),
        "voice": voice(), "client_note_voice": studio_file.load().get("note", {}),
        "words": words_status(kit),
    }
    if rec.get("night") and rec.get("shoot_id"):
        try:
            import client_note
            cf = client_note.facts(rec["night"], rec["shoot_id"]) or {}
            out["from_the_backup"] = {k: cf.get(k) for k in ("recap", "they_said", "sneak_peeks", "to", "due_words")}
        except Exception as e:
            out["from_the_backup"] = f"(not readable: {e})"
    return out


WORDS_MOVED = ("STOP: a post's words aren't saved this way any more. Each piece has its own words page (step 2 on the kit "
               "page's Reel and Carousel cards), and from the chat it is words.py: `words.py show \"<kit>\" reel` (their "
               "answers and the rules), `words.py ask`, `words.py answer --file`, `words.py draft --file` (the caption, and "
               "a reel's hooks). No hashtags and no short caption. Nothing was saved.")


def words_status(kit):
    import words as words_mod
    return words_mod.status(kit)


KIT_WORDS = {
    "eyebrow": "Post kit",
    "lede": "Everything you need to post this shoot, in one place. Make your reel, carousel or stories, then put "
            "it on your posting calendar. Nothing gets posted for you.",
    "open_kit": "Open the kit folder",
    "open_photos": "Open the Photos folder",
    "my_queue": "My posting calendar",
    "reach": "I can't reach this shoot right now. Check that the photo drive is plugged in, then reload.",
    "reel": "Reels",
    "reel_sub": "Create as many reels as you like from this shoot: just photos, behind the scenes, B-roll or talking to camera. Each one is cut on the beat of your song and opens in CapCut, ready for your look.",
    "reel_none": "The Assistant hasn't picked the reel photos yet. Click to pick them yourself.",
    "in_capcut": "In CapCut:",
    "open_capcut": "Open in CapCut",
    "opening_capcut": "Opening CapCut...",
    "capcut_unreached": "Could not reach the page server. Ask the Assistant to open CapCut.",
    "not_made": "Not made yet",
    "carousel": "Carousel",
    "carousel_sub": "Lay out your slides in the carousel designer: photos across slides, type, your brand colors. One slide "
                    "on its own makes a single post.",
    "carousel_open": "Open my carousel",
    "carousel_make": "Design my carousel",
    "carousel_none": "No slides yet.",
    "stories": "Stories",
    "stories_sub": "Sneak peeks and behind the scenes for your stories, made here instead of on your phone: story fonts, "
                   "your brand colors, kept clear of Instagram's buttons.",
    "stories_open": "Open my stories",
    "stories_make": "Make my stories",
    "stories_none": "No stories yet.",
    "step_make": "Make it",
    "step_words": "Your words: ",
    "caption": "caption",
    "hooks": "hooks",
    "caption_ready": "Caption ready",
    "picked": "picked",
    "told": "You've told me about it. Copy the line on the page into the chat and I'll write your {what}.",
    "not_written": "Not written yet. Tell me about it and I'll help with your {what}.",
    "open_words": "Open my words",
    "write_words": "Write my words",
    "step_queue": "Put it on my calendar",
    "need_made": "Make your {piece}",
    "locked": " first. Then put it on your calendar to give it a day.",
    "ready": "It's ready! Put it on your calendar to give it a day.",
    "ready_nocap": "Put it on your calendar to give it a day.",
    "nocap_title": "You haven't written a caption for your {piece} yet",
    "nocap_text": "That's okay. Do you still want to add it to your posting queue, or write your caption first?",
    "nocap_add": "Add it to my queue",
    "nocap_write": "Write my caption",
    "close": "Close",
    "reel_empty": "No photos picked yet.",
    "which_title": "Which reel goes in your queue?",
    "which_text": "You have more than one reel from this shoot. Pick the one you're adding; each reel gets its own spot in your queue.",
    "r_posted": "posted ✓",
    "r_down": "down for {day}",
    "r_in": "in your posting queue",
    "r_made": "made, not in your queue yet",
    "r_not": "not made yet",
    "c_on": "on your calendar {day}",
    "c_strip": "on your calendar",
    "c_made_not": "made, not on your calendar yet",
    "c_put": "Put it on my calendar",
    "c_putting": "Putting it on…",
    "c_stage": {"idea": "Draft", "draft": "Draft", "ready": "Ready", "posted": "Posted"},
    "how_often": "How often do you want to post?",
    "how_often_b": " I'll give each post a date.",
    "down_for": "Down for {day}.",
    "in_queue": "In your posting queue.",
    "added": "✓ Added to my queue",
    "feed": "See it in my feed",
    "posted": "Posted ✓",
    "posted_btn": "✓ Posted",
    "adding": "Adding it…",
    "cant_add": "I couldn't add it. Try again in a moment.",
    "not_saved": "Not saved.",
    "preview_of": "A preview of {name}: your slides aren't saved yet",
    "preview_stories": "A preview of your stories: they aren't saved yet",
}
PREVIEW_STYLE = ".strip img.dprev{width:auto;max-width:100%;height:120px;object-fit:contain;object-position:left;background:none;box-shadow:none;border-radius:6px}"
REELS_STYLE = """.onereel{margin:.7rem 0 0}.onereel .rn{font:600 12.5px/1.2 var(--sans);margin:0 0 .35rem;color:var(--ink)}.onereel .status{margin-top:.35rem}
.nocap{position:fixed;inset:0;z-index:50;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(31,36,48,.35)}
.nocap[hidden]{display:none}
.nocap .box{background:var(--paper);border-radius:20px;max-width:420px;width:100%;padding:1.5rem 1.4rem 1.2rem;box-shadow:0 20px 60px rgba(31,36,48,.25)}
.nocap h3{margin:0 0 .45rem;font:600 19px/1.25 var(--sans);letter-spacing:-.01em}
.nocap p{margin:0 0 1.1rem;color:var(--ink-2);font-size:14.5px;line-height:1.5}
.nocap .row{display:flex;gap:.5rem;flex-wrap:wrap}
.nocap .row button{border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:.65rem 1.05rem;font:600 14px/1 var(--sans);cursor:pointer}
.nocap .row button.main{background:var(--ink);color:#fff;border-color:var(--ink)}
.nocap .row button.main:hover{background:var(--coral-2);border-color:var(--coral-2)}
.qreels{margin:.35rem 0 0;padding:0;list-style:none;font-size:13.5px;color:var(--ink-2)}.qreels li{margin:.15rem 0}.qreels b{color:var(--ink);font-weight:600}
.nocap .x{float:right;border:0;background:none;font-size:20px;line-height:1;color:var(--ink-2);cursor:pointer;margin:-.4rem -.3rem 0 0}"""
CAL_STYLE = """.sw{display:inline-block;font:700 11px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:1px 6px;border:1.5px solid #16161A;background:#fff;color:#16161A}
.sw-ready{border-color:#2F7D4F;color:#2F7D4F}
.sw-draft{border-style:solid;opacity:.85}
.putit{margin-left:6px;font:700 12px "Helvetica Neue",Helvetica,Arial,sans-serif;background:#16161A;color:#fff;border:0;padding:5px 9px;border-radius:12px;cursor:pointer}
.putit[disabled]{opacity:.6;cursor:default}"""
OUR_REELS_STYLE = """.nocap .row button{max-width:100%;overflow-wrap:anywhere}
.nocap h3,.qreels li,.onereel .rn{overflow-wrap:anywhere}"""
OUR_KIT_WORDS = {
    "add_photos": "+ Add photos and videos",
    "add_photos_cant": "That didn't open just now. Reload the page and press it again.",
    "find_photos": "Find my photos",
    "rename_go": "Rename",
    "rename_label": "Name",
    "rename_save": "Save",
    "rename_cancel": "Cancel",
    "rename_note": "This changes the name the Assistant shows. Your folders keep their names.",
    "rename_saved": "✓ Saved.",
    "rename_didnt": "That didn't work. Try again in a moment.",
    "single_lede": "Everything you need to post this one video.",
    "single_reel_sub": "Make a reel from this one video: talking to camera, or B-roll. It opens in CapCut, ready for your look.",
    "single_reel_none": "This post is one video, so there are no photos to pick. Click to work on your video.",
    "single_talk_made": "Your talking reel, in CapCut:",
    "single_talk_cut": "Your talking reel is cut and on its page. Not made in CapCut yet.",
    "singles": "{n} single photos sized for Instagram",
    "single": "1 single photo sized for Instagram",
    "cover": "The reel cover",
    "open_folder": "Open the {sub} folder",
    "open_this_reel": "Open this reel",
    "in_canva": "In Canva:",
    "canva_carousel": "the carousel",
    "canva_cover": "the reel cover",
    "canva_story": "story {n}",
    "opening": "Opening...",
    "unreached": "Could not reach the Assistant. Tell the Assistant in the chat instead.",
    "saved_copy": "This is a saved copy. Say “show the {name} kit” to the Assistant and the buttons work.",
    "saved_video": "Saved as a video, in this shoot's Reels folder:",
    "w_ready": "caption ready",
    "w_told": "told, not written yet",
    "w_none": "not written yet",
    "cant_build": "Something in this post kit's records couldn't be read, so this page can't show it right now. Tell the Assistant, and it'll sort it out.",
}
PAGE_MARK = "<meta name='assistant-page' content='post-kit-steps'>"
STRIP_REEL = 7
STRIP_SLIDES = 6

REEL_CREATE = "Create my reels"
REEL_AGAIN = "Create another reel"
STORIES_MAKE = KIT_WORDS["stories_make"] + " →"
STORIES_OPEN = KIT_WORDS["stories_open"] + " →"

REEL_DOOR = "reel-page"


def reel_door(kit_name):
    q = quote(kit_name)
    return f"/reel.html?kit={q}" if REEL_DOOR == "reel-page" else f"/arrange.html?kit={q}&piece=reel"


def reel_link_words(made):
    return (REEL_AGAIN if made else REEL_CREATE) + " →"


def design_door(kit_name, stories=False):
    return f"/design.html?kit={quote(kit_name)}" + ("&kind=stories" if stories else "")


def short_name(name):
    return re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", name) or name


def _plural(n, one, many):
    return one if n == 1 else many


def _designs_words(d):
    return f"{d} saved design{_plural(d, '', 's')}"


def carousel_status(n, designs):
    if n:
        return f"{n} {_plural(n, 'slide', 'slides')} saved in the Carousel folder" + (f" · {_designs_words(designs)}" if designs else "")
    return f"{_designs_words(designs)}, no slides saved yet" if designs else KIT_WORDS["not_made"]


def stories_status(n, designs):
    if n:
        return f"{n} {_plural(n, 'story', 'stories')} saved in the Stories folder" + (f" · {_designs_words(designs)}" if designs else "")
    return f"{_designs_words(designs)}, no stories saved yet" if designs else KIT_WORDS["not_made"]


def _src(name):
    return name.replace("%", "%25").replace("#", "%23").replace("?", "%3F")


def rel(kit, p):
    return html.escape(Path(p).relative_to(kit).as_posix()) if str(p).startswith(str(kit)) else html.escape(str(p))


CSS = """img.wait{content:linear-gradient(#ECEAF6,#ECEAF6)}

.wrap{max-width:1040px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 4rem}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand b{font:600 16px/1 var(--sans)}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.bar .when{margin-left:auto;font:500 13px/1 var(--sans);color:var(--ink-2)}
.homelink .short{display:none}@media(max-width:560px){.homelink .long{display:none}.homelink .short{display:inline}}
body:not(.live) .homelink{display:none}
.head{padding:clamp(2rem,5vw,3.4rem) 0 1rem;display:grid;gap:.6rem}
h1{margin:0;font:600 clamp(32px,4.6vw,54px)/1.03 var(--sans);letter-spacing:-.035em}
.lede{margin:0;color:var(--ink-2);font-size:clamp(16px,1.4vw,18px);max-width:40em}
.piece{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:1.4rem;align-items:start;background:var(--paper);border-radius:22px;padding:1.3rem;margin-top:1.2rem;box-shadow:0 1px 0 var(--line);transition:box-shadow .25s var(--ease),transform .25s var(--ease)}
a.piece{color:inherit;text-decoration:none;cursor:pointer}
a.piece:hover{box-shadow:0 0 0 2px var(--coral),0 10px 30px rgba(31,36,48,.08);transform:translateY(-2px)}
.piece h2{margin:0;font:600 24px/1.1 var(--sans);letter-spacing:-.02em}
.piece .sub{color:var(--ink-2);font-size:14px;margin:0 0 .8rem}
.top{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap;margin-bottom:.5rem}
.ratio{font:600 10px/1 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--ink-2);border:1px solid var(--line);border-radius:999px;padding:.3em .6em;margin-left:.5rem;vertical-align:middle}
.strip{display:flex;gap:6px;flex-wrap:wrap}
.strip{flex-wrap:nowrap;overflow:hidden}
.strip img{height:120px;width:96px;flex:none;border-radius:10px;object-fit:cover;background:var(--sand-l);box-shadow:0 0 0 1px var(--line)}
.strip.tall img{height:112px;width:63px}
""" + PREVIEW_STYLE + """
.strip .more{align-self:center;color:var(--ink-2);font-size:13px;padding:0 .4rem}
.cta{display:inline-flex;align-items:center;gap:.45rem;border-radius:999px;padding:.62rem 1.1rem;font:600 14px/1 var(--sans);background:var(--ink);color:#fff;border:0;white-space:nowrap;transition:background .2s}
a.piece:hover .cta{background:var(--coral-2)}
.go{display:inline-flex;align-items:center;gap:.4rem;border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:999px;padding:.5rem .95rem;font:600 13.5px/1 var(--sans);cursor:pointer;transition:all .2s var(--ease)}
.go:hover{border-color:var(--coral);color:var(--coral-2)}
.status{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;margin:.9rem 0 0;font-size:14.5px}
.dot{width:9px;height:9px;border-radius:50%;background:#3d9a6a;flex:none}
.dot.no{background:var(--line)}
.went{font-size:13px;color:var(--ink-2);min-height:1.2em;margin:.4rem 0 0}
.words{display:grid;gap:.8rem}
.w{border:1px dashed var(--line);border-radius:14px;padding:.8rem .95rem}
.empty{font:400 16px/1.3 var(--sans);color:var(--ink-2);margin:0}
.problem{background:var(--coral-l);border-radius:14px;padding:1rem 1.2rem;margin-top:1.2rem}
@media(max-width:760px){.piece{grid-template-columns:minmax(0,1fr)}}
.piece>*{min-width:0}
.folders{display:flex;gap:.5rem;flex-wrap:wrap;margin:.4rem 0 0}
body:not(.live) #queueLink{display:none}
.stepno{display:inline-grid;place-items:center;width:1.45rem;height:1.45rem;border-radius:50%;background:#FFF6F2;border:1.5px solid var(--coral-l);font:600 11.5px/1 var(--sans);color:var(--coral-2);margin-right:.35rem;vertical-align:1px}
.stepk{font:600 10px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--coral-2);margin:0 0 .5rem;display:flex;align-items:center}
.w.go-words{cursor:pointer;transition:border-color .2s,background .2s}
.w.go-words:hover,.w.go-words:focus-visible{border-color:var(--coral);border-style:solid;background:#FFF6F2}
.w .wl{display:inline-flex;margin-top:.6rem;font:600 13.5px/1 var(--sans);color:var(--coral-2)}
.wreels{margin:.2rem 0 0;padding:0;list-style:none;font-size:14px;color:var(--ink-2)}
.wreels li{margin:.1rem -.4rem;padding:.4rem;border-radius:9px;cursor:pointer;overflow-wrap:anywhere}
.wreels li:hover,.wreels li:focus-visible{background:#FFF6F2}
.wreels li b{color:var(--ink);font-weight:600}
.wreels li .wl{display:block;margin-top:.25rem}
.w .ws{font-size:14px;color:var(--ink);margin:0}
.w.q{cursor:default}
.w.q .qb{margin-top:.6rem}
.w.q.locked{opacity:.75}
.w.q .went{margin:.4rem 0 0}.w.q .went:empty{display:none}
.w.q .qpic{display:block;width:56px;aspect-ratio:4/5;object-fit:cover;border-radius:8px;box-shadow:0 0 0 1px var(--line);margin:.45rem 0 .1rem}
.qbtn{display:inline-flex;align-items:center;gap:.4rem;border:0;background:var(--ink);color:#fff;border-radius:999px;padding:.55rem 1rem;font:600 13.5px/1 var(--sans);cursor:pointer;transition:background .2s}
.qbtn:hover{background:var(--coral-2)}
.qbtn[disabled]{background:var(--line);color:var(--ink-2);cursor:default;pointer-events:none}
.qbtn.done[disabled]{background:#E6F2EC;color:#2f7d56}
.qlink{display:block;width:max-content;max-width:100%;margin-top:.7rem;font:600 13.5px/1 var(--sans);color:var(--coral-2);cursor:pointer}
.qlink:hover{text-decoration:underline}
.qchips{display:flex;gap:.4rem;flex-wrap:wrap;margin-top:.5rem}
.qchips button{border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:.45rem .8rem;font:600 13px/1 var(--sans);cursor:pointer}
.qchips button:hover{border-color:var(--coral);color:var(--coral-2)}
.qchips button[disabled]{opacity:.6;cursor:default}
""" + REELS_STYLE + "\n" + OUR_REELS_STYLE + "\n" + CAL_STYLE + """
.also{margin-top:1.6rem;font-size:13.5px;color:var(--ink-2)}
.also p{margin:0}
.also .line{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1.1rem}
.also .bit{display:inline-flex;align-items:center;gap:.5rem;flex-wrap:wrap}
.go.small{padding:.35rem .7rem;font-size:12.5px}
a.go{text-decoration:none}
"""

SCRIPT = r"""
(function(){
const live = location.protocol.indexOf('http') === 0;
if (live) document.body.classList.add('live');
const KIT = document.body.dataset.kit, W = JSON.parse(document.getElementById('kit-words').textContent);
const top = document.getElementById('folderWent');
function stop(e){ e.preventDefault(); e.stopPropagation(); }
function post(path, body){
  return fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
    .then(function(r){ return r.json(); });
}
function go(href){
  if (!live) { if (top) top.textContent = W.saved_copy; return; }
  if (href && href.charAt(0) === '/' && href.charAt(1) !== '/') location.href = href;
}
function redraw(){
  return fetch(location.href, {cache: 'no-store'}).then(function(r){ return r.text(); }).then(function(t){
    const d = new DOMParser().parseFromString(t, 'text/html');
    if (d.body.dataset.kit !== KIT) return;
    document.body.dataset.rhythm = d.body.dataset.rhythm || '';
    d.querySelectorAll('[data-box]').forEach(function(n){
      const old = document.querySelector('[data-box="' + n.dataset.box + '"]');
      if (!old || old.outerHTML === n.outerHTML) return;
      const now = document.importNode(n, true);
      now.querySelectorAll('img.wait').forEach(function(i){ i.classList.remove('wait'); });
      old.replaceWith(now);
    });
  });
}
function box(piece){ return document.querySelector('[data-box="covers-' + piece + '"]'); }
function say(piece, t){ const b = box(piece), w = b && b.querySelector('.went'); if (w) w.textContent = t; }
let busy = false;
const askEl = document.getElementById('nocap');
let askFrom = null;
function closeAsk(){ if (!askEl || askEl.hidden) return; askEl.hidden = true; if (askFrom && document.contains(askFrom)) askFrom.focus(); askFrom = null; }
function askBox(title, text, buttons, from){
  if (!askEl) return;
  document.getElementById('nocapTitle').textContent = title;
  document.getElementById('nocapText').textContent = text;
  const row = document.getElementById('nocapRow'); row.textContent = '';
  buttons.forEach(function(b){
    const el = document.createElement('button'); el.type = 'button'; if (b.main) el.className = 'main';
    el.textContent = b.label;
    el.addEventListener('click', function(){ closeAsk(); b.fn(); });
    row.appendChild(el);
  });
  askFrom = from || null;
  askEl.hidden = false;
  const first = row.querySelector('button'); if (first) first.focus();
}
if (askEl) {
  document.getElementById('nocapClose').addEventListener('click', closeAsk);
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && !askEl.hidden) { e.preventDefault(); closeAsk(); } });
}
function askWhichReel(a, then){
  let can = [];
  try { can = JSON.parse(a.dataset.reels || '[]'); } catch (e) { can = []; }
  can = can.filter(function(r){ return r && typeof r.id === 'string' && typeof r.name === 'string'; });
  if (!can.length) return;
  if (can.length === 1) { then(can[0].id, !!can[0].nocap); return; }
  askBox(W.which_title, W.which_text, can.map(function(r, i){ return {label: r.name, main: i === 0, fn: function(){ then(r.id, !!r.nocap); }}; }), a);
}
function press(a){
  if (busy) return;
  const piece = a.dataset.add;
  if (!live) { say(piece, W.saved_copy); return; }
  const then = function(reel){ add(piece, reel); };
  if (a.dataset.multi) askWhichReel(a, then); else then();
}
function add(piece, reel){
  if (busy) return;
  if (!live) { say(piece, W.saved_copy); return; }
  if (!document.body.dataset.rhythm) { askRhythm(piece, reel); return; }
  busy = true;
  const btn = box(piece).querySelector('[data-add]');
  const was = btn ? btn.textContent : '';
  say(piece, '');
  if (btn) { btn.textContent = W.adding; btn.disabled = true; } else say(piece, W.adding);
  const failed = function(t){ busy = false; if (btn) { btn.textContent = was; btn.disabled = false; } say(piece, t); };
  post('/words-queue', reel ? {kit: KIT, piece: piece, reel: reel} : {kit: KIT, piece: piece}).then(function(r){
    if (!r || !r.ok) { failed((r && r.words) || W.cant_add); return; }
    return redraw().then(function(){ busy = false; }, function(){ busy = false; location.reload(); });
  }, function(){ failed(W.cant_add); });
}
function putIt(b){
  if (busy || b.disabled) return;
  const piece = b.dataset.put === 'carousel' || b.dataset.put === 'stories' ? b.dataset.put : 'reel';
  if (!live) { say(piece, W.saved_copy); return; }
  if (typeof window.putOnCalendar !== 'function') { say(piece, W.cant_add); return; }
  busy = true;
  const o = {kit: KIT, onDone: function(res){
    busy = false;
    if (res && (res.day || res.already)) redraw().catch(function(){ location.reload(); });
  }};
  if (b.dataset.design) { o.design = b.dataset.design; o.what = piece === 'stories' ? 'stories' : 'design'; } else if (b.dataset.talk) o.talk = b.dataset.talk; else if (b.dataset.reel) o.reel = b.dataset.reel; else o.what = 'carousel';
  window.putOnCalendar(o).then(function(shown){ if (!shown) busy = false; }, function(){ busy = false; });
}
function askRhythm(piece, reel){
  const qb = box(piece).querySelector('.qb');
  qb.textContent = '';
  const p = document.createElement('p'); p.className = 'ws'; p.style.margin = '.2rem 0 0';
  const b = document.createElement('b'); b.textContent = W.how_often;
  p.appendChild(b); p.appendChild(document.createTextNode(W.how_often_b));
  const chips = document.createElement('div'); chips.className = 'qchips';
  W.rhythms.forEach(function(t){
    const c = document.createElement('button'); c.type = 'button'; c.dataset.iv = t; c.dataset.piece = piece; c.textContent = t;
    if (reel) c.dataset.reel = reel;
    chips.appendChild(c);
  });
  qb.appendChild(p); qb.appendChild(chips);
}
function rhythm(chip){
  if (busy) return;
  const piece = chip.dataset.piece;
  busy = true;
  post('/words-rhythm', {text: chip.dataset.iv}).then(function(r){
    busy = false;
    if (!r || !r.ok) { say(piece, (r && r.words) || W.not_saved); return; }
    document.body.dataset.rhythm = '1';
    add(piece, chip.dataset.reel || undefined);
  }, function(){ busy = false; say(piece, W.not_saved); });
}
document.addEventListener('click', function(e){
  const t = e.target.closest ? e.target : e.target.parentElement;
  if (!t) return;
  const pu = t.closest('[data-put]');
  if (pu) { stop(e); putIt(pu); return; }
  const a = t.closest('[data-add]');
  if (a) { stop(e); press(a); return; }
  const c = t.closest('[data-iv]');
  if (c) { stop(e); rhythm(c); return; }
  const l = t.closest('.qlink');
  if (l) { stop(e); go(l.dataset.href); return; }
  if (t.closest('.w.q')) { stop(e); return; }
  const g = t.closest('.go-words');
  if (g) { stop(e); go(g.dataset.href); return; }
}, true);
document.addEventListener('keydown', function(e){
  if (e.key !== 'Enter' || !e.target.closest) return;
  const g = e.target.closest('.qlink, .go-words');
  if (g && g === e.target) { stop(e); go(g.dataset.href); }
}, true);
const cc = document.getElementById('capcut');
if (cc) cc.addEventListener('click', async function(e){
  stop(e);
  const line = cc.closest('.piece').querySelector('.went');
  if (!live) { line.textContent = W.saved_copy; return; }
  line.textContent = W.opening_capcut;
  try {
    const r = await fetch('/reel-capcut', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kit: KIT, from: 'kit'})});
    const j = await r.json(); line.textContent = j.words;
  } catch (err) { line.textContent = W.capcut_unreached; }
});
document.querySelectorAll('button.go[data-sub]').forEach(function(b){
  b.addEventListener('click', async function(e){
    stop(e);
    const line = b.closest('.folders') ? top : b.closest('.also').querySelector('.went');
    if (!live) { line.textContent = W.saved_copy; return; }
    line.textContent = W.opening;
    try {
      const r = await fetch('/open?kit=' + encodeURIComponent(KIT) + '&sub=' + encodeURIComponent(b.dataset.sub || ''));
      const j = await r.json(); line.textContent = j.words;
    } catch (err) { line.textContent = W.unreached; }
  });
});
document.querySelectorAll('img[data-again]').forEach(function(i){
  let n = 0;
  function again(){ i.classList.add('wait'); if (++n <= 40) setTimeout(function(){ i.src = i.dataset.again + '&try=' + n; }, 1500); }
  i.addEventListener('error', again);
  i.addEventListener('load', function(){ if (i.naturalWidth) i.classList.remove('wait'); });
  if (i.complete) { if (i.naturalWidth) i.classList.remove('wait'); else again(); }
});
window.addEventListener('pageshow', function(e){ if (e.persisted) location.reload(); });

function kitFan(){
  if (!live) return;
  let srcs = [];
  try { srcs = JSON.parse(document.getElementById('kit-fan').textContent) || []; } catch (e) { return; }
  if (!srcs.length || !Element.prototype.animate) return;
  const key = 'kitFan:' + KIT;
  let again = false, seen = false;
  try { again = new URLSearchParams(location.search).get('fan') === '1'; } catch (e) {}
  try { seen = !!localStorage.getItem(key); } catch (e) {}
  if (seen && !again) return;
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  function fetchOne(src){
    return new Promise(function(done){
      let n = 0;
      (function ask(){
        const im = new Image();
        im.onload = function(){ done(im.naturalWidth ? im : null); };
        im.onerror = function(){ if (++n <= 6) setTimeout(ask, 1500); else done(null); };
        im.src = src + (n ? '&try=' + n : '');
      })();
    });
  }
  Promise.all(srcs.slice(0, 9).map(fetchOne)).then(function(got){
    const pics = got.filter(Boolean);
    const cards = Array.prototype.slice.call(document.querySelectorAll('#pieces .piece'));
    const title = document.querySelector('.head h1');
    if (!pics.length || !cards.length || !title || document.getElementById('kitFan')) return;
    try { localStorage.setItem(key, '1'); } catch (e) {}
    fanOut(pics, cards, title);
  });
}
function fanOut(els, cards, title){
  const layer = document.createElement('div');
  layer.id = 'kitFan'; layer.setAttribute('aria-hidden', 'true');
  layer.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:50;overflow:hidden';
  document.body.appendChild(layer);
  let gone = false;
  function away(){ if (!gone) { gone = true; layer.remove(); } }
  const n = els.length, mid = (n - 1) / 2, vw = window.innerWidth, vh = window.innerHeight;
  const cx = vw / 2, cy = Math.min(vh * .42, title.getBoundingClientRect().bottom + 150);
  const spread = Math.min(80, (vw - 160) / n);
  function pile(k){ return 'rotate(' + (k - mid) * 3 + 'deg)'; }
  function fanned(k){ return 'translate(' + (k - mid) * spread + 'px,' + (Math.abs(k - mid) * 6 - 20) + 'px) rotate(' + (k - mid) * 7 + 'deg)'; }
  const total = 650 + 1050 + (n - 1) * 80 + 800;
  setTimeout(away, total + 1500);
  try {
    els.forEach(function(im, k){
      im.alt = '';
      im.style.cssText = 'position:absolute;left:' + (cx - 55) + 'px;top:' + (cy - 69) + 'px;width:110px;height:138px;object-fit:cover;'
        + 'border-radius:8px;box-shadow:0 10px 26px rgba(31,36,48,.28);pointer-events:none;opacity:0;transform:' + pile(k) + ' scale(.6)';
      layer.appendChild(im);
      im.animate([{opacity: 0, transform: pile(k) + ' scale(.6)'}, {opacity: 1, transform: pile(k) + ' scale(1)'}],
                 {duration: 420, delay: k * 35, easing: 'cubic-bezier(.2,.9,.3,1.2)', fill: 'forwards'});
    });
    setTimeout(function(){
      els.forEach(function(im, k){
        im.animate([{opacity: 1, transform: pile(k)}, {opacity: 1, transform: fanned(k)}],
                   {duration: 650, delay: k * 25, easing: 'cubic-bezier(.2,.8,.2,1)', fill: 'forwards'});
      });
    }, 650);
    setTimeout(function(){
      els.forEach(function(im, k){
        setTimeout(function(){
          if (gone) return;
          const card = cards[k % cards.length], h = (card.querySelector('h2') || card).getBoundingClientRect();
          const tx = Math.max(20, Math.min(vw - 20, h.left + 60 + Math.floor(k / cards.length) * 34)) - cx;
          const ty = Math.max(20, Math.min(vh - 30, h.top + h.height / 2)) - cy;
          im.animate([{opacity: 1, transform: fanned(k)},
                      {opacity: 1, transform: 'translate(' + ((k - mid) * spread + tx) / 2 + 'px,' + (ty / 2 - 70) + 'px) rotate(' + (k - mid) * 4 + 'deg) scale(.8)', offset: .5},
                      {opacity: 0, transform: 'translate(' + tx + 'px,' + ty + 'px) rotate(0deg) scale(.28)'}],
                     {duration: 800, easing: 'cubic-bezier(.4,.1,.3,1)', fill: 'forwards'});
          setTimeout(function(){
            card.animate([{boxShadow: '0 0 0 0 rgba(240,127,90,0)'}, {boxShadow: '0 0 0 3px rgba(240,127,90,.9), 0 0 34px rgba(240,127,90,.45)'},
                          {boxShadow: '0 0 0 0 rgba(240,127,90,0)'}], {duration: 900, easing: 'ease-out'});
            if (k === n - 1) away();
          }, 800);
        }, k * 80);
      });
    }, 650 + 1050);
  } catch (e) { away(); }
}
kitFan();
})();
"""


ASK_BOX = ("<div class='nocap' id='nocap' hidden role='dialog' aria-modal='true' aria-labelledby='nocapTitle'><div class='box'>"
           f"<button class='x' id='nocapClose' type='button' aria-label='{html.escape(KIT_WORDS['close'])}'>&times;</button>"
           "<h3 id='nocapTitle'></h3>"
           "<p id='nocapText'></p>"
           "<div class='row' id='nocapRow'></div></div></div>")


def _font_css():
    return look.head_css()


def _head(title, more_css=""):
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"{PAGE_MARK}<title>{html.escape(brand.title(title))}</title><style>{_font_css()}{look.CRUMBS_SAVED}\n{CSS}{more_css}</style></head>")


def _bar(when_words, shoot=None, trail=None):
    here = look.CRUMB_WORDS["post_kit"].format(shoot=look.short_name(shoot)) if shoot else look.CRUMB_WORDS["post_kit_none"]
    trail = trail if trail is not None else [(here, None)]
    return (f"<div class='bar'><a class='homelink' style='display:none' href='/home'><span aria-hidden='true'>&larr;</span><span class='long'>Back to home</span>"
            f"<span class='short'>Home</span></a>{look.crumbs(trail)}{brand.bar()}<span class='when'>{html.escape(when_words)}</span></div>")


def unreachable_html(line=None):
    return (_head("Post kit") + "<body><div class='wrap'>" + _bar("")
            + f"<header class='head'><span class='eyebrow'>{html.escape(KIT_WORDS['eyebrow'])}</span><h1>Post kit<em>.</em></h1>"
            f"<p class='lede'>{html.escape(KIT_WORDS['lede'])}</p></header>"
            f"<div id='pieces'><div class='problem'>{html.escape(line or KIT_WORDS['reach'])}</div></div></div></body></html>")


def _jpgs(folder):
    have = _names(folder)
    return sorted(have[k] for k in have if k.lower().endswith(".jpg") and not k.startswith("."))


def _step(n, label):
    return f"<div class='stepk'><span class='stepno'>{n}</span>{html.escape(label)}</div>"


QUEUE_STEP = 2


def words_box(kit_name, piece, w):
    K = KIT_WORDS
    has_hooks = piece == "reel"
    hooks = int(w.get("hooks") or 0) if has_hooks else 0
    picked = int(w.get("picked") or 0)
    what = f"{K['caption']} and {K['hooks']}" if has_hooks else K["caption"]
    if w.get("caption") or hooks:
        bits = [K["caption_ready"]] if w.get("caption") else []
        if hooks:
            bits.append(f"{hooks} {K['hooks']}" + (f", {picked} {K['picked']}" if picked else ""))
        state = f"<p class='ws'>{html.escape(' · '.join(bits))}</p>"
    elif w.get("answered"):
        state = f"<p class='ws'>{html.escape(K['told'].format(what=what))}</p>"
    else:
        state = f"<p class='empty'>{html.escape(K['not_written'].format(what=what))}</p>"
    link = K["open_words"] if w.get("caption") or hooks else K["write_words"]
    label = K["step_words"] + (f"{K['caption']} & {K['hooks']}" if has_hooks else K["caption"])
    href = f"/words.html?kit={quote(kit_name, safe='')}&piece={piece}"
    return (f"<div class='w go-words' data-box='words-{piece}' role='link' tabindex='0' data-href='{html.escape(href)}'>"
            f"{_step(2, label)}{state}<span class='wl'>{html.escape(link)} &rarr;</span></div>")


def reels_words_box(kit_name, reel_list, statuses):
    K, O = KIT_WORDS, OUR_KIT_WORDS
    label = K["step_words"] + f"{K['caption']} & {K['hooks']}"
    rows = []
    for r in reel_list:
        w = statuses.get(r["id"]) if isinstance(statuses, dict) else None
        w = w if isinstance(w, dict) else {}
        hooks, picked = int(w.get("hooks") or 0), int(w.get("picked") or 0)
        if w.get("caption") or hooks:
            bits = [O["w_ready"]] if w.get("caption") else []
            if hooks:
                bits.append(f"{hooks} {K['hooks']}" + (f", {picked} {K['picked']}" if picked else ""))
            st = " · ".join(bits)
        else:
            st = O["w_told"] if w.get("answered") else O["w_none"]
        link = K["open_words"] if w.get("caption") or hooks else K["write_words"]
        href = f"/words.html?kit={quote(kit_name, safe='')}&reel={quote(r['id'], safe='')}&piece=reel"
        rows.append(f"<li class='go-words' role='link' tabindex='0' data-reel='{html.escape(r['id'])}' data-href='{html.escape(href)}'>"
                    f"<b>{html.escape(r['name'])}</b>: {html.escape(st)}<span class='wl'>{html.escape(link)} &rarr;</span></li>")
    return f"<div class='w' data-box='words-reel'>{_step(2, label)}<ul class='wreels'>{''.join(rows)}</ul></div>"


def nice_day(iso):
    try:
        return this_computer.strftime(date.fromisoformat(iso), "%a, %b %-d")
    except (ValueError, TypeError):
        return ""


def queue_box(piece, made, has_caption, q):
    K = KIT_WORDS
    head = _step(QUEUE_STEP, K["step_queue"])
    open_ = f"<div class='w q{{cls}}' data-box='queue-{piece}'>"
    feed = f"<span class='qlink' role='link' tabindex='0' data-href='/calendar?view=grid'>{html.escape(K['feed'])} &rarr;</span>"

    def button(text, done=True):
        return f"<div class='qb'><button class='qbtn{' done' if done else ''}' type='button' disabled>{html.escape(text)}</button></div>"
    status = q.get("status") if isinstance(q, dict) else ""
    if status == "posted":
        return open_.format(cls="") + head + f"<p class='ws'>{html.escape(K['posted'])}</p>" + button(K["posted_btn"]) + feed + "</div>"
    if status == "green":
        day = nice_day(q.get("date"))
        said = K["down_for"].format(day=day) if day else K["in_queue"]
        pic = ""
        if q.get("cover") and isinstance(q.get("thumb"), str) and q["thumb"].startswith("/posting-thumbs/"):
            pic = f"<img class='qpic' src='{html.escape(q['thumb'])}' alt=''>"
        return open_.format(cls="") + head + pic + f"<p class='ws'>{html.escape(said)}</p>" + button(K["added"]) + feed + "</div>"
    if not made:
        return (open_.format(cls=" locked") + head + f"<p class='ws'>{html.escape(K['need_made'].format(piece=piece) + K['locked'])}</p>"
                + button(K["step_queue"], done=False) + "</div>")
    nocap = "" if has_caption else " data-nocap='1'"
    return (open_.format(cls="") + head + f"<p class='ws'>{html.escape(K['ready'] if has_caption else K['ready_nocap'])}</p>"
            f"<div class='qb'><button class='qbtn' type='button' data-add='{piece}'{nocap}>"
            f"{html.escape(K['step_queue'])}</button></div>"
            "<p class='went'></p></div>")


def reels_queue_box(reel_list, has_caption, queues):
    K = KIT_WORDS
    head = _step(QUEUE_STEP, K["step_queue"])

    def has_cap(r):
        if isinstance(has_caption, dict):
            v = has_caption.get(r["id"])
            return bool(v.get("caption") if isinstance(v, dict) else v)
        return bool(has_caption)

    def in_q(r):
        return (queues.get(r["id"]) or {}).get("status") in ("green", "posted")
    rows = []
    for r in reel_list:
        q = queues.get(r["id"]) or {}
        if q.get("status") == "posted":
            st = K["r_posted"]
        elif q.get("status") == "green":
            day = nice_day(q.get("date"))
            st = K["r_down"].format(day=day) if day else K["r_in"]
        else:
            st = K["r_made"] if r["made"] else K["r_not"]
        rows.append(f"<li data-reel='{html.escape(r['id'])}'><b>{html.escape(r['name'])}</b>: {html.escape(st)}</li>")
    can = [dict({"id": r["id"], "name": r["name"]}, **({} if has_cap(r) else {"nocap": True}))
           for r in reel_list if r["made"] and not in_q(r)]
    any_in = any(in_q(r) for r in reel_list)
    feed = (f"<span class='qlink' role='link' tabindex='0' data-href='/calendar?view=grid'>{html.escape(K['feed'])} &rarr;</span>" if any_in else "")
    if can:
        nocap = "" if any(has_cap(r) for r in reel_list if r["made"] and not in_q(r)) else " data-nocap='1'"
        btn = (f"<button class='qbtn' type='button' data-add='reel' data-multi='1'{nocap} "
               f"data-reels='{html.escape(json.dumps(can, ensure_ascii=True))}'>{html.escape(K['step_queue'])}</button>")
    else:
        btn = (f"<button class='qbtn{' done' if any_in else ''}' type='button' disabled>"
               f"{html.escape(K['added'] if any_in else K['step_queue'])}</button>")
    return (f"<div class='w q' data-box='queue-reel'>{head}<ul class='qreels'>{''.join(rows)}</ul>"
            f"<div class='qb'>{btn}</div><p class='went'></p>{feed}</div>")


def _putday():
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):
        return ""


def kit_calendar(kit):
    out = {"reels": {}, "designs": {}, "carousel": None}
    try:
        import ideas
        st = ideas.calendar_state()
    except (Exception, SystemExit):
        return out
    for p in st["posts"]:
        if p.get("kit") != kit.name:
            continue
        if p.get("reel") and p["group"] in ("reel", "trend"):
            have = out["reels"].get(p["reel"])
            if have is None or (have["stage"] == "posted" and p["stage"] != "posted"):
                out["reels"][p["reel"]] = p
        if p.get("design"):
            out["designs"][p["design"]] = p
        if p.get("piece") == "carousel" or (str(p["id"]).startswith("q:") and (p["group"] == "carousel" or p.get("qrole") == "carousel")):
            out["carousel"] = p
    try:
        if carousel_shown(kit)["files"]:
            out["carousel"] = ideas.piece_on_calendar(kit, what="carousel", st=st)
    except (Exception, SystemExit):
        pass
    return out


def cal_words(p):
    return KIT_WORDS["c_stage"].get(p.get("stage"), ""), nice_day(p.get("date"))


def cal_row(name, p, put_attrs=None, made=False):
    e = html.escape
    if p is not None:
        st, day = cal_words(p)
        return (f"<li><b>{e(name)}</b>: <span class='sw sw-{e(p.get('stage') or '')}'>{e(st)}</span> · "
                f"{e(KIT_WORDS['c_on'].format(day=day))}</li>")
    btn = (f" <button class='putit' type='button' {put_attrs}>{e(KIT_WORDS['c_put'])}</button>" if put_attrs else "")
    return f"<li><b>{e(name)}</b>: {e(KIT_WORDS['c_made_not'] if made else KIT_WORDS['r_not'])}{btn}</li>"


def cal_reels_box(reel_list, cal):
    rows = []
    for r in reel_list:
        p = cal["reels"].get(r["id"])
        rows.append(cal_row(r["name"], p, f"data-put='reel' data-reel='{html.escape(r['id'])}'", made=bool(r.get("made"))))
    return (f"<div class='w q' data-box='queue-reel'>{_step(QUEUE_STEP, KIT_WORDS['step_queue'])}<ul class='qreels'>{''.join(rows)}</ul>"
            "<p class='went'></p></div>")


def cal_piece_box(piece, made, cal, name=None, design=None, reel_id=None):
    e = html.escape
    head = _step(QUEUE_STEP, KIT_WORDS["step_queue"])
    p = (cal["reels"].get(reel_id or "v1") if piece == "reel" else
         (cal["designs"].get(design) if design else None) or cal["carousel"])
    if p is not None:
        label = name or p.get("title") or piece.capitalize()
        return f"<div class='w q' data-box='queue-{piece}'>{head}<ul class='qreels'>{cal_row(label, p)}</ul><p class='went'></p></div>"
    if not made:
        return (f"<div class='w q locked' data-box='queue-{piece}'>{head}<p class='ws'>{e(KIT_WORDS['need_made'].format(piece=piece) + KIT_WORDS['locked'])}</p>"
                f"<div class='qb'><button class='qbtn' type='button' disabled>{e(KIT_WORDS['step_queue'])}</button></div></div>")
    attrs = "data-put='reel' data-reel='" + e(reel_id or "v1") + "'" if piece == "reel" else "data-put='carousel'"
    return (f"<div class='w q' data-box='queue-{piece}'>{head}<p class='ws'>{e(KIT_WORDS['ready'])}</p>"
            f"<div class='qb'><button class='qbtn' type='button' {attrs}>{e(KIT_WORDS['step_queue'])}</button></div><p class='went'></p></div>")


def cal_strip_status(p):
    st, day = cal_words(p)
    return (f"<div class='status'><span class='sw sw-{html.escape(p.get('stage') or '')}'>{html.escape(st + ' · ' + day)}</span> "
            f"{html.escape(KIT_WORDS['c_strip'])}</div>")


def _strip(srcs, most, tall=False, again=False):
    imgs = []
    for s in srcs[:most]:
        a = html.escape(s)
        imgs.append(f"<img src='{a}' alt=''" + (f" class='wait' data-again='{a}'" if again else "") + ">")
    more = f"<span class='more'>+{len(srcs) - most}</span>" if len(srcs) > most else ""
    return f"<div class='strip{' tall' if tall else ''}'>" + "".join(imgs) + more + "</div>"


def _status(text, on, extra=""):
    return f"<div class='status'><span class='dot{'' if on else ' no'}'></span>{text}{extra}</div>"


def _preview_strip(kit_name, pv, stories=False):
    src = (f"/design-preview?kit={quote(kit_name)}&design={quote(str(pv['id']))}" + ("&kind=stories" if stories else "")
           + f"&v={int(pv['v'])}")
    return f"<div class='strip'><img class='dprev' src='{html.escape(src)}' alt=''></div>"


def card_facts(kit, rec=None):
    import arrange
    import design
    import reel_page
    rec = rec if rec is not None else load_rec(kit)
    rows = arrange.sheet_rows(kit)
    order = reel_page.order_for_kit_page(kit, rows, rec)
    by_n = {x["n"]: x for x in rows}
    shown_rows = [by_n[x["n"]] for x in order if x["n"] in by_n]
    photos, _ = arrange.page_photos(kit, rec, shown_rows[:STRIP_REEL]) if shown_rows else ([], 0)
    car, sto = carousel_shown(kit, rec), stories_shown(kit, rec)
    several = []
    try:
        got = reel_page.reels_for_kit(kit, rows, rec)
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        got = []
    if len(got) > 1:
        for r in got:
            mine = [by_n[x["n"]] for x in r["order"] if x["n"] in by_n]
            pics, _ = arrange.page_photos(kit, rec, mine[:STRIP_REEL]) if mine else ([], 0)
            several.append({"id": r["id"], "name": r["name"], "made": r["made"], "project": r["project"],
                            "video": r.get("video"), "count": len(mine), "photos": pics, "kind": r.get("kind")})
    newest = reel_page.newest_made(kit, rec) or {}
    return {
        "reels": several,
        "reel_kind": got[0].get("kind") if len(got) == 1 else None,
        "reel_name": got[0].get("name") if len(got) == 1 else None,
        "reel_order": [x["n"] for x in order],
        "reel_photos": photos,
        "reel": newest.get("name"),
        "reel_video": bool(newest.get("video")),
        "reel_project": reel_page.newest_project(kit, rec),
        "slides": [p.name for p in car["files"]],
        "designs": design.count_worked_on(kit, design.CAROUSEL),
        "stories": [p.name for p in sto["files"]],
        "story_designs": design.count_worked_on(kit, design.STORIES),
        "design_preview": design.newest_preview(kit, design.CAROUSEL),
        "story_preview": design.newest_preview(kit, design.STORIES),
    }


def page_for_server(kit):
    try:
        if load_rec(kit).get("singles") is True:
            return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta http-equiv='refresh' content='0;url=/single-posts'>"
                    "<title>Single posts</title></head><body><p><a href='/single-posts'>Single posts</a></p></body></html>"), False
    except (OSError, ValueError):
        pass
    try:
        import kit_ready
        instead = kit_ready.page_instead(kit, unreachable_html, opens_without=True)
    except (Exception, SystemExit) as e:
        say(f"kit page: the photos of {kit.name!r} couldn't be got ready ({e.__class__.__name__}: {str(e)[:120]})")
        instead = None
    if instead is not None:
        return instead, False
    return build_page(kit)


FAN_MOST = 9
HEAD_PHOTOS = 4
HEAD_CSS = """
header.head{position:relative}
.kcol{position:absolute;right:0;top:22px;width:300px;height:190px;pointer-events:none}
.kcol img{position:absolute;width:118px;height:148px;object-fit:cover;border:5px solid #fff;box-shadow:0 14px 30px -16px rgba(31,36,48,.55);background:#eee}
.kcol img:nth-child(1){left:0;top:26px;transform:rotate(-7deg)}
.kcol img:nth-child(2){left:62px;top:4px;transform:rotate(3deg);z-index:2}
.kcol img:nth-child(3){left:128px;top:30px;transform:rotate(-2deg);z-index:3}
.kcol img:nth-child(4){left:186px;top:10px;transform:rotate(6deg);z-index:4}
@media (prefers-reduced-motion: no-preference){.kcol img{opacity:0;animation:kcolin .45s ease-out forwards}
 .kcol img:nth-child(2){animation-delay:.08s}.kcol img:nth-child(3){animation-delay:.16s}.kcol img:nth-child(4){animation-delay:.24s}}
@keyframes kcolin{from{opacity:0;translate:0 14px}to{opacity:1;translate:0 0}}
@media (min-width:821px){header.head:has(.kcol) .lede,header.head:has(.kcol) h1{max-width:calc(100% - 320px)}}
@media (max-width:820px){.kcol{position:relative;transform:none;margin:6px 0 10px}}
@media (min-width:821px){header.head:has(.kcol)>:not(.kcol):not(.lede){max-width:calc(100% - 320px)}}
@media (max-width:820px){.kcol{top:auto;right:auto}}
"""


def head_photos(kit, rec):
    import arrange
    try:
        rows = arrange.sheet_rows(kit)
    except (OSError, ValueError, TypeError, KeyError):
        return []
    if not rows:
        return []
    k, want = len(rows), HEAD_PHOTOS * 2
    idx = sorted({round(i * (k - 1) / (want - 1)) for i in range(want)}) if k > 1 else [0]
    try:
        photos, _ = arrange.page_photos(kit, rec, [rows[i] for i in idx])
    except (Exception, SystemExit):
        return []
    shown = [ph for ph in photos if not ph["missing"] and ph["have"]]
    if len(shown) > HEAD_PHOTOS:
        shown = [shown[round(i * (len(shown) - 1) / (HEAD_PHOTOS - 1))] for i in range(HEAD_PHOTOS)]
    kq = quote(kit.name)
    return [f"/kit-photo?kit={kq}&n={ph['n']}&size=s&v={quote(ph['v'] or '')}" for ph in shown]


def fan_facts(kit, rec, reel_order):
    import arrange
    try:
        rows = arrange.sheet_rows(kit)
    except (OSError, ValueError, TypeError, KeyError):
        rows = []
    if not rows:
        return [], False
    by_n = {r["n"]: r for r in rows}
    nums = [n for n in reel_order if n in by_n]
    step = max(1, len(rows) // FAN_MOST)
    nums += [r["n"] for i, r in enumerate(rows) if i % step == 0]
    chosen = []
    for n in nums:
        if n not in chosen:
            chosen.append(n)
    photos, _ = arrange.page_photos(kit, rec, [by_n[n] for n in chosen[:FAN_MOST * 2]])
    shown = [ph for ph in photos if not ph["missing"]][:FAN_MOST]
    kq = quote(kit.name)
    return ([f"/kit-photo?kit={kq}&n={ph['n']}&size=s&v={quote(ph['v'] or '')}" for ph in shown],
            any(not ph["have"] for ph in shown))


def steps_facts(kit, f):
    out = {"words": {}, "queue": {}, "rhythm": False}
    try:
        st = words_status(kit)
    except (Exception, SystemExit):
        st = {}
    try:
        import words_page
    except (Exception, SystemExit):
        words_page = None
    for piece in ("reel", "carousel"):
        w = st.get(piece) if isinstance(st, dict) else None
        out["words"][piece] = w if isinstance(w, dict) else {}
        q = {}
        if words_page is not None:
            try:
                q = words_page.queue_state(kit, piece, f["slides"])
            except (Exception, SystemExit):
                q = {}
        out["queue"][piece] = q
        out["rhythm"] = out["rhythm"] or bool(q.get("interval"))
    out["reels"] = {}
    for r in f.get("reels") or []:
        q = {}
        if words_page is not None:
            try:
                q = words_page.queue_state(kit, "reel", f["slides"], version=r["id"])
            except (Exception, SystemExit):
                q = {}
        out["reels"][r["id"]] = q
        out["rhythm"] = out["rhythm"] or bool(q.get("interval"))
    out["reel_words"] = {}
    if f.get("reels"):
        try:
            import words as words_mod
            out["reel_words"] = words_mod.reels_status(kit, [r["id"] for r in f["reels"]])
        except (Exception, SystemExit):
            out["reel_words"] = {}
    return out


def single_talk(kit):
    out = {"project": "", "cut": False}
    try:
        import talking_rec
        t = talking_rec.load(kit)
        made = [m["project"] for m in (t.get("made") if isinstance(t.get("made"), list) else [])
                if isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"]]
        out["project"] = made[-1] if made else ""
        out["cut"] = bool(t.get("words"))
    except (Exception, SystemExit):
        pass
    return out


def build_page(kit):
    rec = load_rec(kit)
    vp = None
    if is_vault(rec):
        import vault_page as vp
    name = shown_name(kit, rec)
    when = rec.get("date") if isinstance(rec.get("date"), str) and rec.get("date") else ""
    when = when or (kit.name[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", kit.name) else "")
    try:
        when_words = this_computer.strftime(date.fromisoformat(when), "%B %-d, %Y")
    except (ValueError, TypeError):
        when_words = when
    f = card_facts(kit, rec)
    steps = steps_facts(kit, f)
    cal = kit_calendar(kit)
    kq = quote(kit.name)

    pics = [p for p in f["reel_photos"]]
    need_previews = any(not p["have"] and not p["missing"] for p in pics)
    srcs = [f"/kit-photo?kit={kq}&n={p['n']}&size=s&v={quote(p['v'] or '')}" for p in pics]
    srcs += [""] * max(0, len(f["reel_order"]) - len(srcs))
    reel_strip = (_strip(srcs, STRIP_REEL, tall=True, again=True) if f["reel_order"]
                  else f"<p class='empty'>{html.escape(KIT_WORDS['reel_none'])}</p>")
    capcut_button = f" <button class='go' id='capcut' type='button'>{html.escape(KIT_WORDS['open_capcut'])}</button>"
    reel_status = (_status(f"{html.escape(OUR_KIT_WORDS['saved_video'])} <b>{html.escape(f['reel'])}</b>", True,
                           capcut_button if f.get("reel_project") else "")
                   if f["reel"] and f.get("reel_video")
                   else _status(f"{html.escape(KIT_WORDS['in_capcut'])} <b>{html.escape(f['reel'])}</b>", True, capcut_button)
                   if f["reel"] else cal_strip_status(cal["reels"]["v1"]) if cal["reels"].get("v1")
                   else _status(html.escape(KIT_WORDS["not_made"]), False))
    several = f.get("reels") or []
    if several:
        parts = []
        for r in several:
            ps = [x for x in r["photos"]]
            need_previews = need_previews or any(not x["have"] and not x["missing"] for x in ps)
            rs = [f"/kit-photo?kit={kq}&n={x['n']}&size=s&v={quote(x['v'] or '')}" for x in ps]
            rs += [""] * max(0, r["count"] - len(rs))
            st = (_strip(rs, STRIP_REEL, tall=True, again=True) if r["count"]
                  else f"<p class='empty'>{html.escape(KIT_WORDS['reel_empty'])}</p>")
            in_capcut = r["project"] and r["project"] != r.get("video")
            made = (_status(f"{html.escape(KIT_WORDS['in_capcut'])} <b>{html.escape(r['project'])}</b>", True) if in_capcut
                    else _status(f"{html.escape(OUR_KIT_WORDS['saved_video'])} <b>{html.escape(r['project'])}</b>", True) if r["project"]
                    else cal_strip_status(cal["reels"][r["id"]]) if cal["reels"].get(r["id"])
                    else _status(html.escape(KIT_WORDS["not_made"]), False))
            parts.append(f"<div class='onereel' data-reel='{html.escape(r['id'])}' title='{html.escape(OUR_KIT_WORDS['open_this_reel'], quote=True)}'>"
                         f"<div class='rn'>{html.escape(r['name'])}</div>{st}{made}</div>")
        reel_strip = "".join(parts)
        reel_status = (f"<div class='status'><button class='go' id='capcut' type='button'>{html.escape(KIT_WORDS['open_capcut'])}</button></div>"
                       if any(r["project"] and r["project"] != r.get("video") for r in several) else "")

    slides = f["slides"]
    car_pv = None if slides else f.get("design_preview")
    car_strip = (_strip([f"Carousel/{_src(n)}" for n in slides], STRIP_SLIDES) if slides
                 else _preview_strip(kit.name, car_pv) if car_pv
                 else f"<p class='empty'>{html.escape(KIT_WORDS['carousel_none'])}</p>")
    car_status = (KIT_WORDS["preview_of"].format(name=car_pv["name"]) if car_pv
                  else carousel_status(len(slides), f["designs"]))
    car_cta = KIT_WORDS["carousel_open"] if slides or f["designs"] or car_pv else KIT_WORDS["carousel_make"]

    stories = f["stories"]
    sto_pv = None if stories else f.get("story_preview")
    sto_strip = (_strip([f"Stories/{_src(n)}" for n in stories], STRIP_SLIDES, tall=True) if stories
                 else _preview_strip(kit.name, sto_pv, stories=True) if sto_pv
                 else f"<p class='empty'>{html.escape(KIT_WORDS['stories_none'])}</p>")
    sto_status = KIT_WORDS["preview_stories"] if sto_pv else stories_status(len(stories), f["story_designs"])
    sto_cta = KIT_WORDS["stories_open"] if stories or f["story_designs"] or sto_pv else KIT_WORDS["stories_make"]

    def steps_col(piece, made):
        if piece == "reel" and several:
            return cal_reels_box(several, cal)
        if piece == "carousel":
            return cal_piece_box("carousel", made, cal, name=(car_pv or {}).get("name"), design=(car_pv or {}).get("id"))
        return cal_piece_box("reel", made, cal, name=KIT_WORDS["reel"], reel_id="v1")

    reel_sub, car_sub, sto_sub = KIT_WORDS["reel_sub"], KIT_WORDS["carousel_sub"], KIT_WORDS["stories_sub"]
    if vp is not None:
        reel_sub, car_sub, sto_sub = vp.WORDS["reel_sub"], vp.WORDS["carousel_sub"], vp.WORDS["stories_sub"]
        reel_strip = vp.ask_html() + reel_strip

    def card(piece, href, title, ratio, cta, sub, strip, status, wrds=None, went=False):
        return (f"<a class='piece' data-piece='{piece}' href='{html.escape(href)}'><div>"
                + (_step(1, KIT_WORDS["step_make"]) if wrds is not None else "")
                + f"<div class='top'><h2>{html.escape(title)}<span class='ratio'>{ratio}</span></h2><span class='cta'>{html.escape(cta)} &rarr;</span></div>"
                f"<p class='sub'>{html.escape(sub)}</p>{strip}{status}" + ("<p class='went'></p>" if went else "")
                + "</div>" + (f"<div class='words'>{wrds}</div>" if wrds is not None else "") + "</a>")

    import arrange as _arrange
    bare = is_single(rec) and not _arrange.sheet_rows(kit)
    if bare:
        reel_sub = OUR_KIT_WORDS["single_reel_sub"]
        if not f["reel_order"] and not several:
            reel_strip = f"<p class='empty'>{html.escape(OUR_KIT_WORDS['single_reel_none'])}</p>"
        if not f["reel"] and not several:
            talk = single_talk(kit)
            if talk["project"]:
                reel_status = _status(f"{html.escape(OUR_KIT_WORDS['single_talk_made'])} <b>{html.escape(talk['project'])}</b>", True)
            elif talk["cut"]:
                reel_status = _status(html.escape(OUR_KIT_WORDS["single_talk_cut"]), False)
    cards = (card("reel", reel_door(kit.name), KIT_WORDS["reel"], "9:16", REEL_AGAIN if f["reel"] else REEL_CREATE,
                  reel_sub, reel_strip, reel_status, steps_col("reel", bool(f["reel"])), went=True)) if bare else (card("reel", reel_door(kit.name), KIT_WORDS["reel"], "9:16", REEL_AGAIN if f["reel"] else REEL_CREATE,
                  reel_sub, reel_strip, reel_status, steps_col("reel", bool(f["reel"])), went=True)
             + card("carousel", design_door(kit.name), KIT_WORDS["carousel"], "4:5", car_cta, car_sub,
                    car_strip, _status(html.escape(car_status), bool(slides)),
                    steps_col("carousel", bool(slides)))
             + card("stories", design_door(kit.name, stories=True), KIT_WORDS["stories"], "9:16", sto_cta, sto_sub,
                    sto_strip, _status(html.escape(sto_status), bool(stories))))

    pieces_class = ""
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True:
        try:
            import kit_covers
            said = kit_covers.talks(kit)
            clips = kit_covers.clips_of(kit)
            own = kit_covers.first_photos(kit, rec) if kit_covers.fresh(f, cal, said, clips) else {}
            if own:
                new = kit_covers.first_html(kit, own, {"reel": reel_door(kit.name), "carousel": design_door(kit.name), "stories": design_door(kit.name, stories=True)},
                                            {"reel": REEL_CREATE, "carousel": KIT_WORDS["carousel_make"], "stories": KIT_WORDS["stories_make"]})
                pieces_class = "first"
            else:
                capcut = (f"<div class='status'><button class='go' id='capcut' type='button'>{html.escape(KIT_WORDS['open_capcut'])}</button></div>"
                          if (any(r["project"] and r["project"] != r.get("video") for r in several) if several else f["reel"] and f.get("reel_project")) else "")
                car_set, sto_set = carousel_shown(kit, rec), stories_shown(kit, rec)
                cars = kit_covers.designs(kit, cal, "carousel", car_strip if slides else "", car_set.get("design") if slides else None, car_set["files"])
                stos = kit_covers.designs(kit, cal, "stories", sto_strip if stories else "", sto_set.get("design") if stories else None, sto_set["files"])
                new_design = lambda rows, st="": f"/design.html?kit={kq}{st}" + ("&new=1" if rows else "")
                new = (kit_covers.box_html("reel", KIT_WORDS["reel"], "9:16", reel_sub, kit_covers.reels_html(kit, f, cal, said, KIT_WORDS, OUR_KIT_WORDS, clips), capcut, reel_door(kit.name) + ("&new=1" if any(x[1] for x in clips.values()) or several or f["reel_order"] or f["reel"] or said else ""))
                       + kit_covers.box_html("carousel", KIT_WORDS["carousel"], "4:5", car_sub, kit_covers.designs_html(kit, "carousel", cars, KIT_WORDS), "", new_design(cars))
                       + kit_covers.box_html("stories", KIT_WORDS["stories"], "9:16", sto_sub, kit_covers.designs_html(kit, "stories", stos, KIT_WORDS), "", new_design(stos, "&kind=stories")))
                pieces_class = "covers"
            cards = new
        except (Exception, SystemExit) as ex:
            say(f"kit page: the covers couldn't be drawn, so the older boxes show ({ex.__class__.__name__}: {str(ex)[:120]})")
            pieces_class = ""

    bits = []
    singles = _jpgs(kit / "Singles")
    if singles:
        bits.append(f"<span class='bit'>{html.escape(OUR_KIT_WORDS['single'] if len(singles) == 1 else OUR_KIT_WORDS['singles'].format(n=len(singles)))} "
                    f"<button class='go small' type='button' data-sub='Singles'>{html.escape(OUR_KIT_WORDS['open_folder'].format(sub='Singles'))}</button></span>")
    if _jpgs(kit / "Covers"):
        bits.append(f"<span class='bit'>{html.escape(OUR_KIT_WORDS['cover'])} "
                    f"<button class='go small' type='button' data-sub='Covers'>{html.escape(OUR_KIT_WORDS['open_folder'].format(sub='Covers'))}</button></span>")
    canva = rec.get("canva") if isinstance(rec.get("canva"), dict) else {}
    links = []
    for key, label in (("carousel", OUR_KIT_WORDS["canva_carousel"]), ("cover", OUR_KIT_WORDS["canva_cover"])):
        c = canva.get(key)
        if isinstance(c, dict) and isinstance(c.get("edit_url"), str) and c["edit_url"].startswith("https://"):
            links.append(f"<a class='go small' href='{html.escape(c['edit_url'])}' target='_blank' rel='noopener'>{html.escape(label)}</a>")
    st = canva.get("stories") if isinstance(canva.get("stories"), dict) else {}
    for n_, d in sorted(((k, v) for k, v in st.items() if str(k).isdigit()), key=lambda x: int(x[0])):
        if isinstance(d, dict) and isinstance(d.get("edit_url"), str) and d["edit_url"].startswith("https://"):
            links.append(f"<a class='go small' href='{html.escape(d['edit_url'])}' target='_blank' rel='noopener'>{html.escape(OUR_KIT_WORDS['canva_story'].format(n=int(n_)))}</a>")
    if links:
        bits.append(f"<span class='bit'>{html.escape(OUR_KIT_WORDS['in_canva'])} " + " ".join(links) + "</span>")
    also = f"<div class='also'><p class='line'>{''.join(bits)}</p><p class='went'></p></div>"

    points = vp is None and is_pointing(kit, rec)
    folders = (f"<p class='folders'><button class='go' type='button' data-sub=''>{html.escape(KIT_WORDS['open_kit'])}</button> "
               + ("" if bare else f"<button class='go' type='button' id='kpFind'>{html.escape(OUR_KIT_WORDS['find_photos'])}</button> " if points
                  else f"<button class='go' type='button' data-sub='Photos'>{html.escape(KIT_WORDS['open_photos'])}</button> ") +
               f"<a class='go' id='queueLink' href='/calendar'>{html.escape(KIT_WORDS['my_queue'])} &rarr;</a></p>"
               "<p class='went' id='folderWent'></p>")

    add_tail = ""
    points_strip = ""
    if points:
        import kit_points
        points_strip = ("<style>body:not(.live) #kpFind,body:not(.live) #kpStrip{display:none}</style>"
                        + kit_points.banner_tag(kit))
        add_tail = "<script>" + FIND_SCRIPT + "</script>"
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True and photos_dir(kit, rec) == kit / "Photos":
        folders = folders.replace(f"<a class='go' id='queueLink'", f"<button class='go' type='button' id='kitAdd'>{html.escape(OUR_KIT_WORDS['add_photos'])}</button> "
                                  "<a class='go' id='queueLink'", 1)
        add_tail += ("<script src='/box.js'></script><script>" + ADD_SCRIPT.replace("__CANT__", json.dumps(OUR_KIT_WORDS["add_photos_cant"])) + "</script>")

    lede, style, tail, trail = KIT_WORDS["lede"], "", "", None
    try:
        import photo_words
        pw_html, pw_css, pw_tail = ("", "", "") if bare else photo_words.page_parts(kit, rec)
        pw_html = re.sub(r"(<div\b[^>]*\bid=(['\"])pwMore\2)", r"\1 style='display:none!important'", pw_html, count=1)
    except Exception:
        pw_html, pw_css, pw_tail = "", "", ""
    if bare:
        lede = OUR_KIT_WORDS["single_lede"]
    if vp is not None:
        lede = vp.WORDS["lede"]
        folders = vp.strip_html(kit) + "<p class='went' id='folderWent'></p>"
        style = "\n" + vp.CSS
        tail = (f"<script type='application/json' id='vault-words'>{vp.page_words()}</script><script>{vp.SCRIPT}</script>")
        trail = [(vp.WORDS["back"], "/make-posts#kits"), (name, None)]

    try:
        fan, fan_need = fan_facts(kit, rec, f["reel_order"])
    except Exception:
        fan, fan_need = [], False
    need_previews = need_previews or fan_need

    import words_page
    page_words = {k: KIT_WORDS[k] for k in ("opening_capcut", "capcut_unreached", "how_often", "how_often_b", "adding", "cant_add", "not_saved",
                                            "which_title", "which_text", "c_putting")}
    page_words.update({k: OUR_KIT_WORDS[k] for k in ("opening", "unreached")})
    page_words["saved_copy"] = OUR_KIT_WORDS["saved_copy"].format(name=name)
    page_words["rhythms"] = list(words_page.RHYTHMS)
    rename_html = rename_tail = ""
    if vp is None:
        rw = {"go": OUR_KIT_WORDS["rename_go"], "save": OUR_KIT_WORDS["rename_save"], "cancel": OUR_KIT_WORDS["rename_cancel"],
              "label": OUR_KIT_WORDS["rename_label"], "note": OUR_KIT_WORDS["rename_note"], "saved": OUR_KIT_WORDS["rename_saved"],
              "didnt": OUR_KIT_WORDS["rename_didnt"], "max": posts.SHOWN_NAME_MAX}
        rename_html = (f"<div class='rnkit' id='rnKit'><button class='rnk-go' type='button' id='rnGo'>&#9998; {html.escape(rw['go'])}</button>"
                       f"<form class='rnk-form' id='rnForm' hidden><label class='rnk-lab' for='rnName'>{html.escape(rw['label'])}</label>"
                       f"<input id='rnName' type='text' maxlength='{posts.SHOWN_NAME_MAX}' autocomplete='off'>"
                       f"<button class='go small' type='submit' id='rnSave'>{html.escape(rw['save'])}</button>"
                       f"<button class='rnk-go' type='button' id='rnNo'>{html.escape(rw['cancel'])}</button>"
                       f"<span class='rnk-note'>{html.escape(rw['note'])}</span></form>"
                       f"<span class='went' id='rnWent' role='status'></span></div>")
        rename_tail = (f"<script type='application/json' id='kit-rename-words'>{json.dumps(rw, ensure_ascii=True).replace('<', chr(92) + 'u003c')}</script>"
                       f"<script>{RENAME_SCRIPT}</script>")
        style += RENAME_CSS
        if trail is None and posts.clean_shown_name(rec.get("shown_name")):
            trail = [(look.CRUMB_WORDS["post_kit"].format(shoot=name), None)]
    ideas_html = ideas_css = ideas_tail = ""
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True:
        try:
            import ideas_page
            ideas_html, ideas_css, ideas_tail = ideas_page.kit_section(kit)
            folders = folders.replace("<p class='went' id='folderWent'></p>",
                                      ideas_page.footage_line(kit) + "<p class='went' id='folderWent'></p>", 1)
        except (Exception, SystemExit) as e:
            say(f"kit page: the ideas couldn't be drawn ({e.__class__.__name__}: {str(e)[:120]})")
            ideas_html = ideas_css = ideas_tail = ""
    head_fan = ""
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True:
        srcs = head_photos(kit, rec)
        if srcs:
            head_fan = "<div class='kcol' aria-hidden='true'>" + "".join(f"<img src='{html.escape(u, quote=True)}' alt=''>" for u in srcs) + "</div>"
            style += HEAD_CSS
    page = (_head(name + " · Post kit", style + pw_css + ideas_css + REEL_OPEN_CSS + (kit_covers.CSS if pieces_class else ""))
            + f"<body data-kit='{html.escape(kit.name)}' data-name='{html.escape(name)}' data-rhythm='{'1' if steps['rhythm'] else ''}'"
            + (" data-vault='1'" if vp is not None else "") + "><div class='wrap'>" + _bar(when_words, kit.name, trail) + points_strip
            + f"<header class='head'><span class='eyebrow'>{html.escape(KIT_WORDS['eyebrow'])}</span><h1>{html.escape(name)}<em>.</em></h1>{rename_html}"
            f"<p class='lede'>{html.escape(lede)}</p>{folders}{head_fan}</header>{pw_html}"
            f"{ideas_html}<div id='pieces' class='{pieces_class}'>{cards}</div>{also}</div>"
            + ASK_BOX +
            f"<script type='application/json' id='kit-words'>{json.dumps(page_words, ensure_ascii=True).replace('<', chr(92) + 'u003c')}</script>"
            f"<script type='application/json' id='kit-fan'>{json.dumps(fan, ensure_ascii=True).replace('<', chr(92) + 'u003c')}</script>"
            f"<script>{SCRIPT}</script>{tail}{pw_tail}{rename_tail}{add_tail}{ideas_tail}<script>{kit_covers.OPEN_SCRIPT if pieces_class else REEL_OPEN_SCRIPT}</script>"
            f"{_putday()}</body></html>")
    return page, need_previews


REEL_OPEN_SCRIPT = r"""
(function(){
  const kit = document.body.dataset.kit;
  document.querySelectorAll('.piece[data-piece=reel] .onereel[data-reel]').forEach(function(el){
    el.addEventListener('click', function(e){ e.preventDefault(); e.stopPropagation();
      location.href = '/reel.html?kit=' + encodeURIComponent(kit) + '&reel=' + encodeURIComponent(el.dataset.reel); });
  });
})();
"""
REEL_OPEN_CSS = (".onereel[data-reel]{cursor:pointer;border-radius:12px;padding:6px;margin:.4rem -6px 0;transition:background .15s}"
                 ".onereel[data-reel]:hover{background:var(--sand-l)}.onereel[data-reel]:hover .rn{text-decoration:underline}")

FIND_SCRIPT = r"""
(function(){
  const b = document.getElementById('kpFind'), went = document.getElementById('folderWent');
  if (!b) return;
  b.onclick = async function(){
    if (typeof window.kit_points_find !== 'function') return;
    b.disabled = true;
    try { await window.kit_points_find(went); } catch (e) {}
    b.disabled = false;
  };
})();
"""

ADD_SCRIPT = r"""
(function(){
  const b = document.getElementById('kitAdd'), went = document.getElementById('folderWent');
  if (!b) return;
  b.onclick = function(){
    if (typeof window.open_new_kit_box !== 'function') { if (went) went.textContent = __CANT__; return; }
    if (went) went.textContent = '';
    window.open_new_kit_box({mode: 'add', kit: document.body.dataset.kit, onDone: function(j){
      if (went) went.textContent = (j && j.words) || '';
      setTimeout(function(){ location.reload(); }, 1200);
      return false; }});
  };
})();
"""

RENAME_CSS = """
body:not(.live) #kitAdd{display:none}
.rnkit{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap;margin-top:-.2rem}
.rnk-go{background:none;border:0;padding:2px 0;font:500 13px/1.2 var(--sans);color:var(--ink-2);cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.rnk-go:hover{color:var(--ink)}
.rnk-form{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap}.rnk-form[hidden]{display:none}
.rnk-lab{font-size:13px;color:var(--ink-2)}
.rnk-form input{font:600 16px/1.2 var(--sans);padding:8px 11px;border-radius:10px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink);min-width:0;width:min(22em,70vw)}
.rnk-form input:focus{outline:none;border-color:var(--coral)}
.rnk-note{flex-basis:100%;font-size:12.5px;color:var(--ink-2)}
.rnkit .went{margin:0}
body:not(.live) .rnkit{display:none}
"""
RENAME_SCRIPT = r"""
(function(){
  const go = document.getElementById('rnGo'), form = document.getElementById('rnForm'), box = document.getElementById('rnName'),
        went = document.getElementById('rnWent'), save = document.getElementById('rnSave');
  if (!go || !form) return;
  let RW = {}; try { RW = JSON.parse(document.getElementById('kit-rename-words').textContent); } catch (e) {}
  const kit = document.body.dataset.kit, old = document.body.dataset.name || '';
  function shut(){ form.hidden = true; go.hidden = false; }
  go.onclick = function(){ went.textContent = ''; form.hidden = false; go.hidden = true; box.value = old; box.focus(); box.select(); };
  document.getElementById('rnNo').onclick = shut;
  box.onkeydown = function(e){ if (e.key === 'Escape') shut(); };
  form.addEventListener('submit', async function(e){
    e.preventDefault();
    const v = box.value.trim();
    if (v === old) { shut(); return; }
    save.disabled = true;
    let r = null;
    try { r = await (await fetch('/kit-rename', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({shoot: kit, name: v})})).json(); }
    catch (err) { r = null; }
    save.disabled = false;
    if (r && r.ok) { went.textContent = RW.saved || ''; shut(); if (r.changed) location.reload(); return; }
    went.textContent = (r && r.words) || RW.didnt || '';
  });
})();
"""


def page_html(kit):
    return build_page(kit)[0]


def write_page(kit):
    page = page_html(kit)
    tidy_own_files(kit)
    _write_text_whole(page_path(kit), page)
    return page_path(kit)


def show(kit):
    rec = load_rec(kit)
    say(f"{rec.get('name', kit.name)}  ({kit})")
    import arrange
    rows = arrange.sheet_rows(kit)
    if is_pointing(kit, rec):
        import kit_points
        ph, vi = kit_points.count(kit)
        say(f"  Photos: {ph} (and {vi} video{'s' if vi != 1 else ''}), used where they are; nothing is copied. kit_points.py status says whether they can be reached.")
    else:
        say(f"  Photos: {len(rows) if rows else len(photo_files(photos_dir(kit, rec)))} in {photos_dir(kit, rec)}")
    p = rec.get("picks", {})
    if p:
        say("  Picks: " + ", ".join(f"{k} {len(v)}" for k, v in p.items() if v))
    for k, v in rec.get("made_pieces", {}).items():
        say(f"  {k.capitalize()}: {len(v)} made")
    if rec.get("reel"):
        say(f"  Reel: CapCut project \"{rec['reel']['project']}\"")
    say(f"  Page: {page_path(kit)}" if page_path(kit).exists() else "  Page: not yet")


def read_their_file(path):
    return Path(path).read_text(encoding="utf-8-sig")


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("start"); st.add_argument("words", nargs="?"); st.add_argument("--night"); st.add_argument("--shoot"); st.add_argument("--folder"); st.add_argument("--name")
    t = sub.add_parser("told"); t.add_argument("words")
    tt = t.add_mutually_exclusive_group(required=True)
    tt.add_argument("--text", help="what they said, word for word")
    tt.add_argument("--text-file", help="the same, read from a UTF-8 text file (so on a PC it never passes through "
                                        "the command line, which can change quotes and $)")
    sh = sub.add_parser("sheet"); sh.add_argument("words")
    shw = sh.add_mutually_exclusive_group()
    shw.add_argument("--from-before", dest="way", action="store_const", const="before",
                     help="only when the photo list can't be read: number from the list kept from the time before")
    shw.add_argument("--number-again", dest="way", action="store_const", const="again",
                     help="only when the photo list can't be read and there is none from before, and only when they say so: number the photos from 1")
    pk = sub.add_parser("picks"); pk.add_argument("words")
    for k in ("singles", "stories", "carousel", "reel", "cover"):
        pk.add_argument(f"--{k}")
    pk.add_argument("--for-reel", help="with --reel, when the shoot has several reels: the reel this pick is for, by "
                                       "its name (without it: the reel being worked on on the reel page)")
    sub.add_parser("build").add_argument("words")
    sa = sub.add_parser("set-aside", help="files of theirs that went into the kit's hidden folder with the Assistant's earlier slides: list them, or put one back")
    sa.add_argument("words"); sa.add_argument("--bring-back", metavar="NAME", help="put this one back in the folder it came from, under a free name")
    rl = sub.add_parser("reel-made"); rl.add_argument("words"); rl.add_argument("--project", required=True)
    rl.add_argument("--picks", help="the order it was made in, as reel.py read it (19,4,10+,14-), when not Claude's pick")
    sub.add_parser("facts").add_argument("words")
    w = sub.add_parser("words"); w.add_argument("words", nargs="?"); w.add_argument("--file")
    sub.add_parser("page").add_argument("words")
    sub.add_parser("show").add_argument("words")
    rn = sub.add_parser("rename", help="change the name the Assistant shows for a post kit (its folders are never renamed)")
    rn.add_argument("words"); rn.add_argument("--to", required=True)
    sub.add_parser("mend", help="on their yes only: a post kit whose own record is damaged gets a readable one again").add_argument("words")
    v = sub.add_parser("voice"); v.add_argument("--sample-file"); v.add_argument("--never-file"); v.add_argument("--audience", choices=["clients", "photographers", "both"])
    a = ap.parse_args()

    if a.cmd == "voice":
        sample = read_their_file(a.sample_file) if a.sample_file else None
        never = read_their_file(a.never_file) if a.never_file else None
        try:
            vv = set_voice(sample, never, a.audience)
        except OSError as e:
            say("STOP: " + (getattr(e, "words", None) or studio_file.OUR_WORDS["not_saved"]))
            return 1
        say(f"Voice: {len(vv.get('samples', []))} captions of theirs, {len(vv.get('never', []))} they'd never write, for {vv.get('audience', 'both')}.")
        return 0
    if a.cmd == "words":
        say(WORDS_MOVED)
        return 2
    if a.cmd == "start":
        full = studio_file.own_disk_full()
        if full:
            say("STOP: " + full)
            return 1
        if a.night:
            if not a.shoot:
                say("STOP: --night needs --shoot s1.")
                return 1
            kit = start_from_night(a.night, a.shoot)
        elif a.folder:
            kit = start_from_folder(a.folder, a.name)
        elif a.words:
            kit = find_kit(a.words)
            rec = load_rec(kit)
            if not rec.get("photos") and not is_pointing(kit, rec):
                names_now = [f.name for f in photo_files(photos_dir(kit, rec))]

                def note(rec):
                    if not rec.get("photos"):
                        rec["photos"] = names_now
                update_rec(kit, note)
        else:
            say("STOP: say which shoot (a few words, --night/--shoot, or --folder).")
            return 1
        rec = load_rec(kit)
        say(f"Kit: {kit}")
        say(f"{len(rec.get('photos', []))} photos" + (f" at {rec['photos_dir']}" if rec.get("photos_dir") else "") + ". Next: kit.py sheet (it numbers the photos for the pages), then show the post kit. Nothing is picked or made until they ask.")
        return 0
    kit = find_kit(a.words)
    if a.cmd == "mend":
        got = mend(kit)
        say(REC_WORDS[{"ok": "reads", "prev": "mended_prev", "prev_gone": "mended_prev_none", "fresh": "mended", "gone": "mended_none", "none": "no_record"}[got]].format(kit=kit.name))
        now = load_rec(kit) if got in ("fresh", "gone") else {}
        if now and not now.get("date") and not now.get("vault") and not now.get("singles"):
            say(REC_WORDS["mended_date"])
        return 0
    if a.cmd == "told":
        said = a.text
        if a.text_file:
            try:
                said = read_their_file(a.text_file)
            except (OSError, UnicodeDecodeError) as e:
                say(f"STOP: I couldn't read {a.text_file} ({e.__class__.__name__}). Nothing kept.")
                return 1
        told(kit, said); say("Kept."); return 0
    if a.cmd == "sheet":
        return sheet(kit, way=a.way)
    if a.cmd == "picks":
        return cmd_picks(kit, a)
    if a.cmd == "build":
        return build(kit)
    if a.cmd == "set-aside":
        return bring_back(kit, a.bring_back) if a.bring_back else set_aside(kit)
    if a.cmd == "reel-made":
        if a.picks and not re.fullmatch(r"\d+[+-]?(,\d+[+-]?)*", a.picks.replace(" ", "")):
            say("STOP: --picks is the photo numbers in order, like 19,4,10+,14-. Nothing was noted."); return 2
        note_reel(kit, a.project, picks_text=(a.picks or "").replace(" ", "") or None); say("Noted. The reel is on the kit page."); return 0
    if a.cmd == "facts":
        say(json.dumps(facts(kit), indent=1, ensure_ascii=False)); return 0
    if a.cmd == "page":
        say(str(write_page(kit))); return 0
    if a.cmd == "rename":
        load_rec(kit)
        try:
            r = set_shown_name(kit, a.to)
        except RenameTrouble as e:
            say(f"STOP: {e} Nothing was changed."); return 2
        if not r["changed"]:
            say(f"Already called \"{r['name']}\". Nothing was changed."); return 0
        say(f"Renamed. The Assistant now shows this post kit as \"{r['name']}\". Its folder and their photo folder keep their names: nothing on the drive was renamed.")
        return 0
    if a.cmd == "show":
        show(kit); return 0


if __name__ == "__main__":
    sys.exit(main())
