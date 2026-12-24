#!/usr/bin/env python3
"""The post kit: everything for one shoot's social posts, in one folder, made at once.

    Your Content/2026-06-24 Beach/
      Photos/                  the finished photos (moved in from the drop box, or left where
                               Lightroom exported them and pointed to; never changed)
      Singles/                 the single posts, sized for Instagram (fit within 1080 x 1350)
      Carousel/                the slides in order, all 1080 x 1350 (padded so they match)
      Stories/                 story frames, 1080 x 1920
      Covers/                  the reel cover
      .kit/                    hidden: the Studio's own files, so the photographer sees only photo
                               folders (Dustin, Oct 30). The kit page (Post kit.html), Reel.txt, and the
                               kit's records. (An older kit may also hold words.json and Captions and
                               hooks.txt from before Nov 10: left where they are, never read, never shown.)
                               The page is shown through the posting server, never opened as a file.
                               Also here: slides-older/<time>/ (plain carousel slides a new order
                               replaced: moved here, never deleted, with moved.json saying what moved)
                               and slides-new/ (where new slides are made before any goes into Carousel).

Claude does the choosing and the writing; this does the files. Nothing posts.

    python3 kit.py start "beach"                       the kit for a shoot in Content (a few words find it)
    python3 kit.py start --night "<backup>" --shoot s1    a shoot the Studio backed up: finds their export folder,
                                                       makes the kit folder, points Photos at the exports
    python3 kit.py start --folder "<any folder of finished photos>" [--name "..."]
    python3 kit.py told "beach" --text "..."           what they said when asked about the shoot
    python3 kit.py told "beach" --text-file said.txt   the same, from a UTF-8 file (best on a PC: their words never
                                                       pass through the command line, which can change quotes and $)
    python3 kit.py sheet "beach"                       numbered contact sheets of the photos (reel.py's)
    python3 kit.py picks "beach" --singles 3,17,22 --stories 5,9,30,41 --carousel 1,4,8,12,15,19,23 --reel 2,6,... [--cover 2]
    python3 kit.py build "beach"                       Singles, Carousel, Stories from the picks (reel via reel.py)
    python3 kit.py set-aside "beach" [--bring-back "<name>"]   files of theirs (a slide they retouched) that were set aside
                                                       with the Assistant's earlier slides: list them, or put one back
    python3 kit.py facts "beach"                       the shoot's facts (the day, the picks, what they said), as JSON
    python3 kit.py page "beach"                        rebuild Post kit.html
    python3 kit.py voice --sample-file posted.txt --never-file never.txt --audience both
                                                       how they write for Instagram (asked once; in the Studio File)
    python3 kit.py show "beach"
    python3 kit.py rename "beach" --to "Beach day"      the name the Assistant SHOWS for the kit (shown_name in its record,
                                                       v35); the kit's folder and their photo folder are never renamed

The words for a post (Nicole's v20, Nov 10) are not written here: each piece's caption (and a reel's hooks) are
written on its words page (words_page.py) and through words.py (show, ask, answer, draft), and kept in
.kit/post-words.json. `kit.py words` only says so. There are no hashtags and no short caption (Dustin, Nov 10).

Exit: 0 done, 1 problem, 2 nothing there, 7 the export folder could not be found (ask).

A Mac and a PC (Nov 6): the pictures are the Mac's own sips on a Mac, exactly as before, and on a PC Pillow
through pictures.py (the photo the right way up, Adobe RGB turned into sRGB, HEIC when pillow-heif is there).
Everything else the two computers do differently (saving over a file, giving a file its name, the lock, "has
that run ended?", how long a path may be) goes through this_computer.py. Every text file is UTF-8 on both.
"""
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
import exif_read  # noqa: E402
import brand  # noqa: E402
import look  # noqa: E402  (the font, the colours and the rules every page shares)
import pictures  # noqa: E402
import posts  # noqa: E402
import record_file  # noqa: E402  ("can't read it" is never "nothing there")
import studio_file  # noqa: E402
import this_computer  # noqa: E402

REEL_PY = HERE.parent.parent / "assistant-make-a-reel" / "scripts" / "reel.py"
PHOTO = posts.PHOTO
# Instagram's shapes, checked Oct 30, 2026 (Sked Social, posteverywhere.ai): feed posts 4:5 (1080x1350) are the
# safe default; 3:4 is in-app only; the profile grid shows a 3:4 tile cut from the middle of each post, so a 4:5
# post loses a sliver off each side there; every slide of a carousel takes the first slide's shape; stories and
# reels are 9:16 (1080x1920), with the grid showing the middle 3:4 of a reel's cover.
SINGLE = (1080, 1350)        # 4:5
CAROUSEL = (1080, 1350)      # 4:5, every slide the same
STORY = (1080, 1920)         # 9:16
COVER = (1080, 1920)         # the reel cover, 9:16; the grid shows its middle 3:4
GRID = (1080, 1440)          # 3:4, what the profile grid shows of a post
WIDEST = 1.91                # the widest Instagram keeps a feed photo; wider gets trimmed
PAD_DARK = "1A1A1C"
PAD_WHITE = "FFFFFF"
TOP_BIAS = 0.4               # when a tall photo is trimmed to 4:5, take 40% of the cut from the top, 60% from the bottom (faces sit high)
CAROUSEL_MOST = 20           # Instagram's own limit for one carousel (arrange.py's LIMITS says the same to the page)
KINDS = ("reel", "carousel", "singles", "stories")


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        # A PC only: when whatever reads this output has gone away, Windows' C runtime reports it as "invalid
        # argument" (EINVAL), not as a broken pipe: the pipe's ERROR_NO_DATA is not in its list of errors, and
        # Microsoft's errno docs say an unlisted one becomes EINVAL. The work goes on, as it does on a Mac.
        # A Mac: anything else is raised, exactly as before.
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):   # unproven on a real PC
            raise


# ---------- finding a kit ----------

def rec_path(kit):
    return kit / ".kit" / "kit.json"


# Ours, drafts (the review of Dec 24): a post kit's own record (kit.json) that is there and can't be read.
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
    """A post kit's record is there and can't be read, and no version before can stand in. `words`: the plain line.
    (A ValueError too, as a damaged one always was, so whoever caught that still does.)"""

    def __init__(self, kit, damaged):
        super().__init__(rec_path(Path(kit)))
        self.kit, self.damaged = Path(kit), damaged
        self.words = REC_WORDS["damaged" if damaged else "busy"].format(kit=self.kit.name)

    def __str__(self):
        return self.words


_REC_BAD = {}                       # a record's path -> the version of it (time, size) that already read as bad: not waited for again


def _look_rec(kit):
    """(the record or None, how): "ok", "none" (no record), "prev" (damaged, or missing, beside a good version
    before), "busy", "damaged"."""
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
    """The post kit's record; {} when it has none. A damaged one is read from the version before (kit.prev.json) when
    there is a good one; else, and when it won't open just now, RecordUnread, never {}."""
    rec, how = _look_rec(kit)
    if how in ("busy", "damaged"):
        raise RecordUnread(kit, how == "damaged")
    return rec if rec is not None else {}


def _plain_stop(kind, e, tb, _was=sys.excepthook):
    """Any command that meets a post kit's record it can't read ends in the plain line and the way on, never in a
    Python error. (Only what nothing caught gets here.)"""
    if not isinstance(e, RecordUnread):
        return _was(kind, e, tb)
    say("STOP: " + e.words)
    if e.damaged:
        say(REC_WORDS["way_on"].format(kit=e.kit.name))
        say(REC_WORDS["way_on_lost"])


sys.excepthook = _plain_stop


def hidden(kit):
    """The kit's hidden folder, made and hidden if it isn't yet."""
    d = kit / ".kit"
    d.mkdir(exist_ok=True)
    posts.hide(d)
    return d


# The Studio's own files in a kit. They used to sit at the top of the kit folder beside the photo folders;
# since Oct 30 they live in the hidden folder, so the photographer sees only Photos, Singles, Carousel,
# Stories and Covers. A kit made before that is tidied the next time its page is written: each of these
# is moved into the hidden folder (never deleted, never overwritten).
OWN_FILES = ("Post kit.html", "Captions and hooks.txt", "Reel.txt")


def own_file(kit, name):
    return hidden(kit) / name


def page_path(kit):
    return own_file(kit, "Post kit.html")


def tidy_own_files(kit):
    """Move the Studio's own files from the top of the kit into the hidden folder. Returns what moved."""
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
                this_computer.rename(old, new)          # a Mac: exactly os.rename; a PC: patient if it is held open
            except (FileExistsError, this_computer.HeldOpen):
                continue        # only ever on a PC (a name taken a moment ago, or the file held open): left where it is, for next time
            moved.append(name)
    return moved


def save_rec(kit, rec):
    """Whole or not at all, and the version before kept beside it as kit.prev.json (record_file.write_whole). The bytes
    of kit.json are what they always were. A save that fails leaves the record as it was, and no scratch copy."""
    record_file.write_whole(hidden(kit) / "kit.json", rec, prev=True, indent=1, ensure_ascii=False)


def _drop_scratch(tmp):
    """Remove one of the Assistant's own scratch files, made a moment ago by this process; never a real file."""
    try:
        tmp.unlink()
    except OSError:
        pass


def _write_text_whole(path, text):
    """A text file of the kit's, in UTF-8 on both computers, written in full under a scratch name beside it and
    only then put in its place. A failure part way (a full drive, a character the old way could not write) leaves
    the earlier file exactly as it was, never an empty or half-written one."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()        # our own scratch copy, never the real file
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
    """A kit folder in Content from a few words of its name (or the exact folder name, or a path)."""
    p = Path(words)
    if p.is_dir() and (p / ".kit").is_dir():
        return p
    h = posts.need_home()
    content = h / posts.CONTENT_NAME
    if (content / words).is_dir():
        return content / words
    w = [x for x in re.split(r"[^a-z0-9]+", words.lower()) if x]
    def _shown(d):                              # the name they renamed it to (v35): asked for by that name too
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
    """The vault (v29): the one post kit whose numbered list points at every other kit's photos (vault.py)."""
    return isinstance(rec, dict) and rec.get("vault") is True


def is_single(rec):
    """A single post (v33, one_video.py): one video with a home the Assistant made for it, and no photos."""
    return isinstance(rec, dict) and rec.get("single") is True


# ---------- the name the Assistant shows (Nicole's v35, section 1) ----------
# Renaming a post kit changes ONE thing: "shown_name" in the kit's own record. Never the kit's folder, never the
# record's "name" or "folder" (what it was made as, and how it is found), never their photo folder. The names it
# had before are kept in the record ("shown_names_before", the last SHOWN_BEFORE_KEEP). Ours, every line a draft.
SHOWN_BEFORE_KEEP = 12
RENAME_LOCK_WAIT = 10.0                 # seconds a rename waits for another writer of the kit's record
RENAME_WORDS = {
    "empty": "Type a name first.",
    "long": "That name is too long. Keep it under {n} letters.",
    "vault": "My vault keeps its name.",
    "busy": "This post kit is busy right now. Try again in a moment.",
    "unread": "I can't read this post kit's record right now, so nothing was changed.",
    "not_text": "That didn't arrive the way it should have. Reload the page and try again.",
}


class RenameTrouble(Exception):
    """A rename that was refused. .why is a key of RENAME_WORDS; str() is the plain words."""

    def __init__(self, why, **fill):
        self.why = why
        super().__init__(RENAME_WORDS[why].format(**fill))


def shown_name(kit, rec=None):
    """The name the Assistant shows for this kit: posts.shown_name, the ONE place it is read (what they renamed
    it to, else the name it was made under, else the folder's name without its date)."""
    if rec is None:
        try:
            rec = load_rec(kit)
        except (OSError, ValueError):
            rec = {}
    return posts.shown_name(rec, short_name(Path(kit).name))


def set_shown_name(kit, name):
    """Rename what the Assistant shows for this post kit. Returns {"name", "changed"}. Only "shown_name" (and the
    list of names before it) in the kit's own record is written, under kit.lock; the same name again writes
    nothing (safe twice). Refused (RenameTrouble, nothing written): not text, empty, over posts.SHOWN_NAME_MAX,
    the vault, a record that can't be read, a lock held by another writer for too long."""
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
    """A kit's photos as plain files, for the few readers that want them so (a tile, the facts): the files in its
    photos folder, exactly as before; for the vault, the photos its list points at that are there right now."""
    rec = rec if rec is not None else load_rec(kit)
    if is_vault(rec):
        import vault
        return vault.files(kit)
    if is_pointing(kit, rec):
        # ours (kit points): a post kit that points at its photos has no Photos folder: the ones that can be read
        # right now, where they are (a count never comes from here: photo_count)
        import kit_points
        return kit_points.files_here(kit)
    return photo_files(photos_dir(kit, rec))


def is_pointing(kit, rec=None):
    """ours (kit points): does this post kit POINT at its photos and videos where they are (kit_points.py), rather
    than hold copies (no flag) or keep one folder (photos_dir)? By its record alone."""
    import kit_points
    return kit_points.is_pointing(kit, rec)


def photo_count(kit, rec=None):
    """ours (kit points): how many photos the kit has. A pointing kit: from its record, the same with every drive
    unplugged ("can't read it" is never "it is empty"). Any other kit: the files in its photos folder, as ever."""
    rec = rec if rec is not None else load_rec(kit)
    if is_pointing(kit, rec):
        import kit_points
        return kit_points.count(kit)[0]
    return len(photo_list(kit, rec))


def _vault_rows(kit, rows):
    """Rows of a numbered list as they are; for the vault's list (its rows name the post kit each photo is in),
    with `file` as where each photo is today. ours (kit points): a pointing kit's rows (they carry "kp") the same
    way, through its record: the real file, or a place that is never there when it can't be used right now."""
    if any(isinstance(x, dict) and isinstance(x.get("kit"), str) for x in rows):
        import vault
        return vault.with_files(kit, rows)
    if any(isinstance(x, dict) and isinstance(x.get("kp"), str) for x in rows):
        import kit_points
        return kit_points.with_files(kit, rows)
    return rows


# ---------- how long a path may be (a PC only) ----------
#
# On a PC a file whose full address (the drive, every folder on the way, its own name) passes 260 characters
# can't be opened in File Explorer, and the Assistant's own hidden files can't pass it either unless long paths
# are switched on. So a kit, or a piece of one, that would be that long is stopped in plain words before
# anything is made or moved. A Mac has no such limit: none of this ever stops anything there.

LONG_WORDS = ("on a PC a file's full address, counting the drive, every folder on the way and its own name, can be "
              "at most 260 characters")


def _scratch(p):
    """The scratch name a picture is written under before it gets its own (see shape())."""
    p = Path(p)
    return p.with_name(f".part-{os.getpid()}-{p.name}")


def _too_long(shown=(), own=()):
    """The paths a PC could not take, from `shown` (files the photographer opens: held to 260 characters, as File
    Explorer is) and `own` (the Assistant's hidden files and scratch pictures: 260 too, unless long paths are on).
    A Mac: none, ever."""
    if not this_computer.WINDOWS:
        return []
    return ([Path(p) for p in shown if this_computer.path_too_long(p)]
            + [Path(p) for p in own if this_computer.records_path_too_long(p)])


# The longest name the photo pickers keep in a kit's hidden folder (.kit/previews): arrange.failed_mark, a photo's
# number, the big copy's size, a six-letter tag, the photo's size in bytes (room for ten digits, up to 9 GB) and its
# time to the billionth of a second (nineteen digits). It does not depend on the photo's own name, so a kit that has
# room for it when it is made has room for every picker record. (arrange.py checks again on its own, in plain words.)
PICKER_LONGEST = f"0000-1600-000000-{'0' * 10}-{'0' * 19}.failed"


def _kit_too_long(kit):
    """On a PC: a kit folder here would sit too deep (its own address, and room for its hidden files: the longest of
    them are the photo pickers' records and a carousel slide being made, which needs room even with the shortest
    photo name there can be). Stopped when the kit is made, rather than later at the picker or the slides. A Mac:
    never."""
    return bool(this_computer.path_too_long(kit, folder=True)
                or _too_long(own=[kit / ".kit" / f".Captions and hooks.txt.{os.getpid()}.tmp",
                                  _scratch(kit / ".kit" / "slides-new" / LONGEST_STAMP / "Slide 01 ().jpg"),
                                  kit / ".kit" / "previews" / PICKER_LONGEST]))


def _stop_kit_too_long(night=False):
    """A PC only. night: the kit is named after the backup's shoot folder (start --night takes no --name)."""
    fix = ("The kit takes its name from the shoot's folder, so a shorter name for the shoot (rename it)"
           if night else "A shorter name for the kit (--name)")
    say(f"STOP: that kit's folder would sit too deep in folders for this {this_computer.COMPUTER}: {LONG_WORDS}, "
        f"and the kit's own files, inside it, need room too. {fix}, or the {brand.short()} folder nearer the top "
        "of the drive, puts it right. Nothing was made.")
    sys.exit(1)


# ---------- start ----------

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
        _stop_kit_too_long()            # a PC only
    kit.mkdir(parents=True, exist_ok=True)
    first = {"name": nm, "date": when[:10], "folder": folder_name, "source": "folder", "made": datetime.now().isoformat(timespec="seconds")}

    def note(rec):
        # one step under the kit's lock, and only this writer's own fields (Dec 23; see set_picks)
        if not rec:
            rec.update(first)
        rec["photos_dir"] = str(folder)
        rec["photos"] = [f.name for f in files]
    update_rec(kit, note)
    return kit


def start_from_night(night, shoot_id, folder=None, only_new=False):
    """A shoot the Studio backed up: its edited exports become the kit's photos (left where they are).
    `folder`: the export folder, when the caller has already found it (the editing queue's Make posts from this
    shoot, v35: one look, not two). `only_new`: a folder of that name already in Your Content is never changed:
    a post kit is handed back exactly as it is, anything else stops (exit 6)."""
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
    # Fixed Nov 6 (it stopped with an error on every computer since Oct 30): the Studio File may have no export
    # spot saved yet, and find_exports.find gives (shoot, photos, the folders it found, best first). The folder
    # taken is its best one, the same one find_exports.py itself shows and Claude confirms with them.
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
            return kit                  # already a post kit: as it is, nothing re-pointed
        if not unfinished(kit):
            say(f"STOP: there's already a folder in Content called \"{folder_name}\" that isn't a kit. Nothing was changed.")
            sys.exit(6)
    if not kit.exists() and _kit_too_long(kit):
        _stop_kit_too_long(night=True)  # a PC only
    kit.mkdir(parents=True, exist_ok=True)
    names_now = [f.name for f in photo_files(folder)]          # the folder is listed before the lock is taken

    def note(rec):
        # one step under the kit's lock, and only this writer's own fields (Dec 23; see set_picks)
        if not rec:
            rec.update({"name": name, "date": _shoot_day(find_exports, root, studio, shoot_id, s), "folder": folder_name, "source": "backup",
                        "made": datetime.now().isoformat(timespec="seconds")})
        rec.update({"night": str(night), "shoot_id": shoot_id, "photos_dir": str(folder), "photos": names_now})
    update_rec(kit, note)
    return kit


def unfinished(kit):
    """Is this folder a post kit of ours that was cut off between being made and getting its record? Only when it is
    completely empty, or holds nothing but a .kit that is empty too (or has only the scratch copy of the record that
    was being saved). With anything else in it, it is somebody's folder and is left alone, as ever. What the computer
    itself leaves in a folder that was only opened (.DS_Store and its like) is nothing in it."""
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
    """The day a backed-up shoot was shot, "2026-06-04": the shoot's own record when it says, else the earliest
    moment any of its photos was taken (a shoot told apart by time carries no "start"; review of v12: such a kit
    had no date on the post kits page and sorted below every other). "" when nothing says."""
    day = str(s.get("start") or "")[:10]
    if day:
        return day
    try:
        _, _, photos = find_exports.shoot_photos(root, studio, shoot_id)
        return min((str(p["taken"])[:10] for p in photos if p.get("taken")), default="")
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


# ---------- the sheet and the picks ----------

# T46 (Dec 23), ours, every one a draft: a post kit's numbered list that is there and can't be read is never made
# again from 1, since every pick, reel, design and story of the shoot goes by those numbers.
LIST_PREV = "sheet.prev.json"           # the list as it was before the last time it was made
LIST_WORDS = {
    "unread": "STOP: This post kit's photo list can't be read right now. Nothing was renumbered.",
    "busy": " Something else has it open. Try again in a moment.",
    "offer": " The list from the time before is kept and can be read ({n} photos): kit.py sheet \"{kit}\" --from-before goes back to it (a photo added since then may get another number; the list that can't be read is kept beside it).",
    "no_offer": " There is no list from the time before to go back to. Numbering the photos again from 1 is the only way on, and the picks, reels and designs of this shoot could then show other photos: only if they say so, kit.py sheet \"{kit}\" --number-again.",
    "not_needed": "STOP: This post kit's photo list reads fine, so nothing was changed. Run kit.py sheet without {flag}.",
    "changed": "STOP: This post kit's photo list couldn't be read while it was being made again. Nothing was renumbered. Try again in a moment.",
}


def list_state(kit):
    """The kit's numbered list as it is on the drive: ("ok", it), or "missing", "busy" (there, and it will not open
    right now) or "damaged" (there, and not a list of photos) with None."""
    return _list_at(Path(kit) / ".kit" / "sheet.json")


def _list_at(p):
    state, d = record_file.look(p)
    return ("damaged", None) if state == "ok" and not isinstance(d.get("photos"), list) else (state, d)


def list_unread(kit):
    """Is the kit's numbered list there, and not to be read? (Never "no numbers yet".) Not asked of the library or of
    a post kit that points: their list is only ever written from a record of their own, so it can be made again."""
    rec = _rec_or_none(kit)
    if is_vault(rec) or is_pointing(kit, rec):
        return False
    return record_file.cant_read(list_state(kit)[0])


def _list_way_on(kit, state, way):
    """A list that can't be read, or a way on asked for: the list to number from ("before", a file), ("again", None),
    or None after saying why nothing was done."""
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
    """The kit's numbered list, made by reel.py sheet (the one writer) and copied to .kit/sheet.json. `quick`
    (the reel page's own re-list when photos were added, her v27): the list only, no contact sheet drawn.
    A list that is there and can't be read stops it (2), with nothing renumbered. `way`, only then and only from the
    chat: "before" goes back to the list kept from the time before, "again" numbers from 1 (only when there is none)."""
    rec = load_rec(kit)
    if is_vault(rec):
        # The vault's list is references to every other kit's photos, and vault.py is its one writer: the same
        # promise (no number ever moves), the same file, nothing copied, nothing written into another kit.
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
        # ours (kit points): the list of a kit that points is written from its own record and from nothing else
        # (kit_points.relist is its one writer): no folder is looked at, so a drive that is unplugged changes nothing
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
        before = kit / ".kit" / LIST_PREV       # the list is gone and the one from before is not: these photos had their numbers already
        last = _list_at(before)[1]
    if way or record_file.cant_read(state):
        got = _list_way_on(kit, state, way)
        if got is None:
            return 2
        before = got[1]
        last = _list_at(before)[1] if before else None
    if before:
        # Numbers stay fixed when photos are added (Nicole's v27): reel.py is the one writer of the numbered list,
        # and is handed the list from last time so every photo on it keeps its number, a new photo takes the next,
        # and a photo gone keeps its number unused. Nothing else ever renumbers a kit's photos.
        args += ["--before", str(before)]
    r = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace")
    say(r.stdout.strip())
    if r.returncode != 0:
        say(r.stderr.strip())
        # reel.py's own refusal of a list that stopped reading after the look above: the same answer as this one's
        return 2 if before and r.returncode == 2 and "Nothing was renumbered." in r.stdout else 1
    m = re.search(r"List: (.+)", r.stdout)
    if m and Path(m.group(1).strip()).exists():
        listing = json.loads(Path(m.group(1).strip()).read_text(encoding="utf-8"))
        if last and any(isinstance(x, dict) and type(x.get("n")) is int and x["n"] >= 1 and isinstance(x.get("file"), str)
                        and x["file"] for x in last["photos"]) and "added" not in listing:
            # reel.py could not read the list it was handed (it says what is new only when it could), so it has
            # numbered from 1: that list is never kept
            say(LIST_WORDS["changed"])
            return 2
        # whole or not at all: a page that reads the list while it is being re-made must see the old one or
        # the new one, never half of one (arrange.py takes a list it can't read as "not ready")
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
            _drop_scratch(tmp)      # the list stays as it was; no scratch copy is left behind (see save_rec)
            raise
        # The count goes into the record read AGAIN under its lock, with only `numbered` changed (update_rec): the
        # list takes seconds on a big shoot, and since Nov 17 the reel page's own poll runs this by itself when a
        # photo is dropped in, so a pick, a reel made or an archive mark that a chat command writes meanwhile must
        # never be put back as it was by the record this read at its start (the review of Nov 17).
        count = len(listing["photos"])

        def note(r):
            r["numbered"] = count
        update_rec(kit, note)
    _photo_words_started(kit)
    return 0


def _keep_list_before(kit):
    """Just before a new list takes its place: the list that is there now is kept whole as sheet.prev.json when it can
    be read, and set aside under a name of its own (its bytes copied, never moved) when it can't. A failure is passed
    on, and the list then stays as it was."""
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
    """A kit's numbered list was just made (a kit made, photos added): the photos with no tags yet are looked at in
    the background, so search finds what is in them (v29, photo_words.py). Never stops or slows the list."""
    try:
        import photo_words
        photo_words.opened(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        pass


def numbered(kit):
    p = kit / ".kit" / "sheet.json"
    if not p.exists():
        say("STOP: make the sheet first (kit.py sheet), so the picks have numbers.")
        sys.exit(2)
    if list_unread(kit):                       # v26 drive safety, T46: the refusal kit.py sheet gives, not a Python error
        say("STOP: " + LIST_WORDS["unread"].strip())
        sys.exit(2)
    return {x["n"]: x for x in _vault_rows(kit, json.loads(p.read_text(encoding="utf-8"))["photos"])}


def parse_nums(s):
    return [int(x) for x in re.findall(r"\d+", s or "")]


def parse_reel(s):
    """The reel's picks the way reel.py reads them: a number, then + to linger or - to pass quickly ("19,4,10+,14-").
    Returns the numbers, and the marks as {"10": "+", "14": "-"}."""
    nums, marks = [], {}
    for n, m in re.findall(r"(\d+)([+-]?)", s or ""):
        nums.append(int(n))
        if m:
            marks[str(int(n))] = m
    return nums, marks


def reel_picks_text(rec):
    """The reel's picks as one line for reel.py make --picks, marks in place: 19,4,10+,14-"""
    marks = rec.get("reel_marks") or {}
    return ",".join(f"{n}{marks.get(str(n), '') if marks.get(str(n)) in ('+', '-') else ''}" for n in rec.get("picks", {}).get("reel") or [])


# What a PC's command line reads as its own inside quotes (a command there runs in PowerShell or in Git Bash,
# parts/on-a-pc.md). Inside double quotes: $ and the backtick in both, a double quote (PowerShell takes the curly
# ones for one too), and in Git Bash a backslash. Inside single quotes: only an apostrophe (PowerShell takes the
# curly ones for one too); everything else is read as it is, in both.
_PC_IN_DOUBLE = set('$`"\\“”„')
_PC_IN_SINGLE = set("'‘’‚‛")


def _pc_arg(text):
    """A PC only: one value for a line of a command Claude is handed, quoted so it reaches the script exactly as it
    is in PowerShell or in Git Bash. Double quotes when nothing in it means anything there; else single quotes when
    it holds no apostrophe; else PowerShell's own way, every apostrophe doubled inside single quotes (as on-a-pc.md
    says), which Git Bash would read differently: only for a value with both an apostrophe and a $, a backtick, a
    double quote or a backslash in it, which should be rare (paths come here with forward slashes)."""
    text = str(text)
    if not _PC_IN_DOUBLE.intersection(text):
        return f'"{text}"'
    if not _PC_IN_SINGLE.intersection(text):
        return f"'{text}'"
    return "'" + "".join(c + c if c in _PC_IN_SINGLE else c for c in text) + "'"


def _pc_both_ways(text):
    """True for a value no one way of quoting can carry through both PowerShell and Git Bash (_pc_arg's last case)."""
    text = str(text)
    return bool(_PC_IN_DOUBLE.intersection(text) and _PC_IN_SINGLE.intersection(text))


REEL_EARLIER_KEPT = 12


def note_earlier_reel(rec, new_nums, new_marks):
    """Before a new reel pick replaces the one in the record: keep the one being replaced, as one line
    ("19,4,10+,14-"), in rec["reel_earlier"] (the newest last, the last 12, none twice). The reel page reads
    it to tell "the photographer changed nothing" from "they set these marks themselves": an order on the page
    that is still exactly an earlier pick of the Assistant's, marks and all, takes the newest pick's marks; one
    they touched keeps theirs (Nicole's v22: a pick made before the fuller marks gets them when it is picked
    again). Changes rec; the caller saves."""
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
        # Read, changed and saved as one step under the kit's lock (update_rec), and only the pick's own fields
        # (picks, reel_marks, reel_earlier). Before Dec 23 the record was read here without the lock and saved
        # whole a moment later, so a pick could put back an older value of anything another writer had just
        # saved (a set of slides just laid out, say). A STOP below leaves the record exactly as it was.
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
                note_earlier_reel(rec, ns, marks)
            picks[key] = ns         # plain numbers, always; the reel's marks sit beside the picks, never inside
            if marks is not None:
                rec["reel_marks"] = marks       # replaced whole whenever --reel is given
        rec["picks"] = picks
        out["picks"] = picks
    update_rec(kit, note)
    return out["picks"]


def cmd_picks(kit, a):
    """kit.py picks. A reel pick goes to the reel being worked on on the reel page (Nicole's v25: several reels
    from one shoot, each with its own pick), or to the one --for-reel names. The shoot's first reel keeps its
    pick here in kit.json, exactly as before there were several; a later reel keeps its own in the reel page's
    record (reel_page.set_assistant_pick), so a pick for one reel never changes another's. Everything is checked
    before anything is written."""
    reel, later = a.reel, None
    if a.for_reel and a.reel is None:
        say("STOP: --for-reel goes with --reel (the pick it is for). Nothing was changed."); return 1
    if a.reel is not None:
        import reel_page
        vid, why = reel_page.which_reel(kit, a.for_reel)
        if vid is None:
            say(f"STOP: {why} Nothing was changed."); return 1
        vs, cur = reel_page.reel_names(kit)
        if vid != "v1":
            # a later reel: its numbers are checked here first, so a wrong one stops everything before kit.json moves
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
    p = set_picks(kit, a.singles, a.stories, a.carousel, reel, a.cover) if any(
        v is not None for v in (a.singles, a.stories, a.carousel, reel, a.cover)) else load_rec(kit).get("picks", {})
    shown = {k: len(v) for k, v in p.items() if v and not (later and k == "reel")}
    line = ", ".join(f"{k} {n}" for k, n in shown.items())
    if a.reel is not None and not later:
        try:                                   # round 29: the first reel goes on "Let the Assistant choose" too
            import reel_page
            reel_page.assistant_picked(kit, "v1")
        except (Exception, SystemExit) as e:  # noqa: BLE001  (the pick itself is saved in kit.json either way)
            say(f"  (The reel page could not be set to the Assistant's pick just now: {e.__class__.__name__}. "
                "Pressing \"Let the Assistant choose\" on the page shows it.)")
    if later:
        import reel_page
        try:
            n, name = reel_page.set_assistant_pick(kit, later, a.reel)
        except ValueError as e:
            say(f"STOP: {e} The reel's pick was not changed."); return 1
        except arrange_busy() as e:  # noqa: F841
            say("STOP: this shoot's reel page is being written by something else right now. The reel's pick was not changed. Try again in a moment."); return 2
        except reel_page.RecordUnreadable as e:     # D14: it went bad between which_reel's look and the save; nothing is written over it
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
    """After a reel pick is saved: their note for that reel's photos, if they wrote one on the reel page (Nicole's
    v25: the pick holds only what the note allows). Only said; the pick is saved either way."""
    try:
        import reel_page
        note = reel_page.photo_note(reel_page.as_reel(reel_page.load(kit), vid).get("saved"))
    except Exception:  # noqa: BLE001  (a reminder only)
        return
    if note:
        say("Their note for this reel's photos: " + " / ".join(note.splitlines()))
        say("The pick should hold only what that note allows (reel_page.py note prints it before you pick).")


def arrange_busy():
    import arrange
    return arrange.Busy


# ---------- building the pieces ----------

def size_of(p):
    """(width, height) of a photo, or None.
    A Mac: the Mac's own sips, the same command as always (pictures.size_of runs it), and its two numbers as they
    are, not turned for a photo shot sideways; Pillow's plain size if sips gave none and Pillow is here, as before.
    A PC: pictures.size_of, the right way up, which is how the PC's pictures are made too (shape())."""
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
    """Give a finished file its final name, only if that name is free. Never writes over anything.
    True if the file now has that name. On a Mac a hard link is tried first, because it fails by itself when the
    name is taken, whatever else is going on; a drive with no hard links (exFAT) gets a look, then a rename. On a
    PC a rename, which Windows itself refuses onto a name that is taken. Both ways are this_computer.rename_new
    (the Mac's is exactly what this did before Nov 6)."""
    return this_computer.rename_new(Path(tmp), Path(dst))


def _finish_shape(tmp, dst, ok, replace):
    """The end of shape(): the scratch file becomes the real one, or is dropped."""
    if ok and replace:
        this_computer.replace(tmp, dst)
        return True
    if ok and place(tmp, dst):
        return True
    try:
        if tmp.exists():
            tmp.unlink()    # our own scratch file: half-made, or made for a name someone took a moment ago
    except OSError:
        pass
    return bool(ok) and dst.is_file()


def shape(src, dst, box, how, pad=PAD_DARK, bias=TOP_BIAS, replace=False):
    """Make the photo fit Instagram's box (w, h) one of three ways, never stretching:
      "fit"   the whole photo inside the box, its own shape, no padding (a tall photo comes out narrower than the box)
      "pad"   the whole photo inside the box, padded to the box with a plain color
      "crop"  the box filled, the extra trimmed (tall photos lose a little top and bottom, more from the bottom)
    A Mac: its own sips does all of it with nothing installed, exactly the command it always ran (a photo shot
    sideways keeps the camera's turn mark, as sips keeps it). A PC: Pillow, through pictures._open, so the photo
    is the right way up, Adobe RGB is turned into sRGB and HEIC opens when pillow-heif is there; the sizes come
    out the same as sips makes them, from the same sums.
    The picture is written under a scratch name beside dst ('.part-<process>-<name>', which every listing
    here skips) and gets its real name only when it is whole, and only if that name is free: a run that is
    cut off leaves no half-made file under a real name, and nothing is ever written over. replace=True is
    for the Assistant's own small thumbnails, which follow the files they are made from."""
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
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "92", "--resampleHeightWidth", str(nh), str(nw)]  # pc-ok: a Mac only (pictures.use_sips), the same command as always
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
        # Opened at least twice the size it is made at (Pillow's own thumbnail does the same): a big JPEG is
        # read small, many times quicker, with room left for a clean resize.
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
            kw["icc_profile"] = icc     # the photo's own colours, labelled as sips keeps them
        im.save(tmp, "JPEG", **kw)
        return _finish_shape(tmp, dst, True, replace)
    except Exception:
        return _finish_shape(tmp, dst, False, replace)


def fit(src, dst, box, pad=None):
    """Kept for the Assistant's own thumbnails (the posting queue's, the home page's), which are re-made
    whenever the piece they show changes: fit, padded if a color is given."""
    return shape(src, dst, box, "pad" if pad else "fit", pad or PAD_DARK, replace=True)


def single(src, dst):
    """A single post: tall photos become 4:5 (a little trimmed, more from the bottom); square stays square;
    wide photos keep their shape, trimmed only if wider than Instagram allows."""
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
    """A carousel slide: every slide 4:5. Tall photos are trimmed to it; square and wide ones sit on a plain
    background (white by default) so the whole photo shows."""
    size = size_of(src)
    if not size:
        return False
    w, h = size
    if h > w * 1.05:
        return shape(src, dst, CAROUSEL, "crop")
    return shape(src, dst, CAROUSEL, "pad", pad)

# ---------- the carousel's plain slides: made new, the earlier ones set aside, never written over ----------
#
# A carousel's slides are files called "Slide 01 (<photo name>).jpg", so a new order means new names. The
# slides a new order needs are made first, in the kit's hidden folder (.kit/slides-new/<time>/). Only when
# every one is whole does anything in the Carousel folder change: what moves, and where, is written down
# (.kit/slides-older/<time>/moved.json) BEFORE the first file moves; the earlier plain slides are moved into
# that folder (a move on the same drive: the same bytes under a new address, checked by hash); the new ones
# are moved into Carousel. A run that is cut off anywhere is finished by the next run, from what was written
# down. Nothing is deleted, nothing is written over, and a file the Assistant did not make stays where it is.

SLIDE_NAME = re.compile(r"^Slide (\d\d) \((.+)\)\.jpg$")
MOVED = "moved.json"
LONGEST_STAMP = "0000-00-00 000000 99"     # as long as a run's own folder name gets (a date, a time, a count): for the PC's length check


def _test_stop(name):
    """For the tests only: stop dead at a named point, the way a power cut or a kill would.
    ARRANGE_TEST_STOP names the point; ARRANGE_TEST_STOP_ONCE (a file to make) limits it to one time."""
    if os.environ.get("ARRANGE_TEST_STOP") != name:
        return
    once = os.environ.get("ARRANGE_TEST_STOP_ONCE")
    if once:
        if os.path.exists(once):
            return
        Path(once).write_text(name, encoding="utf-8")
    os._exit(9)


def _nf(name):
    """A name in one normal form. Drives keep an accented letter in different ways (an HFS+ drive always as
    the plain letter followed by its accent, others as it was typed), so the same name can come back from a
    folder's listing as a different string of letters. Names are compared through this, never letter for letter."""
    return unicodedata.normalize("NFC", name)


def _fold(name):
    """For asking "would a drive that ignores capitals take these two for the same name?"."""
    return _nf(name).casefold()


def _listing(folder):
    """The names in a folder, exactly as the drive lists them."""
    try:
        return set(os.listdir(folder))
    except OSError:
        return set()


def _names(folder):
    """{a name in its normal form: the same name as the drive lists it}. A drive that ignores capitals says
    yes to any spelling; its listing does not, so "is it there" is always asked of the listing."""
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
    """A record of the kit's, as JSON in UTF-8, written in full under a scratch name and only then put in place
    (_write_text_whole does the same for its text files, and drops its scratch copy the same way on a failure)."""
    _write_text_whole(path, json.dumps(obj, indent=1, ensure_ascii=False))


@contextlib.contextmanager
def _held(lock_file, wait):
    """Hold a lock on a file for as long as the work takes, across processes; the computer lets go of it even
    if the holder dies. Yields "held" when it is held, "none" when it can't be had at all (a drive with no such
    locks, a folder that isn't there: the work goes on without one), and False when something else kept it
    for longer than `wait` seconds. The lock file's folder is never made here.
    The lock itself is this_computer.try_lock: on a Mac fcntl.flock, exactly as before; on a PC msvcrt.locking
    on the file's first byte (unproven on a real PC)."""
    try:
        f = open(lock_file, "ab")           # never written: only held
    except OSError:
        f = None
    got = "held"
    end = time.time() + wait
    while f is not None:
        mine = this_computer.try_lock(f)
        if mine:
            break
        if mine is False:                   # something else holds it right now
            if time.time() > end:
                got = False
                break
            time.sleep(0.05)
            continue
        f.close()                           # None: no locks on this drive (or this computer)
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


REC_LOCK_WAIT = 10.0     # seconds a writer of a kit's record waits its turn


def update_rec(kit, change):
    """Read the kit record, change it (change(rec)), and save it, as one step that no other command of the
    Assistant's can get in the middle of. Every writer that works alongside another (the page's slide job,
    kit.py build, Claude's apply) changes the record this way, and only the keys that are its own, so one
    never puts back an older copy over what another has just written.
    Since Dec 23 the older whole-record writers come this way too (a pick, the reel's note, kit.py start, the
    Canva notes). A writer that could not have the lock after REC_LOCK_WAIT seconds carries on, as it always
    has: the record is read here, AFTER the wait and just before the save, and only its own keys are changed,
    so even then it never saves a copy it read earlier."""
    with _held(kit / ".kit" / "kit.lock", REC_LOCK_WAIT):
        rec = load_rec(kit)
        change(rec)
        save_rec(kit, rec)
        return rec


def mend(kit):
    """A post kit's record that is DAMAGED (not merely in use): the damaged bytes are kept beside it under a ".damaged-"
    name and the version before is put back or, with none, a fresh small record is written from what is beside it. The
    same for one that is GONE while the rest of the post kit's own files are there ("gone").
    "ok" (it reads: nothing done), "prev" ("prev_gone": it was missing), "fresh", "gone", "none" (no post kit's files here: nothing done);
    RecordUnread when it won't open just now. Writes nothing else."""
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
    """The record a post kit would be given today, from what sits beside the damaged one."""
    hid, folder = kit / ".kit", kit.name
    rec = {"name": folder, "date": None, "folder": folder, "source": "mended", "photos": [],
           "made": datetime.now().isoformat(timespec="seconds")}
    for pattern, order in ((r"^(\d{4})-(\d\d)-(\d\d)[ _-]+(.+)$", (1, 2, 3, 4)), (r"^(.+)[ _-]+(\d\d)-(\d\d)-(\d\d)$", (4, 2, 3, 1))):
        m = re.match(pattern, folder)
        if m:                                       # the two ways the Assistant offers: the day, and the name without it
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
            rec["singles"] = True                   # the standing Single posts kit's own mark, also before its first post
    if (hid / "kit-points.json").exists():
        rec["points"] = True
    state, lst = record_file.look(hid / "sheet.json", dict, 0.0)
    if state == "ok" and not rec.get("points"):
        rows = [x for x in lst.get("photos") or [] if isinstance(x, dict) and isinstance(x.get("file"), str)]
        rec["photos"] = [Path(x["file"]).name for x in rows]
        rec["numbered"] = len(rows)
        at = lst.get("folder")
        if isinstance(at, str) and at and not (kit / "Photos").is_dir():
            rec["photos_dir"] = at                  # a post kit whose photos stayed where they were exported
    if rec["date"] is None and state == "ok" and not rec.get("singles"):       # a folder named their own way: the day the photos were taken
        found = [Path(x["file"]) for x in lst.get("photos") or [] if isinstance(x, dict) and isinstance(x.get("file"), str)]
        taken = sorted(t for t in ((exif_read.read(f) or {}).get("taken") for f in found[:200] if f.is_file() and not this_computer.cloud_only(f)) if t)
        if taken:
            rec["date"] = str(taken[0])[:10]
    return rec


NAME_KEYS = ("shown_name", "shown_names_before")    # set_shown_name's own keys: no other writer ever decides them


def save_rec_keeping_name(kit, rec):
    """Save a record that was read a moment ago WITHOUT kit.lock (the older whole-record writers: a pick, the
    reel's note, kit.py start, the Canva notes), so that it can never put an earlier name back over a rename
    that landed in between (review, Dec 1: 3 of 60 renames that said "Renamed" were undone by a pick made in the
    chat at the same moment). Under kit.lock the record on the drive is read again, and the name the Assistant
    shows (NAME_KEYS) is taken from THERE, never from the copy in hand; everything else is saved as the writer
    has it, as before. A record on the drive that can't be read leaves the copy in hand as it is."""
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
    """Has this process ended? Only ever True when the computer says so (this_computer.still_running: on a Mac
    os.kill(pid, 0) as before; on a PC the process is opened just to read whether it has ended)."""
    if pid <= 0:
        return False
    return this_computer.still_running(pid) is False


PART_NAME = re.compile(r"^\.part-(\d+)-")


def _sweep_parts(folder):
    """Drop the Assistant's own half-made scratch pictures ('.part-<process>-...') left in a folder by a run
    that was killed: only ones whose process has ended (on a PC also ones over a day old, since a PC soon gives a
    finished program's number to a new one). They never had a real name; no photo, slide or file of the
    photographer's is ever touched here."""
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
    """The numbered photos by number, or None when the list is not there or cannot be read. Never exits."""
    try:
        return {x["n"]: x for x in _vault_rows(kit, json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _moving(kit):
    """The moves that are written down and not finished (their folders' names), oldest first."""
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
    """What a carousel in this order needs done. Reads only; never exits (the page server asks it too).
    nums is the order (photo numbers); left out, it is the kit's own carousel pick.
      {"ok": True, "nums", "wanted": [slide names in order], "src": {name: where its photo is},
       "n_of": {name: photo number}, "make": [wanted names not in Carousel yet],
       "aside": [earlier plain slides that are not wanted now, named as the drive lists them],
       "clash": [files that will still be in Carousel and that the drive would take for a new slide's name],
       "moving": [records of a move that was cut off]}
      {"ok": False, "why": "sheet" | "photo", "photos": [numbers not on the list]}
    An earlier plain slide is a .jpg in Carousel that is not wanted now and is either one this kit's record
    says it made, or is named "Slide NN (<a photo of this shoot>).jpg". Canva's slides and anything else
    that was put there stay. Names are compared in one normal form (_nf), so a drive that keeps accented
    letters its own way is read right."""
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
        here = folder / listed.name        # the folder the kit names now, the file name from the list
        wanted.append(name)
        if isinstance(by_n[n].get("kit"), str) or isinstance(by_n[n].get("kp"), str):
            src[name] = listed             # the vault: the photo is in the kit its row names (_vault_rows), never looked for by name here
                                           # ours (kit points): a pointed photo is where its record says, or nowhere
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
    # A new slide can only be put in if the drive does not take its name for that of a file that is staying
    # (the Mac's own disk and most photo drives ignore capitals). Found out here, before anything is made or moved.
    staying = {_fold(a): a for a in have.values() if a not in aside}
    clash = [staying[_fold(n)] for n in make if _fold(n) in staying]
    return {"ok": True, "nums": nums, "wanted": wanted, "src": src, "n_of": n_of,
            "make": make, "aside": aside, "clash": clash, "moving": _moving(kit)}


def carousel_in_order(kit, nums):
    """Are the plain slides in the Carousel folder already exactly this order, with the kit's record saying
    the same and no move left unfinished? Reads only; never exits."""
    try:
        rec = load_rec(kit)
        plan = carousel_plan(kit, rec, nums)
        return bool(plan.get("ok") and nums and not plan["make"] and not plan["aside"] and not plan["moving"]
                    and list((rec.get("picks") or {}).get("carousel") or []) == list(nums)
                    and list((rec.get("made_pieces") or {}).get("carousel") or []) == plan["wanted"])
    except (OSError, ValueError, TypeError, KeyError):
        return False


def carousel_shown(kit, rec=None):
    """Which slides are "the carousel" on the kit page and in the posting queue: the one rule for both.
    Reads only; never exits. The Carousel folder can hold plain slides, Canva's slides and any number of
    sets laid out in the designer (design.py), side by side; nothing in it is ever taken away to choose.
      * the newest laid-out set (rec["carousel_set"], kind "laid-out"), when every one of its files is in the
        folder's own listing and no Canva carousel was fetched after it was saved: those files, in order;
      * otherwise today's listing (every .jpg, Canva's first) without any file of any laid-out set.
    A new order from the picker or from kit.py build sets carousel_set back to plain (_finish_move), which
    puts the plain slides back as the ones shown and touches no laid-out file.
    {"kind": "laid-out" | "listing", "files": [paths], "base": the set's name or "", "others": how many other
     pictures are in the folder, "laid_out": how many laid-out slides are in the folder and not shown; and for a
     laid-out set "design": the id of the design its slides were saved from (or None)}"""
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
                    "design": cs["design"] if isinstance(cs.get("design"), str) else None}      # ours (v39 fix)
    plain = [n for n in listed if _nf(n) not in in_sets]
    return {"kind": "listing", "files": [car / n for n in plain], "base": "", "others": 0, "laid_out": len(listed) - len(plain)}


def carousel_files(kit, rec=None):
    """The carousel's slides as the kit page and the posting queue show them, in order (see carousel_shown)."""
    return carousel_shown(kit, rec)["files"]


# Decision 13: kit.py build keeps making the plain stories (one photo each, sized for a story) beside the ones they
# lay out in the stories designer. False stops making them; nothing already made is touched either way.
MAKE_PLAIN_STORIES = True


def stories_shown(kit, rec=None):
    """Which stories the kit page shows: the one rule, as carousel_shown is for the carousel. Reads only.
    The Stories folder can hold the plain stories, Canva's and any number of sets saved from the stories designer
    (design.py, kind "stories"), side by side; nothing in it is ever taken away to choose.
      * the newest set saved from the designer (rec["stories_set"]), when every one of its files is in the
        folder's own listing and no Canva story was fetched after it was saved: those files, in order;
      * otherwise today's listing (every .jpg, Canva's first) without any file of any designer's set.
    {"kind": "laid-out" | "listing", "files": [paths], "base": the set's name or "", "others": how many other
     pictures are in the folder, "laid_out": how many designer stories are in the folder and not shown}"""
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
                    "others": len([n for n in listed if _nf(n) not in set(mine)]), "laid_out": 0}
    plain = [n for n in listed if _nf(n) not in in_sets]
    return {"kind": "listing", "files": [folder / n for n in plain], "base": "", "others": 0, "laid_out": len(listed) - len(plain)}


def canva_behind(rec):
    """Do this kit's Canva carousel slides show an earlier choice of photos than the plain slides do now?
    True only when a Canva carousel is on record AND the carousel has changed since it was made:
      * the Canva record carries the pick it was made from (canva_kit.py note writes it): behind when that
        is not the kit's pick now. No clock comes into it, and going back to that order makes it false again.
      * an older Canva record without one: behind when the plain slides were last changed after it was made."""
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
    """One file to its new address, never over another. "moved", "there" (already done), or a word for
    what is in the way: "clash" (another file has that name), "gone" (it is in neither place)."""
    in_src = _has(src.parent, src.name)
    in_dst = _has(dst.parent, dst.name)
    if in_src and in_dst:
        try:
            same = os.path.samefile(src, dst)
        except OSError:
            same = False
        if not same:
            return "clash"
        os.unlink(src)          # one file under two names (a move cut off half way): drop the old name
        return "moved"
    if in_dst:
        return "there"
    if not in_src:
        return "gone"
    return "moved" if place(src, dst) else "clash"


def _undo_move(kit, stamp, j, blocked):
    """A move that cannot be finished (a file turned up in the Carousel folder under a name a new slide
    needs, or a new slide is no longer where it was made) is put back, so nothing is ever left half way for
    good: the new slides already put in go back to the making folder, and the earlier slides come back from
    the set-aside folder under their own names. Nothing is deleted and nothing is written over; an earlier
    slide whose name has been taken meanwhile stays set aside and is named in the record. The record ends
    as "undone". Safe to cut off: until that is written the record still says "moving", and the next run
    starts again from the top."""
    older = kit / ".kit" / "slides-older" / stamp
    new = kit / ".kit" / "slides-new" / stamp
    car = kit / "Carousel"
    made_sums = j.get("made_sums") or {}
    to = j.get("aside_to") or {}
    for name in j.get("place") or []:
        if _has(car, name) and not _has(new, name):
            # only a file that is the slide this run made goes back (by its hash, written down before the move)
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
    """Carry out (or finish) the move written down in .kit/slides-older/<stamp>/moved.json. Safe to run
    any number of times. It always ends: None when the move is done, or what _undo_move returns when it
    could not be and was put back. Trouble with the drive itself (full, read-only, gone) is raised as OSError
    and leaves the record saying "moving", for the next run."""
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
            # something else has that name in the set-aside folder: the slide goes in beside it under a free
            # name, which is written down before the file moves
            k = 2
            while _has(older, f"{Path(name).stem} ({k}).jpg"):
                k += 1
            to[name] = f"{Path(name).stem} ({k}).jpg"
            j["aside_to"] = to
            _write_whole(older / MOVED, j)
            got = _move_one(car / name, older / to[name])
        if got == "gone":
            if name not in gone:
                gone.append(name)       # someone took it out of the folder themselves; there is nothing to set aside
            continue
        if got == "clash":
            raise OSError(f"could not set {name} aside")
        if sums.get(name) and name not in differs and _sha(older / to.get(name, name)) != sums[name]:
            differs.append(name)        # it was changed between being written down and being moved: kept as it is now, and noted
        if i == 0:
            _test_stop("mid-aside")
    _test_stop("after-aside")
    for i, name in enumerate(j.get("place") or []):
        got = _move_one(new / name, car / name)
        if got == "there" and made_sums.get(name) and _sha(car / name) != made_sums[name]:
            got = "clash"               # a file is there under that name, and it is not the slide this run made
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
        note_theirs(rec, theirs)            # only when a slide they had changed was among the ones set aside
        made = dict(rec.get("made_pieces") or {})
        made["carousel"] = wanted
        rec["made_pieces"] = made
        if changed:
            rec["carousel_changed"] = datetime.now().isoformat(timespec="seconds")
            if isinstance(rec.get("carousel_set"), dict) and rec["carousel_set"].get("kind") == "laid-out":
                # a new order: the plain slides are the carousel shown again (carousel_shown). The slides laid
                # out in the designer stay in the folder, and in rec["laid_out"], exactly as they are.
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
        os.rmdir(new)               # our own making folder, empty now (left alone if anything is still in it)
    except OSError:
        pass
    return None


# ---------- files of THEIRS that were set aside with the Assistant's own (N30, Dec 23) ----------
#
# A new order, or a fresh Canva export, sets the earlier slides aside. What is set aside, and where, is as it always
# was; but a slide they had retouched, or a copy of their own under a slide's name, went into the hidden folder with
# the rest and nothing said so. Now it is told (by the fingerprint of what the Assistant itself wrote), said in the
# chat and on the page, kept on the kit's record, and `kit.py set-aside` lists such files and puts one back.

SET_ASIDE = "set_aside_theirs"      # in kit.json: [{"name", "kept" (under .kit), "from" (the folder), "when", "sha256", "back" (the name it was put back under)}]
ASIDE_ROOTS = {"slides-older": "Carousel", "canva-older": ""}    # canva-older/<folder> <time>/: the folder is in the name
ASIDE_WORDS = {     # ours, every one a draft; all but "page" are for the chat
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
    """What is said when files of theirs were set aside with the rest; "" when none were."""
    n = len(names)
    if not n:
        return ""
    if page:
        return ASIDE_WORDS["page"][1 if n == 1 else 2].format(n=n)
    shown = ", ".join(f'"{x}"' for x in names[:6]) + (f" and {n - 6} more" if n > 6 else "")
    return ASIDE_WORDS["said"].format(n=n, was="was" if n == 1 else "were", names=shown, it="it" if n == 1 else "any of them", kit=kit.name, first=names[0])


def note_theirs(rec, rows):
    """Put files of theirs on the kit's record (inside update_rec), each once."""
    if not rows:
        return
    have = [x for x in rec.get(SET_ASIDE) or [] if isinstance(x, dict)]
    rec[SET_ASIDE] = have + [r for r in rows if not any(x.get("kept") == r["kept"] for x in have)]


def aside_from_a_stop(kit, rec):
    """Files of theirs that a Canva export was setting aside when it was cut off (canva_kit.fetch writes them down in
    canva.coming before it moves anything): the ones that did get to the hidden folder, as rows of SET_ASIDE."""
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
    """Files of theirs that the newest change of the plain slides set aside and that are not back yet, by name."""
    last = max(_listing(kit / ".kit" / "slides-older"), default="")
    return [x["name"] for x in _theirs_on_record(kit) if last and x["kept"].startswith(f"slides-older/{last}/") and not x.get("back")]


def _journals(kit):
    """[(folder name, its moved.json)] of every change of the plain slides, oldest first."""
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
    """{a plain slide's name: the fingerprints of every slide the Assistant ever made under it}, from its own notes."""
    out = {}
    for _, j in _journals(kit):
        for name, sha in (j.get("made_sums") or {}).items():
            out.setdefault(_nf(name), set()).add(sha)
    return out


def _theirs_in_move(kit, stamp, j):
    """The slides a move set aside that are not byte for byte what the Assistant made under that name: they changed
    them. One it has no fingerprint of (made before those were kept) is not called theirs: nobody can tell."""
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
    """Everything set aside in the kit's hidden folder, newest first: the rows of SET_ASIDE, each with "whose":
    "theirs", "ours" (byte for byte what the Assistant made) or "unsure" (it kept no fingerprint of it then), and
    "there": is the file still in the hidden folder. Reads only."""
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
    """`kit.py set-aside`: the files of theirs that were set aside, and how many others there are. Reads only."""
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
    """A free name in the folder for a file of theirs coming back: one that is not a slide's own ("Slide 02
    (IMG_4472) yours.jpg", "Slide 02 yours.jpg"), so the next new order or export leaves it alone."""
    p = Path(name)
    stem = re.sub(r"\s*\(Canva\)", "", p.stem, flags=re.I).strip() + " yours"
    taken = {_fold(n) for n in _listing(folder)}
    out, k = stem + p.suffix, 2
    while _fold(out) in taken:
        out, k = f"{stem} {k}{p.suffix}", k + 1
    return out


def bring_back(kit, name):
    """`kit.py set-aside --bring-back`: one file that was set aside goes back into the folder it came from, under a
    free name (a move on the same drive, never over a file). `name`: the file's name, the newest of theirs by that
    name, or the longer form `set-aside` prints when there are two. Running it again finds it back already."""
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
            # put back by a run cut off between giving the file its new name and dropping the hidden one: one file under
            # two names. Only the hidden name goes (drop_old_name unlinks nothing else), and it is back already.
            back = next((f for f in sorted(_listing(folder)) if this_computer.drop_old_name(src, folder / f)), None)
        else:
            # moved back already (by a run cut off before it was written down, too): it is known by its fingerprint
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


MAKING_YOUNG = 600.0         # seconds: with no lock to go by, a making folder younger than this may be another run's


def _clear_making(kit, sure=True, only=None):
    """Slides a run made and never put in (a photo failed half way through, or the run was cut off before it
    wrote down a move) are the Assistant's own scratch: they never had a place in the Carousel folder, and
    the next run makes its own afresh from the photos. They are dropped here, so a run that fails again and
    again (a nearly full drive) does not eat what room is left. Only the making folder (.kit/slides-new) is
    looked at, only folders with no move still written down as unfinished, and only files named like a slide
    or like a scratch picture; anything else found there is left. Called by the run that holds the slides
    lock. sure=False (this drive has no locks, so another run could be at work): a folder touched in the
    last ten minutes is left for a later run. only names this run's own making folder, to clear just that."""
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
    """If this kit's carousel is already in the posting queue, its picture there follows the new first slide.
    A nicety: the kit itself is already right, so any trouble here is left for the next time."""
    try:
        import posting_queue as pq
        return pq.refresh_kit_carousel(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        return False


SLIDES_WAIT = 120.0          # seconds to wait for another run that is changing this kit's slides


def _plain_os(e):
    """Trouble with the drive, in a few plain words and never a path."""
    if isinstance(e, RecordUnread):
        return REC_WORDS["why"]
    winerror = getattr(e, "winerror", None) if this_computer.WINDOWS else None     # a Mac: always None
    if isinstance(e, this_computer.HeldOpen) or winerror in (32, 33):
        # a PC only (unproven on a real PC): another program has the file open (ERROR_SHARING_VIOLATION 32,
        # ERROR_LOCK_VIOLATION 33)
        return ("another program has one of these pictures open (a photo viewer, or a folder window showing it), "
                "so close that first")
    if winerror == 5:
        # a PC only (unproven on a real PC): ERROR_ACCESS_DENIED, after this_computer's few seconds of trying again.
        # Windows gives it for a folder that truly can't be written to, and also when a file is saved over or moved
        # while another program has it open: Python, and most programs, open a file without letting it be replaced
        # meanwhile, and that is how a replace onto it is refused (kit.json, moved.json, the kit page). Which of the
        # two it was can't be told from here, so the words name the likely one first and the other after it.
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
    """One run at a time for a kit's slides, across processes (the page's own job and a command of Claude's
    must never both be moving files): a lock held on .kit/slides.lock for as long as the work takes, which
    the computer lets go of even if the run dies. A drive with no such locks is worked on without one.

    take, when given, is called with that lock still held as soon as the slides are in the order asked for
    ("done" or "same"): it is how the caller writes the order down as the kit's own pick, so the slides and
    the pick change together and no other run can come between the two.

    Trouble with the drive itself (full, read-only, unplugged) never comes out as an error: it is a problem
    like any other, in plain words, with "why": "move" when a move is written down and unfinished (the next
    run finishes it) and "write" when nothing in the Carousel folder had been changed."""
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
            res["theirs"] = theirs          # files of theirs this run set aside with the rest: whoever called says so
        if take is not None and res["state"] in ("done", "same"):
            take()
        return res


def _rebuild_carousel(kit, nums=None, say_status=None, sure=True):
    """Make the plain slides in the Carousel folder match an order: the kit's own carousel pick, or nums.
    The pick itself (rec['picks']) is not written here; whoever chose the order writes it (rebuild_carousel's take).

    In order: finish any move an earlier run was cut off in (or put it back, if it can't be finished); drop
    the scratch of runs that failed; work out what this order needs; if nothing, change nothing; refuse, with
    nothing touched, if a file that is staying has a name a new slide needs; make the new slides in the kit's
    hidden folder; write down what will move; set the earlier plain slides aside and put the new ones in.
    Then the kit's record, the kit page and the posting queue's picture follow. Safe to run twice and safe
    to cut off at any point.

    Returns {"state": "done" | "same" | "none" | "problem", "count", "made", "aside", "why", "photos", "detail",
    "files", "put_back", "left"}. A problem leaves the Carousel folder exactly as it was ("why": "sheet",
    "photo", "make", "clash", "redo", and on a PC only "long" and "tools"; for "clash", "files" names what is in
    the way, and "put_back" says a move had begun and was put back; "redo" is a move put back because a slide
    just made had gone from the hidden folder; "long": a slide's full address would pass what a PC allows,
    "photos" and "files" say which, and "deep": True when only the hidden folders it passes through are too
    long, not its own name in Carousel; "tools": the PC has no way to make pictures yet, "detail" says what to add).
    On a PC "detail" may also carry plain words for "photo" and "make" (pictures.why_not). Only trouble with the
    drive itself leaves a move unfinished (see rebuild_carousel)."""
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
        # My vault (v35): a photo the vault only POINTS at is copied in now that it is used (vault.use; twice copies
        # nothing); one that can't be used as it is right now (its drive away, in iCloud, changed, gone) is a problem
        # in plain words ("why": "vault", "detail": the line), and the Carousel folder is left as it was
        import vault
        order = list(nums if nums is not None else (rec.get("picks") or {}).get("carousel") or [])
        got = vault.use(kit, [n for n in order if type(n) is int])
        if not got["ok"]:
            return dict(out, state="problem", why="vault", detail=got["words"], photos=[x["n"] for x in got["stuck"] if type(x.get("n")) is int])
    if is_pointing(kit, rec):
        # ours (kit points): the gate. Every photo of this order must be reachable as the file that was added, or
        # nothing is made and the Carousel folder is left as it was ("why": "points", "detail": the plain line)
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
            def note(r):                                      # the folder is right and only the record was behind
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
    # a PC only, before anything is made: a way to make pictures, and every new slide's full address (in the
    # Carousel folder, in the hidden folders it passes through, under its scratch name) within what a PC allows
    ready, words = pictures.ready() if need else (True, "")
    if not ready:
        return dict(out, state="problem", why="tools", detail=words)
    # Two different troubles, told apart so the words are true: a slide whose own name in the Carousel folder would
    # be too long to open, or (the usual one where long paths are off) a kit that sits too deep for the hidden
    # folders a slide passes through on its way in, under longer names than the one it ends up with ("deep").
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
    # every photo a new slide needs must be readable BEFORE anything is made
    cant = [plan["n_of"][name] for name in need if not plan["src"][name].is_file() or not size_of(plan["src"][name])]
    if cant:
        first = next(plan["src"][name] for name in need if plan["n_of"][name] == cant[0])
        why_not = pictures.why_not(first) if first.is_file() else None     # None on a Mac: the words stay as they were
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
        _clear_making(kit, only=stamp)  # the slides that did get made were for nothing: not left behind
        first = next(plan["src"][name] for name in need if plan["n_of"][name] == failed[0])
        why_not = pictures.why_not(first)  # None on a Mac: the words stay as they were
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
        # it could not be finished and was put back: a file turned up in the way between the look and the
        # move ("clash"), or a slide just made was no longer there to be put in ("redo")
        _clear_making(kit, only=stamp)
        if got.get("blocked"):
            return dict(out, state="problem", why="clash", files=[got["blocked"]], put_back=True, left=got.get("left") or [])
        return dict(out, state="problem", why="redo", left=got.get("left") or [])
    return dict(out, state="done", made=len(need), aside=len(plan["aside"]))


def carousel_trouble(res):
    """A problem from rebuild_carousel, in a line Claude can read."""
    why, photos = res.get("why"), res.get("photos") or []
    which = "photo " + ", ".join(str(n) for n in photos) if photos else "a photo"
    more = f" {res['detail']}" if res.get("detail") and why in ("photo", "make") else ""   # a PC only (pictures.why_not)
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
    if why == "vault":                          # My vault (v35): a pointed photo that can't be used as it is right now
        return f"(could not make the carousel slides: {res.get('detail') or 'a photo the vault points at cannot be used right now.'} The Carousel folder was left as it was.)"
    if why == "points":                         # ours (kit points): a photo this kit points at can't be reached as it was added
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
    # the reel cover: 9:16 from the cover pick (or the first reel pick), plus what the grid will show of it
    cover_n = picks.get("cover") or (picks.get("reel") or [None])[:1]
    cover_n = cover_n[0] if isinstance(cover_n, list) else cover_n
    if is_vault(rec):
        # My vault (v35): every picked photo the vault only POINTS at gets its full, checked copy first (vault.use;
        # twice copies nothing); one that can't be used as it is right now stops everything in plain words, and no
        # piece is made from another file in its place (review of v12: a changed original became a slide).
        import vault
        wanted = [n for key in ("carousel", "singles", "stories", "reel") for n in (picks.get(key) or []) if type(n) is int]
        if type(cover_n) is int:
            wanted.append(cover_n)
        got = vault.use(kit, sorted(set(wanted)))
        if not got["ok"]:
            say(f"STOP: {got['words']} Nothing was made.")
            return 2
    if is_pointing(kit, rec):
        # ours (kit points): the gate, before anything is made: every picked photo reachable as the file that was added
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
    # Before anything is made or moved (both only ever stop a PC; a Mac always has its own sips and no length
    # limit): a way to make pictures at all, and no piece whose full address would be longer than a PC allows
    # (the carousel's slides are checked on their own road, in rebuild_carousel).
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
    # the picture's own name fits, but the slightly longer name it is made under first does not (long paths off)
    names = [p.name for p in planned if _too_long(own=[_scratch(p)])]
    if names:
        say(f"STOP: this kit's folder sits too deep in folders for its pictures to be made on this {this_computer.COMPUTER} "
            f"(\"{names[0]}\"" + (f" and {len(names) - 1} more" if len(names) > 1 else "") + "): each picture is made "
            f"first under a slightly longer working name, and {LONG_WORDS}. Shorter photo names, a shorter name for this "
            f"kit's folder, or the {brand.short()} folder nearer the top of the drive puts it right. Nothing was made.")
        return 1
    # The carousel first, by its own careful road: a new pick makes new slides and sets the earlier ones
    # aside (they used to be left in the folder, out of date). It reads the kit's pick itself, with the
    # slides lock held, so a pick the page's own job has just written is the one it goes by.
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
                why_not = pictures.why_not(src) if src.is_file() else None      # None on a Mac: the line stays as it was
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
            why_not = pictures.why_not(failed) if failed.is_file() else None    # None on a Mac: nothing new is said
            if why_not:
                say(f"(could not make the reel cover from {src.name}) {why_not}")
        made["covers"] = [full.name, grid.name] if ok else []
    # Sizing takes a while, and the page's own job may have written the record meanwhile (a new carousel
    # order, its slides). So the record is read afresh for the save, and only what this run made goes in:
    # the copy read at the start is never put back over anything.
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
        # ours (kit points): no folder to hand reel.py; the reel is made on the reel page
        say("Reel: the pick is saved; the reel is made on the reel page (parts/reel-page.md, \"The reel's page\").")
    elif picks.get("reel"):
        if this_computer.WINDOWS:
            # A PC only (unproven on a real PC): every value quoted so the line works as it is in PowerShell (which
            # cuts a bare comma list into pieces) or in Git Bash, and paths with forward slashes, which every PC
            # takes (parts/on-a-pc.md). A Mac's line, below, is exactly as it always was.
            vals = [Path(photos_dir(kit, rec)).as_posix(), rec.get("name")]
            if rec.get("night"):
                vals += [Path(rec["night"]).as_posix(), rec["shoot_id"]]
            # --shoot only with a name: Windows PowerShell 5.1 drops an empty "" when it starts a program, which
            # would leave --shoot with nothing after it (reel.py treats no --shoot and an empty one the same)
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


# The line kit.py build hands Claude about the reel (decision 14, Nicole's post kit: one piece at a time). The reel is
# made on the reel page, where the photographer picks the song and the vibe and presses Make my reel; the command
# after it is only for when the page can't be used (parts/reel-page.md, "The reel's page"). Until v19 the line began
# "Reel: run reel.py make with these picks: ", which read as "make it now".
REEL_LINE = ("Reel: the pick is saved; the reel is made on the reel page (parts/reel-page.md, \"The reel's page\"), not "
             "here. Only when the page can't be used: reel.py make with these picks: ")


def note_reel(kit, project_name, picks=None, picks_text=None):
    """The kit's record of its reel. picks_text: the order the reel was made in, as reel.py read it ("19,4,10+"),
    when it isn't Claude's pick (the reel page passes the order on the page)."""
    if picks_text:
        picks = parse_reel(picks_text)[0]

    def note(rec):
        # one step under the kit's lock, and only the reel's own field (Dec 23; see set_picks)
        rec["reel"] = {"project": project_name, "picks": picks or rec.get("picks", {}).get("reel", []), "made": datetime.now().isoformat(timespec="seconds")}
        if picks_text:
            rec["reel"]["picks_text"] = picks_text
        elif not picks:
            rec["reel"]["picks_text"] = reel_picks_text(rec)      # the same picks with Longer (+) and Quicker (-) in place
    rec = update_rec(kit, note)
    _write_text_whole(own_file(kit, "Reel.txt"), f"The reel for this shoot is the CapCut project \"{project_name}\".\nOpen CapCut, style it the way you like, and export it from there.\n"
                      + ("Photos in it, in order: " + ", ".join(str(n) for n in rec["reel"]["picks"]) + "\n" if rec["reel"]["picks"] else ""))
    write_page(kit)


# ---------- the words ----------

def voice():
    """How they write (asked once): captions they've posted, ones they'd never write, who the feed is for. Hashtags
    an earlier version kept in the Studio File stay there, unread (Dustin, Nov 10: no hashtags)."""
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
    """What they have said about this shoot so far ("" when nothing). An empty told.json counts as nothing said:
    that is what an earlier version left when a write failed part way (an emoji in an old code page)."""
    p = kit / ".kit" / "told.json"
    if not p.exists():
        return ""
    raw = p.read_text(encoding="utf-8")
    return json.loads(raw).get("text", "") if raw.strip() else ""


def told(kit, text):
    p = kit / ".kit" / "told.json"
    old = told_text(kit)
    t = (old + "\n" + text.strip()).strip() if old else text.strip()
    _write_whole(p, {"text": t, "at": datetime.now().isoformat(timespec="seconds")})   # whole or not at all, UTF-8


def time_words(times):
    if not times:
        return ""
    hs = [int(t[11:13]) for t in times]
    mid = sum(hs) / len(hs)
    return "in the morning" if mid < 11 else "around midday" if mid < 14 else "in the afternoon" if mid < 17 else "in the evening"


def facts(kit):
    rec = load_rec(kit)
    files = photo_list(kit, rec)           # the vault: the photos its list points at
    exifs = [exif_read.read(f) or {} for f in files[:120]]
    times = sorted(e["taken"] for e in exifs if e.get("taken"))
    lenses = sorted({e["lens"] for e in exifs if e.get("lens")})
    cams = sorted({e["camera"] for e in exifs if e.get("camera")})
    out = {
        "name": rec.get("name"), "folder": kit.name, "date": rec.get("date"), "photos": photo_count(kit, rec),   # ours (kit points): a pointing kit's count is its record's
        "day": this_computer.strftime(datetime.fromisoformat(times[0]), "%A, %B %-d, %Y") if times else "",
        "time_of_day": time_words(times), "span_minutes": round((datetime.fromisoformat(times[-1]) - datetime.fromisoformat(times[0])).total_seconds() / 60) if len(times) > 1 else 0,
        "lenses": lenses, "cameras": cams,
        "they_said": told_text(kit),
        "picks": rec.get("picks", {}), "numbered_list": str(kit / ".kit" / "sheet.json"),
        "voice": voice(), "client_note_voice": studio_file.load().get("note", {}),
        "words": words_status(kit),             # the words page's record (words.py), per piece
    }
    if rec.get("night") and rec.get("shoot_id"):
        try:
            import client_note
            cf = client_note.facts(rec["night"], rec["shoot_id"]) or {}
            out["from_the_backup"] = {k: cf.get(k) for k in ("recap", "they_said", "sneak_peeks", "to", "due_words")}
        except Exception as e:  # the backup's records may be on an unplugged drive
            out["from_the_backup"] = f"(not readable: {e})"
    return out


WORDS_MOVED = ("STOP: a post's words aren't saved this way any more. Each piece has its own words page (step 2 on the kit "
               "page's Reel and Carousel cards), and from the chat it is words.py: `words.py show \"<kit>\" reel` (their "
               "answers and the rules), `words.py ask`, `words.py answer --file`, `words.py draft --file` (the caption, and "
               "a reel's hooks). No hashtags and no short caption. Nothing was saved.")


def words_status(kit):
    """Each piece's words, from the words page's record (words.py status): {reel: {answered, caption, hooks,
    picked}, carousel: {...}}. The kit's older flat words.json is never read."""
    import words as words_mod
    return words_mod.status(kit)


# ---------- the page: Nicole's post kit (handoff v19, pages/post-kit.html; its three steps, v20), three cards ----------
#
# Her page asks her server for the kit (/s/<shoot>/kit) and draws three cards you click into: Reel, Carousel and
# Stories. Since v20 (Nov 10) the Reel and Carousel cards are each three numbered steps: 1 Make it (the card as it
# was), 2 Your words (a dashed box that opens the words page for that piece: words_page.py), 3 Add to my queue (the
# posting queue, unlocked once the piece is made; since v25 its caption is optional). Ours is the same page built here, on every
# request of /content/<kit>/Post kit.html (posting_queue.py serve_content), from kit.json, the reel page's record,
# the design records, the words page's record (words.py status), the posting queue and the folders; `kit.py page`
# writes the same page as the saved copy in the kit's hidden folder. The page names no path: a kit by its folder
# name, a reel photo by its number (/kit-photo), a slide by its file name. Nothing on it comes from the internet
# (the fonts are the plugin's own, through /look-font: look.py). Her words are in KIT_WORDS, word for word; the few
# lines that are ours are in OUR_KIT_WORDS, each with its reason.
#
# The words a kit shows are the words page's only (Dustin, Nov 10: one way to write a caption; no hashtags, no
# short caption, no words for stories). The page shows whether they are written, never the words themselves: those
# are one press away, on the words page. A kit's older words.json is not read.
#
# No link inside a link (the bug Nicole caught, v20 screenshot 9): each card is an <a>, so nothing inside a card is
# an <a>. The words box and "See it in my feed" are spans and divs with role=link and data-href, opened by one
# click handler in the capture phase, which also keeps every press in the queue box from opening the card's page.

KIT_WORDS = {
    "eyebrow": "Post kit",
    "lede": "Everything you need to post this shoot, in one place. Make your reel, carousel or stories, then put "
            "it on your posting calendar. Nothing gets posted for you.",   # Dec 3 (one set of dates; v36 section 4: no captions)
    "open_kit": "Open the kit folder",
    "open_photos": "Open the Photos folder",
    "my_queue": "My posting calendar",          # Dec 3 (one set of dates): was "My posting queue"
    "reach": "I can't reach this shoot right now. Check that the photo drive is plugged in, then reload.",
    "reel": "Reels",                 # v27: the Reels card (four kinds of reel behind its door)
    "reel_sub": "Create as many reels as you like from this shoot: just photos, behind the scenes, B-roll or talking to camera. Each one is cut on the beat of your song and opens in CapCut, ready for your look.",   # v36 section 6: her order of the kinds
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
    # v20: the three steps; since v36 section 4 (Nicole, Dec 1: "We're no longer doing captions at all") two: Make it,
    # then Add to my queue. The words step's lines below stay as her words for a page nothing draws (words_box).
    "step_make": "Make it",
    "step_words": "Your words: ",                  # + "caption & hooks" (a reel) or "caption" (a carousel)
    "caption": "caption",
    "hooks": "hooks",
    "caption_ready": "Caption ready",
    "picked": "picked",
    "told": "You've told me about it. Copy the line on the page into the chat and I'll write your {what}.",
    "not_written": "Not written yet. Tell me about it and I'll help with your {what}.",
    "open_words": "Open my words",
    "write_words": "Write my words",
    "step_queue": "Put it on my calendar",      # Dec 3 (Nicole): every "Add to my queue" becomes Put it on my calendar
    "need_made": "Make your {piece}",
    "locked": " first. Then put it on your calendar to give it a day.",                 # Dec 3
    "ready": "It's ready! Put it on your calendar to give it a day.",                   # Dec 3
    # v25: captions are optional ("Add to my queue works once the piece is made, caption or not"); without one
    # the button asks first, in a box on the page, never a browser pop-up
    "ready_nocap": "Put it on your calendar to give it a day.",   # Dec 3 (v36: no caption said)
    "nocap_title": "You haven't written a caption for your {piece} yet",
    "nocap_text": "That's okay. Do you still want to add it to your posting queue, or write your caption first?",
    "nocap_add": "Add it to my queue",
    "nocap_write": "Write my caption",
    "close": "Close",
    # v25: a shoot with more than one reel. A preview of each reel by name on the Reel card, each reel's place in
    # the queue in step 3, and which reel Add to my queue means
    "reel_empty": "No photos picked yet.",
    "which_title": "Which reel goes in your queue?",
    "which_text": "You have more than one reel from this shoot. Pick the one you're adding; each reel gets its own spot in your queue.",
    "r_posted": "posted ✓",
    "r_down": "down for {day}",
    "r_in": "in your posting queue",
    "r_made": "made, not in your queue yet",
    "r_not": "not made yet",
    # Dec 3 (one set of dates, her approved mock-up): each piece as the calendar says it
    "c_on": "on your calendar {day}",           # "<name>: <stage> · on your calendar Fri, Dec 11"
    "c_strip": "on your calendar",              # under a reel's strip: "<stage> · Fri, Dec 11 on your calendar"
    "c_made_not": "made, not on your calendar yet",     # ours: a made reel that isn't on the calendar
    "c_put": "Put it on my calendar",
    "c_putting": "Putting it on…",
    "c_stage": {"idea": "Draft", "draft": "Draft", "ready": "Ready", "posted": "Posted"},   # round 13: on the calendar, a draft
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
    # v24: the design they're working on shows on its card before any slides are saved
    "preview_of": "A preview of {name}: your slides aren't saved yet",
    "preview_stories": "A preview of your stories: they aren't saved yet",
}
# v24, her style line for that picture, as she wrote it (the whole strip of small slides is ONE picture, shown
# whole, 120 px tall, with no tile behind it)
PREVIEW_STYLE = ".strip img.dprev{width:auto;max-width:100%;height:120px;object-fit:contain;object-position:left;background:none;box-shadow:none;border-radius:6px}"
# v25, her style lines as she wrote them: one reel's preview on the Reel card (.onereel), each reel's place in the
# queue (.qreels), and the question box (.nocap: the no-caption question and "Which reel goes in your queue?")
REELS_STYLE = """.onereel{margin:.7rem 0 0}.onereel .rn{font:600 12.5px/1.2 var(--sans);margin:0 0 .35rem;color:var(--ink)}.onereel .status{margin-top:.35rem}
/* the question box (Nicole, Nov 12): which reel goes in your queue */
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
# Ours, for her box: a long reel name in a button wraps inside the box, and the box never grows past a phone's width
# Dec 3 (one set of dates): her mock-up's stage chip and small Put it on my calendar button, as written
CAL_STYLE = """.sw{display:inline-block;font:700 11px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:1px 6px;border:1.5px solid #16161A;background:#fff;color:#16161A}
.sw-ready{border-color:#2F7D4F;color:#2F7D4F}
.sw-draft{border-style:solid;opacity:.85}
.putit{margin-left:6px;font:700 12px "Helvetica Neue",Helvetica,Arial,sans-serif;background:#16161A;color:#fff;border:0;padding:5px 9px;border-radius:12px;cursor:pointer}
.putit[disabled]{opacity:.6;cursor:default}"""
OUR_REELS_STYLE = """.nocap .row button{max-width:100%;overflow-wrap:anywhere}
.nocap h3,.qreels li,.onereel .rn{overflow-wrap:anywhere}"""
# Ours, with the reason for each: the quiet line under the cards is decision 12 of v19 (the Singles and Covers the
# kit still makes); Canva's links had a place on the old page; a saved copy is a file, whose buttons can't reach
# the Assistant; the folder buttons say what the Assistant's own folder opener answers (it knows when the window
# opened behind this one), where hers says "The Photos folder is open in Finder."
OUR_KIT_WORDS = {
    # v35, section 2 ("the same box adds more photos to an existing kit"): the box's own door on the kit's page
    # (review of v12: it could only be reached from inside the reel page). Not on the vault (its strip has its own),
    # a single post, or a kit whose photos were left in the folder they were exported to (Open the Photos folder
    # is the way there). Ours, drafts.
    "add_photos": "+ Add photos and videos",   # v36 section 6 (Nicole, Dec 1): videos go in too
    "add_photos_cant": "That didn't open just now. Reload the page and press it again.",
    "find_photos": "Find my photos",            # ours (kit points): a pointing kit has no Photos folder to open; this is in its place
    # v35: Rename at the top of the kit. Only the name the Assistant shows changes (Nicole: "their own photo folder
    # is never renamed"); the words are ours, drafts.
    "rename_go": "Rename",
    "rename_label": "Name",
    "rename_save": "Save",
    "rename_cancel": "Cancel",
    "rename_note": "This changes the name the Assistant shows. Your folders keep their names.",
    "rename_saved": "✓ Saved.",
    "rename_didnt": "That didn't work. Try again in a moment.",
    # a single post's own page (v33, one_video.py: one video, no photos): its lede, in place of "this shoot"
    "single_lede": "Everything you need to post this one video.",
    # ... and its Reels card (review, Nov 30): hers speaks of "this shoot", four kinds of reel and picking the reel
    # photos; a single post has one video and no photos, so only the two kinds a video alone can be, nothing to pick
    "single_reel_sub": "Make a reel from this one video: talking to camera, or B-roll. It opens in CapCut, ready for your look.",
    "single_reel_none": "This post is one video, so there are no photos to pick. Click to work on your video.",
    # ... and where its talking reel stands, which the card otherwise never says ("Not made yet" on a post whose
    # talking reel is cut, or made): the single post's one reel is very often that one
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
    # ours (v27): a B-roll reel saved whole from the reel page (Save my video) is made, with no CapCut project to open;
    # her v27 card has no line for it (hers says "In CapCut:" for every made reel)
    "saved_video": "Saved as a video, in this shoot's Reels folder:",
    # ours: the kit's records can't be read into the page (a record changed by hand, most likely) and the saved
    # copy is from before her three cards, so neither can be shown as it is
    # ours (Nicole, Nov 23: "each reel gets its own caption"): the Your words step of a shoot with several reels
    # lists each reel by name with where its own words stand; hers has one line for the whole shoot
    "w_ready": "caption ready",
    "w_told": "told, not written yet",
    "w_none": "not written yet",
    "cant_build": "Something in this post kit's records couldn't be read, so this page can't show it right now. Tell the Assistant, and it'll sort it out.",
}
# Every kit page built by build_page carries this mark, so the server knows a saved copy is of today's page (her
# three cards with their three steps, v20) and never sends one from before them in its place.
PAGE_MARK = "<meta name='assistant-page' content='post-kit-steps'>"
STRIP_REEL = 7               # hers: the Reel card shows up to 7 photos, then "+N"
STRIP_SLIDES = 6             # hers: the Carousel and Stories cards show up to 6, then "+N"

# Her CTA words, kept where they were (the reel page's door, the stories designer's): with her arrow. v27: the Reels
# card says "Create my reels", then "Create another reel" once any reel of the shoot is made (her kit.reel rule).
REEL_CREATE = "Create my reels"
REEL_AGAIN = "Create another reel"
STORIES_MAKE = KIT_WORDS["stories_make"] + " →"
STORIES_OPEN = KIT_WORDS["stories_open"] + " →"

# Decision 3 (v19): where the Reel card goes. "reel-page" is Nicole's reel maker (reel_page.py, /reel.html: the
# order, the song, the vibe and Make my reel on one page); "picker" is the older reel picker (arrange.py --piece
# reel, /arrange.html), which still works when asked for by name.
REEL_DOOR = "reel-page"


def reel_door(kit_name):
    """The address the kit page's Reel card opens (REEL_DOOR)."""
    q = quote(kit_name)
    return f"/reel.html?kit={q}" if REEL_DOOR == "reel-page" else f"/arrange.html?kit={q}&piece=reel"


def reel_link_words(made):
    """The Reels card's CTA, hers: "Create my reels →", or "Create another reel →" once a reel is made."""
    return (REEL_AGAIN if made else REEL_CREATE) + " →"


def design_door(kit_name, stories=False):
    """The Carousel card's and the Stories card's address: the designer, in its carousel or its stories shape."""
    return f"/design.html?kit={quote(kit_name)}" + ("&kind=stories" if stories else "")


def short_name(name):
    """Hers (server.py short_name): the folder name without a leading date."""
    return re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", name) or name


def _plural(n, one, many):
    return one if n == 1 else many


def _designs_words(d):
    return f"{d} saved design{_plural(d, '', 's')}"


def carousel_status(n, designs):
    """Her Carousel card's status line, with "1 slide" where hers said "1 slides" (one slide is a single post)."""
    if n:
        return f"{n} {_plural(n, 'slide', 'slides')} saved in the Carousel folder" + (f" · {_designs_words(designs)}" if designs else "")
    return f"{_designs_words(designs)}, no slides saved yet" if designs else KIT_WORDS["not_made"]


def stories_status(n, designs):
    """Her Stories card's status line."""
    if n:
        return f"{n} {_plural(n, 'story', 'stories')} saved in the Stories folder" + (f" · {_designs_words(designs)}" if designs else "")
    return f"{_designs_words(designs)}, no stories saved yet" if designs else KIT_WORDS["not_made"]


def _src(name):
    """A file's name as it goes into a picture's address on the kit page. Only the three characters that
    would cut an address short are changed, so every address written before reads the same."""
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
  if (href && href.charAt(0) === '/' && href.charAt(1) !== '/') location.href = href;     // only ever a page of the Assistant's own
}
// Steps 2 and 3 drawn again from the page as the Assistant builds it now, each box changed in place: the card
// keeps its shape and nothing else on the page moves (Nicole, Nov 10: "the layout never jumps or breaks apart")
function redraw(){
  return fetch(location.href, {cache: 'no-store'}).then(function(r){ return r.text(); }).then(function(t){
    const d = new DOMParser().parseFromString(t, 'text/html');
    if (d.body.dataset.kit !== KIT) return;
    document.body.dataset.rhythm = d.body.dataset.rhythm || '';
    d.querySelectorAll('[data-box]').forEach(function(n){
      const old = document.querySelector('[data-box="' + n.dataset.box + '"]');
      if (old && old.outerHTML !== n.outerHTML) old.replaceWith(document.importNode(n, true));
    });
  });
}
function box(piece){ return document.querySelector('[data-box="queue-' + piece + '"]'); }
function say(piece, t){ const b = box(piece), w = b && b.querySelector('.went'); if (w) w.textContent = t; }
let busy = false;
// Her question box (v25), on the page, never a browser pop-up: a title, a line, and a button per answer. Every
// word in it is set as text. Escape and the x close it with nothing done; the button that opened it gets the
// keyboard back.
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
// (The Nov 12 question about a piece with no words is gone since v36 section 4: no words anywhere.)
// Which reel goes in the queue, when the shoot has more than one (Nicole, Nov 12): a button for each reel that is
// made and not in the queue yet (the button's own list, names as text); no question when only one is left
function askWhichReel(a, then){
  let can = [];
  try { can = JSON.parse(a.dataset.reels || '[]'); } catch (e) { can = []; }
  can = can.filter(function(r){ return r && typeof r.id === 'string' && typeof r.name === 'string'; });
  if (!can.length) return;
  if (can.length === 1) { then(can[0].id, !!can[0].nocap); return; }
  askBox(W.which_title, W.which_text, can.map(function(r, i){ return {label: r.name, main: i === 0, fn: function(){ then(r.id, !!r.nocap); }}; }), a);
}
// A press on Add to my queue: which reel (a shoot with several), then into the queue
function press(a){
  if (busy) return;
  const piece = a.dataset.add;
  if (!live) { say(piece, W.saved_copy); return; }
  // v36 section 4 (Nicole, Dec 1): nothing is asked about words; the piece goes straight in
  const then = function(reel){ add(piece, reel); };
  if (a.dataset.multi) askWhichReel(a, then); else then();
}
function add(piece, reel){
  if (busy) return;
  if (!live) { say(piece, W.saved_copy); return; }
  if (!document.body.dataset.rhythm) { askRhythm(piece, reel); return; }      // asked once: how often they post, so each post gets a date
  busy = true;
  // "Adding it…" shows in the button itself, so the press moves nothing (her rule: buttons change in place, the
  // layout never jumps); only something going wrong brings in a line under it. After the rhythm chips there is
  // no button any more, so there the line says it.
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
// Put it on my calendar (round 4, Nicole): the "Put it on your calendar?" pop-up (put-day.js) asks which day; then the
// page is drawn again with the calendar's stage and day. Not now leaves everything as it was.
function putIt(b){
  if (busy || b.disabled) return;
  const piece = b.dataset.put === 'carousel' ? 'carousel' : 'reel';
  if (!live) { say(piece, W.saved_copy); return; }
  if (typeof window.putOnCalendar !== 'function') { say(piece, W.cant_add); return; }
  busy = true;
  const o = {kit: KIT, onDone: function(res){
    busy = false;
    if (res && (res.day || res.already)) redraw().catch(function(){ location.reload(); });
  }};
  if (b.dataset.reel) o.reel = b.dataset.reel; else o.what = 'carousel';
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
// One handler, in the capture phase, for everything inside a card that is not the card's own link. Nothing in a
// card is an <a> (a link inside a link breaks the card apart), so "See it in my feed" and the words box are
// opened from their data-href here; and no press in the queue box ever opens the card's page.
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
// her Open in CapCut: stops the card's link, says what happened on the line under it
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
// the folder buttons, at the top and on the quiet line (the Assistant opens the folder; the result shows on the
// line under them)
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
// a reel photo whose small copy is still being made: asked for again a little later
document.querySelectorAll('img[data-again]').forEach(function(i){
  let n = 0;
  // while it waits, an empty tile, never the browser's broken-picture icon (Dustin's first kit, Nov 7)
  function again(){ i.classList.add('wait'); if (++n <= 40) setTimeout(function(){ i.src = i.dataset.again + '&try=' + n; }, 1500); }
  i.addEventListener('error', again);
  i.addEventListener('load', function(){ if (i.naturalWidth) i.classList.remove('wait'); });
  if (i.complete) { if (i.naturalWidth) i.classList.remove('wait'); else again(); }
});
// back to this page from the reel page or a designer: drawn again, so it shows what was just made
window.addEventListener('pageshow', function(e){ if (e.persisted) location.reload(); });

// The kit, made (Nicole, Nov 17): the first time a kit opens, its photos pile up, fan out and fly in an arc into
// the Reels, Carousel and Stories cards, which pulse coral. Once per kit (her key, kitFan:<shoot>, kept in this
// browser); ?fan=1 plays it again. Skipped when the computer is set to reduce motion. It is only a picture laid
// over the page: presses pass through it, nothing waits for it, and it takes itself away when it ends.
function kitFan(){
  if (!live) return;
  let srcs = [];
  try { srcs = JSON.parse(document.getElementById('kit-fan').textContent) || []; } catch (e) { return; }
  if (!srcs.length || !Element.prototype.animate) return;
  const key = 'kitFan:' + KIT;
  let again = false, seen = false;
  try { again = new URLSearchParams(location.search).get('fan') === '1'; } catch (e) {}
  try { seen = !!localStorage.getItem(key); } catch (e) {}          // storage blocked: it simply plays
  if (seen && !again) return;
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  // each photo's small copy; one still being made is asked for again a few times, then left out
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
    try { localStorage.setItem(key, '1'); } catch (e) {}             // marked seen only when it really plays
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
  setTimeout(away, total + 1500);                                    // whatever happens, it never stays on the page
  try {
    els.forEach(function(im, k){
      im.alt = '';
      im.style.cssText = 'position:absolute;left:' + (cx - 55) + 'px;top:' + (cy - 69) + 'px;width:110px;height:138px;object-fit:cover;'
        + 'border-radius:8px;box-shadow:0 10px 26px rgba(31,36,48,.28);pointer-events:none;opacity:0;transform:' + pile(k) + ' scale(.6)';
      layer.appendChild(im);
      // 1. the pile appears
      im.animate([{opacity: 0, transform: pile(k) + ' scale(.6)'}, {opacity: 1, transform: pile(k) + ' scale(1)'}],
                 {duration: 420, delay: k * 35, easing: 'cubic-bezier(.2,.9,.3,1.2)', fill: 'forwards'});
    });
    // 2. it fans out
    setTimeout(function(){
      els.forEach(function(im, k){
        im.animate([{opacity: 1, transform: pile(k)}, {opacity: 1, transform: fanned(k)}],
                   {duration: 650, delay: k * 25, easing: 'cubic-bezier(.2,.8,.2,1)', fill: 'forwards'});
      });
    }, 650);
    // 3. each one flies in an arc into its card (Reels, Carousel, Stories), and the card pulses coral as it lands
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


# Her question box (v25), once at the end of the page and outside every card: "You haven't written a caption for
# your reel yet" and "Which reel goes in your queue?". An on-page box, never a browser pop-up. Its words are set
# by the page's script as text; the ones written here are hers for the box before it is first used.
ASK_BOX = ("<div class='nocap' id='nocap' hidden role='dialog' aria-modal='true' aria-labelledby='nocapTitle'><div class='box'>"
           f"<button class='x' id='nocapClose' type='button' aria-label='{html.escape(KIT_WORDS['close'])}'>&times;</button>"
           "<h3 id='nocapTitle'></h3>"
           "<p id='nocapText'></p>"
           "<div class='row' id='nocapRow'></div></div></div>")


def _font_css():
    """The fonts, the colour names and the rules every page shares (look.py): the plugin's own DM Sans, from the
    posting server's /look-font, nothing from the internet (decision 16)."""
    return look.head_css()


def _head(title, more_css=""):
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"{PAGE_MARK}<title>{html.escape(brand.title(title))}</title><style>{_font_css()}{look.CRUMBS_SAVED}\n{CSS}{more_css}</style></head>")


def _bar(when_words, shoot=None, trail=None):
    """Her bar (v27): the path at the top (Home › Hannah post kit, built by look.crumbs: the kit's crumb is where
    you are, no link), the product's name, the date. Her Back to home pill stays in the markup, hidden, as her
    page keeps it. shoot is the kit's folder name; None draws her plain 'Post kit' (the unreachable page)."""
    here = look.CRUMB_WORDS["post_kit"].format(shoot=look.short_name(shoot)) if shoot else look.CRUMB_WORDS["post_kit_none"]
    trail = trail if trail is not None else [(here, None)]      # the vault's page gives its own (My post kits › My vault)
    return (f"<div class='bar'><a class='homelink' style='display:none' href='/home'><span aria-hidden='true'>&larr;</span><span class='long'>Back to home</span>"
            f"<span class='short'>Home</span></a>{look.crumbs(trail)}{brand.bar()}<span class='when'>{html.escape(when_words)}</span></div>")


def unreachable_html(line=None):
    """Her page when the shoot can't be reached (the drive unplugged): her header and her one line (or ours, when
    the kit is there but its records can't be made into the page)."""
    return (_head("Post kit") + "<body><div class='wrap'>" + _bar("")
            + f"<header class='head'><span class='eyebrow'>{html.escape(KIT_WORDS['eyebrow'])}</span><h1>Post kit<em>.</em></h1>"
            f"<p class='lede'>{html.escape(KIT_WORDS['lede'])}</p></header>"
            f"<div id='pieces'><div class='problem'>{html.escape(line or KIT_WORDS['reach'])}</div></div></div></body></html>")


def _jpgs(folder):
    """A folder's pictures by its own listing (never a hidden one), in name order."""
    have = _names(folder)
    return sorted(have[k] for k in have if k.lower().endswith(".jpg") and not k.startswith("."))


def _step(n, label):
    return f"<div class='stepk'><span class='stepno'>{n}</span>{html.escape(label)}</div>"


# v36 section 4 (Nicole, Dec 1: "We're no longer doing captions at all"): each piece is 1 Make it, 2 Add to my queue.
# The words step (words_box, reels_words_box below) is drawn nowhere; the functions stay as code nothing links to.
QUEUE_STEP = 2


def words_box(kit_name, piece, w):
    """Step 2, hers: the dashed box that opens the words page for this piece. w is words.py's status for it
    ({answered, caption, hooks, picked}). A reel has hooks; a carousel a caption only (Nicole, Nov 10)."""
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
    """Step 2 of the Reel card when the shoot has more than one reel (Nicole, Nov 23: each reel gets its own
    caption): each reel by name with where ITS words stand, each row the way to that reel's own words page
    (&reel=<its id>). reel_list is reel_page.reels_for_kit's; statuses is {reel id: words.py's status}. Names
    are text only; nothing in it is an <a>."""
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
    """Hers: "Wed, Nov 11"."""
    try:
        return this_computer.strftime(date.fromisoformat(iso), "%a, %b %-d")
    except (ValueError, TypeError):
        return ""


def queue_box(piece, made, has_caption, q):
    """Step 2 since v36 (step 3 before; the words step is gone), hers: Add to my queue. Locked until the piece is made; its caption is optional (v25: without one
    the button carries data-nocap, and the page asks first, in her box). q is words_page.queue_state's for this
    piece ({status, date, ...}). Nothing in it is an <a>."""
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
        # decision 8: the photo they picked for the grid in the posting queue shows here too (the queue's own
        # small tile, by its address on this server; a picture only, no words of ours)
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
    """Step 3 of the Reel card when the shoot has more than one reel (hers, v25: reelsQueueBox): each reel's place
    in the queue by name, and one Add to my queue that asks which reel. reel_list is reel_page.reels_for_kit's;
    queues is {reel id: words_page.queue_state}. A reel that can go in is one that is made and is not in the
    queue yet; the button names them (data-reels, ids and names as text only), so the page asks "Which reel goes
    in your queue?" with a button each, or skips the question when one is left. Nothing in it is an <a>.
    has_caption (Nov 23, each reel its own caption): {reel id: does THAT reel have a caption}; each reel in the
    button's list says so itself ("nocap"), and the page asks the no-caption question about the reel they picked.
    (True or False, the older way, means every reel alike.)"""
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


# ---------- Dec 3 (Nicole, one set of dates: "the posting calendar owns all dates") ----------
# Step 2 of each card is "Put it on my calendar": each piece as the calendar says it ("<name>: Draft · on your calendar
# Fri, Dec 11"), or "not made yet" and a small Put it on my calendar button (ideas.put_piece: the first free day by
# the calendar's spacing). The words and days are the calendar's own (ideas.calendar_state), so the kit and the
# calendar always agree.

def _putday():
    """round 4: the "Put it on your calendar?" pop-up (ideas_page.putday_tag), or nothing when it can't be loaded."""
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


def kit_calendar(kit):
    """This kit's posts on the posting calendar: {"reels": {reel id: post}, "designs": {design id: post}, "carousel":
    post or None}. A post is ideas.calendar_state's (stage, date, title). Never raises: {} parts when it can't be read."""
    out = {"reels": {}, "designs": {}, "carousel": None}
    try:
        import ideas
        st = ideas.calendar_state()
    except (Exception, SystemExit):  # noqa: BLE001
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
        if p.get("piece") == "carousel" or (str(p["id"]).startswith("q:") and (p["group"] == "carousel" or p.get("qrole") == "carousel")):      # ours (v39 fix)
            out["carousel"] = p
    try:      # ours (v39 fix): with slides saved, the very post the day pop-up goes by (an idea's carousel, a saved design)
        if carousel_shown(kit)["files"]:
            out["carousel"] = ideas.piece_on_calendar(kit, what="carousel", st=st)
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    return out


def cal_words(p):
    """("Draft", "Fri, Dec 11") for a calendar post."""
    return KIT_WORDS["c_stage"].get(p.get("stage"), ""), nice_day(p.get("date"))


def cal_row(name, p, put_attrs=None, made=False):
    """One row of step 2: "<b>name</b>: <chip>Draft</chip> · on your calendar Fri, Dec 11", or "not made yet" and the
    small Put it on my calendar button (put_attrs: its data- attributes) for a piece that isn't on the calendar."""
    e = html.escape
    if p is not None:
        st, day = cal_words(p)
        return (f"<li><b>{e(name)}</b>: <span class='sw sw-{e(p.get('stage') or '')}'>{e(st)}</span> · "
                f"{e(KIT_WORDS['c_on'].format(day=day))}</li>")
    btn = (f" <button class='putit' type='button' {put_attrs}>{e(KIT_WORDS['c_put'])}</button>" if put_attrs else "")
    return f"<li><b>{e(name)}</b>: {e(KIT_WORDS['c_made_not'] if made else KIT_WORDS['r_not'])}{btn}</li>"


def cal_reels_box(reel_list, cal):
    """Step 2 of the Reels card (Dec 3, her mock-up): every reel of the shoot as the calendar says it."""
    rows = []
    for r in reel_list:
        p = cal["reels"].get(r["id"])
        rows.append(cal_row(r["name"], p, f"data-put='reel' data-reel='{html.escape(r['id'])}'", made=bool(r.get("made"))))
    return (f"<div class='w q' data-box='queue-reel'>{_step(QUEUE_STEP, KIT_WORDS['step_queue'])}<ul class='qreels'>{''.join(rows)}</ul>"
            "<p class='went'></p></div>")


def cal_piece_box(piece, made, cal, name=None, design=None, reel_id=None):
    """Step 2 of a card with one piece (the carousel, or a shoot's only reel), Dec 3: the piece as the calendar says
    it when it's on the calendar (a carousel design that is a calendar idea's counts: `design`); else her locked line
    until it is made ("Make your carousel first. Then put it on your calendar to give it a day."), then Put it on
    my calendar."""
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
    """Under a reel's strip (Dec 3, her mock-up): "<chip>Draft · Fri, Dec 11</chip> on your calendar"."""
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
    """Her strip when no slides are saved and the designer has sent a picture of the design (v24): that one
    picture, named by the kit's folder name and the design's id, with the picture's own time so a browser never
    shows an older one."""
    src = (f"/design-preview?kit={quote(kit_name)}&design={quote(str(pv['id']))}" + ("&kind=stories" if stories else "")
           + f"&v={int(pv['v'])}")
    return f"<div class='strip'><img class='dprev' src='{html.escape(src)}' alt=''></div>"


def card_facts(kit, rec=None):
    """What the three cards show, read from the kit's records and folders. Reads only. Every name in it is a
    photo's number or a file's name, never a path."""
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
    # v25: a shoot with more than one reel shows a preview of each ([] for a shoot with one: its card is as ever)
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
                            "video": r.get("video"), "count": len(mine), "photos": pics})
    # v27: the newest reel made, a CapCut project or a B-roll video saved whole from the page (Save my video): a
    # saved video counts as made, on a shoot with one reel as with several
    newest = reel_page.newest_made(kit, rec) or {}
    return {
        "reels": several,
        "reel_order": [x["n"] for x in order],
        "reel_photos": photos,                                  # {n, v, have, missing} for the ones the strip shows
        "reel": newest.get("name"),
        "reel_video": bool(newest.get("video")),                # the newest made is a saved video (its file name), not a CapCut project
        "reel_project": reel_page.newest_project(kit, rec),     # the newest CapCut project, if any (what Open in CapCut opens)
        "slides": [p.name for p in car["files"]],
        "designs": design.count_worked_on(kit, design.CAROUSEL),
        "stories": [p.name for p in sto["files"]],
        "story_designs": design.count_worked_on(kit, design.STORIES),
        # v24: the newest design that has a small picture of itself ({id, name, updated, v}), or None
        "design_preview": design.newest_preview(kit, design.CAROUSEL),
        "story_preview": design.newest_preview(kit, design.STORIES),
    }


def page_for_server(kit):
    """What the page server sends for /content/<kit>/Post kit.html: build_page's own answer, (the page, whether a
    small copy is still to be made). Nicole's v32: a kit with photos and no numbered list yet gets its list made
    first (kit_ready.py: `sheet` below, the one way photos get numbered, in the background), and while that takes
    more than a moment the page is her "Getting your photos ready…", which reloads itself into the real page. A
    kit that can't have a list (no photos yet, its drive unplugged) opens as it always did: this page works
    without one. Never used by `kit.py page`, which writes the real page or nothing.
    The standing Single posts kit (Nicole's v35, single_posts.py) is no shoot's post kit: its own page is the Single
    posts page, so the path at the top of one of its pages ("Single posts post kit") leads there."""
    try:
        if load_rec(kit).get("singles") is True:
            return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta http-equiv='refresh' content='0;url=/single-posts'>"
                    "<title>Single posts</title></head><body><p><a href='/single-posts'>Single posts</a></p></body></html>"), False
    except (OSError, ValueError):
        pass
    try:
        import kit_ready
        instead = kit_ready.page_instead(kit, unreachable_html, opens_without=True)
    except (Exception, SystemExit) as e:  # noqa: BLE001  (the cards' photos only; the page still opens)
        say(f"kit page: the photos of {kit.name!r} couldn't be got ready ({e.__class__.__name__}: {str(e)[:120]})")
        instead = None
    if instead is not None:
        return instead, False
    return build_page(kit)


FAN_MOST = 9          # hers: 9 photos pile up and fan out
HEAD_PHOTOS = 4       # v41 (Nicole, Dec 14, her pick "Fanned photos"): beside the post kit's name, so you know the shoot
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
/* (Nicole, Dec 15: the fan sat over the buttons) it stays up in the blank space beside the name, above the buttons */
@media (max-width:820px){.kcol{position:relative;transform:none;margin:6px 0 10px}}
/* ours (v41 fix): beside the fan, the name, the buttons and the lines under them keep clear of it (the fourth button sat
   under the prints in a window 821 to about 1180 px wide); and in a narrow window the fan sits where it is put, under the
   header's own lines (top:50% was still on it there, so it lay over the first card's heading) */
@media (min-width:821px){header.head:has(.kcol)>:not(.kcol):not(.lede){max-width:calc(100% - 320px)}}
@media (max-width:820px){.kcol{top:auto;right:auto}}
"""


def head_photos(kit, rec):
    """v41: HEAD_PHOTOS small photos spread through the whole shoot (start, middle, end), for the fan beside the
    post kit's name. The pickers' own /kit-photo addresses (never a path); a photo that can't be shown is skipped.
    None at all: the header is drawn as before. Reads only."""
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
    except (Exception, SystemExit):  # noqa: BLE001  (the fan is a nicety; the page opens without it)
        return []
    # photos whose small copy is made already (a photo just added may still be waiting for one): never a blank print
    shown = [ph for ph in photos if not ph["missing"] and ph["have"]]
    if len(shown) > HEAD_PHOTOS:
        shown = [shown[round(i * (len(shown) - 1) / (HEAD_PHOTOS - 1))] for i in range(HEAD_PHOTOS)]
    kq = quote(kit.name)
    return [f"/kit-photo?kit={kq}&n={ph['n']}&size=s&v={quote(ph['v'] or '')}" for ph in shown]


def fan_facts(kit, rec, reel_order):
    """The photos the fan plays with the first time a kit opens (Nicole's v28): the reel's photos in their order
    first, then photos spread evenly through the shoot, each once, 9 at most; a kit with fewer uses what it has,
    a kit with none gets an empty list and nothing plays. Returns (their addresses, whether one still has no small
    copy made). An address is the pickers' own /kit-photo with the photo's number: never a path or a file name.
    Reads only."""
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
    # a few more than 9 are looked at, so a photo that can't be shown doesn't leave the fan short
    photos, _ = arrange.page_photos(kit, rec, [by_n[n] for n in chosen[:FAN_MOST * 2]])
    shown = [ph for ph in photos if not ph["missing"]][:FAN_MOST]
    kq = quote(kit.name)
    return ([f"/kit-photo?kit={kq}&n={ph['n']}&size=s&v={quote(ph['v'] or '')}" for ph in shown],
            any(not ph["have"] for ph in shown))


def steps_facts(kit, f):
    """Steps 2 and 3 for the reel and the carousel: each piece's words (words.py status: the words page's record,
    nothing else) and its place in the posting queue (words_page.queue_state, the same one the words page shows),
    and whether a posting rhythm is set. Reads only. A words record or a queue that can't be read just now reads
    as nothing written and nothing queued; the kit page still opens."""
    out = {"words": {}, "queue": {}, "rhythm": False}
    try:
        st = words_status(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        st = {}
    try:
        import words_page
    except (Exception, SystemExit):  # noqa: BLE001
        words_page = None
    for piece in ("reel", "carousel"):
        w = st.get(piece) if isinstance(st, dict) else None
        out["words"][piece] = w if isinstance(w, dict) else {}
        q = {}
        if words_page is not None:
            try:
                q = words_page.queue_state(kit, piece, f["slides"])
            except (Exception, SystemExit):  # noqa: BLE001
                q = {}
        out["queue"][piece] = q
        out["rhythm"] = out["rhythm"] or bool(q.get("interval"))
    out["reels"] = {}
    for r in f.get("reels") or []:           # v25: several reels, each with its own spot in the queue
        q = {}
        if words_page is not None:
            try:
                q = words_page.queue_state(kit, "reel", f["slides"], version=r["id"])
            except (Exception, SystemExit):  # noqa: BLE001
                q = {}
        out["reels"][r["id"]] = q
        out["rhythm"] = out["rhythm"] or bool(q.get("interval"))
    # Nov 23: each reel has its own words. {reel id: words.py's status} for a shoot with several reels
    out["reel_words"] = {}
    if f.get("reels"):
        try:
            import words as words_mod
            out["reel_words"] = words_mod.reels_status(kit, [r["id"] for r in f["reels"]])
        except (Exception, SystemExit):  # noqa: BLE001
            out["reel_words"] = {}
    return out


def single_talk(kit):
    """Where a single post's talking reel stands, for its own post kit page: {"project": the newest talking reel
    made in CapCut, or "", "cut": is there a script on its talking page}. Only read; whatever goes wrong (the
    record busy or unreadable, no talking reel at all) reads as nothing there."""
    out = {"project": "", "cut": False}
    try:
        import talking_rec
        t = talking_rec.load(kit)
        made = [m["project"] for m in (t.get("made") if isinstance(t.get("made"), list) else [])
                if isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"]]
        out["project"] = made[-1] if made else ""
        out["cut"] = bool(t.get("words"))
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    return out


def build_page(kit):
    """The kit page, as her post kit's three cards. Returns (the page, whether a reel photo's small copy is still
    to be made: the server then starts making them)."""
    rec = load_rec(kit)
    # v29: the vault's own post kit page is this same page with her lede, the strip of what is in it, her three
    # card lines and her "Tell your assistant what this reel is" box (vault_page.py). Everything else is as ever.
    vp = None
    if is_vault(rec):
        import vault_page as vp
    name = shown_name(kit, rec)                  # what they renamed it to (v35), else the name it was made under
    when = rec.get("date") if isinstance(rec.get("date"), str) and rec.get("date") else ""   # a date changed by hand into a number is left out
    when = when or (kit.name[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", kit.name) else "")
    try:
        when_words = this_computer.strftime(date.fromisoformat(when), "%B %-d, %Y")
    except (ValueError, TypeError):
        when_words = when
    f = card_facts(kit, rec)
    steps = steps_facts(kit, f)
    cal = kit_calendar(kit)                      # Dec 3: the calendar's words and days for this kit's pieces
    kq = quote(kit.name)

    # the Reels card
    pics = [p for p in f["reel_photos"]]
    need_previews = any(not p["have"] and not p["missing"] for p in pics)
    srcs = [f"/kit-photo?kit={kq}&n={p['n']}&size=s&v={quote(p['v'] or '')}" for p in pics]
    srcs += [""] * max(0, len(f["reel_order"]) - len(srcs))         # for her "+N": only the first 7 are drawn
    reel_strip = (_strip(srcs, STRIP_REEL, tall=True, again=True) if f["reel_order"]
                  else f"<p class='empty'>{html.escape(KIT_WORDS['reel_none'])}</p>")
    capcut_button = f" <button class='go' id='capcut' type='button'>{html.escape(KIT_WORDS['open_capcut'])}</button>"
    reel_status = (_status(f"{html.escape(OUR_KIT_WORDS['saved_video'])} <b>{html.escape(f['reel'])}</b>", True,
                           capcut_button if f.get("reel_project") else "")
                   if f["reel"] and f.get("reel_video")           # v27: a B-roll video saved from the page (ours: hers has no words for it on this card)
                   else _status(f"{html.escape(KIT_WORDS['in_capcut'])} <b>{html.escape(f['reel'])}</b>", True, capcut_button)
                   if f["reel"] else cal_strip_status(cal["reels"]["v1"]) if cal["reels"].get("v1")      # Dec 3
                   else _status(html.escape(KIT_WORDS["not_made"]), False))
    # v25: several reels from one shoot: a preview of each one, by name (hers: up to 7 photos, then "+N"; "In
    # CapCut: <its newest project>" or "Not made yet"), and one Open in CapCut under them when any is made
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
            # v27: a reel whose newest make is a saved B-roll video (reels_for_kit: its "project" is then the video's file name)
            in_capcut = r["project"] and r["project"] != r.get("video")
            made = (_status(f"{html.escape(KIT_WORDS['in_capcut'])} <b>{html.escape(r['project'])}</b>", True) if in_capcut
                    else _status(f"{html.escape(OUR_KIT_WORDS['saved_video'])} <b>{html.escape(r['project'])}</b>", True) if r["project"]
                    else cal_strip_status(cal["reels"][r["id"]]) if cal["reels"].get(r["id"])      # Dec 3: the calendar's stage and day
                    else _status(html.escape(KIT_WORDS["not_made"]), False))
            parts.append(f"<div class='onereel' data-reel='{html.escape(r['id'])}' title='{html.escape(OUR_KIT_WORDS['open_this_reel'], quote=True)}'>"
                         f"<div class='rn'>{html.escape(r['name'])}</div>{st}{made}</div>")
        reel_strip = "".join(parts)
        reel_status = (f"<div class='status'><button class='go' id='capcut' type='button'>{html.escape(KIT_WORDS['open_capcut'])}</button></div>"
                       if any(r["project"] and r["project"] != r.get("video") for r in several) else "")

    # the Carousel card
    slides = f["slides"]
    # v24: no slides saved, but the designer has sent a picture of the design they're working on: that picture
    # and her line. Saved slides still win, the piece is not "made" and its queue step stays locked.
    car_pv = None if slides else f.get("design_preview")
    car_strip = (_strip([f"Carousel/{_src(n)}" for n in slides], STRIP_SLIDES) if slides
                 else _preview_strip(kit.name, car_pv) if car_pv
                 else f"<p class='empty'>{html.escape(KIT_WORDS['carousel_none'])}</p>")
    car_status = (KIT_WORDS["preview_of"].format(name=car_pv["name"]) if car_pv
                  else carousel_status(len(slides), f["designs"]))
    # (hers says "Open my carousel" beside every preview: in hers a design with a picture is always a counted one.
    # Ours leaves the assistant's own first design out of the count, so the picture decides the button too.)
    car_cta = KIT_WORDS["carousel_open"] if slides or f["designs"] or car_pv else KIT_WORDS["carousel_make"]

    # the Stories card
    stories = f["stories"]
    sto_pv = None if stories else f.get("story_preview")
    sto_strip = (_strip([f"Stories/{_src(n)}" for n in stories], STRIP_SLIDES, tall=True) if stories
                 else _preview_strip(kit.name, sto_pv, stories=True) if sto_pv
                 else f"<p class='empty'>{html.escape(KIT_WORDS['stories_none'])}</p>")
    sto_status = KIT_WORDS["preview_stories"] if sto_pv else stories_status(len(stories), f["story_designs"])
    sto_cta = KIT_WORDS["stories_open"] if stories or f["story_designs"] or sto_pv else KIT_WORDS["stories_make"]

    def steps_col(piece, made):
        """Step 2, hers since v36 (section 4: no captions): the queue box alone (locked until made), never a words
        box and never the caption question (has_caption True: the button adds at once). A shoot with several
        reels has her list of reels in the Reel card's queue box."""
        # Dec 3 (one set of dates): "Put it on my calendar", in the calendar's own words (was the posting queue's box)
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
        # the card is a link, so nothing inside it is an <a> (see the note above KIT_WORDS)
        return (f"<a class='piece' data-piece='{piece}' href='{html.escape(href)}'><div>"
                + (_step(1, KIT_WORDS["step_make"]) if wrds is not None else "")
                + f"<div class='top'><h2>{html.escape(title)}<span class='ratio'>{ratio}</span></h2><span class='cta'>{html.escape(cta)} &rarr;</span></div>"
                f"<p class='sub'>{html.escape(sub)}</p>{strip}{status}" + ("<p class='went'></p>" if went else "")
                + "</div>" + (f"<div class='words'>{wrds}</div>" if wrds is not None else "") + "</a>")

    # A single post with no photo (v33, one_video.py): only its Reels card. The Carousel and Stories cards, the
    # Photos folder's button and the photo-search line all need photos it has not got (review, Nov 30: the two
    # designer links opened "This shoot isn't ready... say make posts from this shoot"). With photos in its list
    # it is a post kit like any other and shows everything.
    import arrange as _arrange
    bare = is_single(rec) and not _arrange.sheet_rows(kit)
    if bare:
        # its Reels card in a single post's own words (review, Nov 30): nothing about "this shoot", the two kinds
        # that need photos, or picking reel photos it has not got; and where its talking reel stands
        reel_sub = OUR_KIT_WORDS["single_reel_sub"]
        if not f["reel_order"] and not several:
            reel_strip = f"<p class='empty'>{html.escape(OUR_KIT_WORDS['single_reel_none'])}</p>"
        if not f["reel"] and not several:
            talk = single_talk(kit)
            if talk["project"]:
                reel_status = _status(f"{html.escape(OUR_KIT_WORDS['single_talk_made'])} <b>{html.escape(talk['project'])}</b>", True)
            elif talk["cut"]:
                reel_status = _status(html.escape(OUR_KIT_WORDS["single_talk_cut"]), False)
    # the Stories card is as it was: no words box and no queue step (no words for stories; they aren't on the grid)
    cards = (card("reel", reel_door(kit.name), KIT_WORDS["reel"], "9:16", REEL_AGAIN if f["reel"] else REEL_CREATE,
                  reel_sub, reel_strip, reel_status, steps_col("reel", bool(f["reel"])), went=True)) if bare else (card("reel", reel_door(kit.name), KIT_WORDS["reel"], "9:16", REEL_AGAIN if f["reel"] else REEL_CREATE,
                  reel_sub, reel_strip, reel_status, steps_col("reel", bool(f["reel"])), went=True)
             + card("carousel", design_door(kit.name), KIT_WORDS["carousel"], "4:5", car_cta, car_sub,
                    car_strip, _status(html.escape(car_status), bool(slides)),
                    steps_col("carousel", bool(slides)))
             + card("stories", design_door(kit.name, stories=True), KIT_WORDS["stories"], "9:16", sto_cta, sto_sub,
                    sto_strip, _status(html.escape(sto_status), bool(stories))))

    # the quiet line under the cards (decision 12): what else the kit folder holds, each with its folder's button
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

    # her three buttons under the lede, and the line that says what happened; the queue is a page of this same server
    points = vp is None and is_pointing(kit, rec)      # ours (kit points)
    folders = (f"<p class='folders'><button class='go' type='button' data-sub=''>{html.escape(KIT_WORDS['open_kit'])}</button> "
               + ("" if bare else f"<button class='go' type='button' id='kpFind'>{html.escape(OUR_KIT_WORDS['find_photos'])}</button> " if points
                  else f"<button class='go' type='button' data-sub='Photos'>{html.escape(KIT_WORDS['open_photos'])}</button> ") +
               f"<a class='go' id='queueLink' href='/calendar'>{html.escape(KIT_WORDS['my_queue'])} &rarr;</a></p>"
               "<p class='went' id='folderWent'></p>")

    add_tail = ""
    points_strip = ""
    if points:
        # ours (kit points): the strip that says when the photos can't be reached (with its button beside the line),
        # and Find my photos where Open the Photos folder would be (there is no such folder: nothing was copied)
        import kit_points
        points_strip = ("<style>body:not(.live) #kpFind,body:not(.live) #kpStrip{display:none}</style>"
                        + kit_points.banner_tag(kit))             # right under the top bar, where it is seen at every width
        add_tail = "<script>" + FIND_SCRIPT + "</script>"            # (after the button it belongs to)
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True and photos_dir(kit, rec) == kit / "Photos":
        folders = folders.replace(f"<a class='go' id='queueLink'", f"<button class='go' type='button' id='kitAdd'>{html.escape(OUR_KIT_WORDS['add_photos'])}</button> "
                                  "<a class='go' id='queueLink'", 1)
        add_tail += ("<script src='/box.js'></script><script>" + ADD_SCRIPT.replace("__CANT__", json.dumps(OUR_KIT_WORDS["add_photos_cant"])) + "</script>")

    lede, style, tail, trail = KIT_WORDS["lede"], "", "", None
    # v29: "Getting your photos ready to search: 40 of 72." while this kit's photos are looked at, then the line to
    # copy for fuller descriptions (photo_words.py). The page works the same without it.
    try:
        import photo_words
        pw_html, pw_css, pw_tail = ("", "", "") if bare else photo_words.page_parts(kit, rec)
        # v36 section 3 (Nicole, Dec 1): no "copy this into the chat" line on the kit page (the Mac's "laughing or a
        # kiss" line and the PC's). "Getting your photos ready to search" stays. Hers hides #pwMore the same way; the
        # element stays (the script beside it reads it) and can never show. A photo_words that no longer draws it
        # changes nothing here.
        pw_html = re.sub(r"(<div\b[^>]*\bid=(['\"])pwMore\2)", r"\1 style='display:none!important'", pw_html, count=1)
    except Exception:  # noqa: BLE001
        pw_html, pw_css, pw_tail = "", "", ""
    if bare:
        lede = OUR_KIT_WORDS["single_lede"]
    if vp is not None:
        # her vault page has the strip where a shoot's page has its folder buttons (screenshot 03); the line
        # that says what a press did is inside the strip. #folderWent stays, empty, for the page's own script.
        lede = vp.WORDS["lede"]
        folders = vp.strip_html(kit) + "<p class='went' id='folderWent'></p>"
        style = "\n" + vp.CSS
        tail = (f"<script type='application/json' id='vault-words'>{vp.page_words()}</script><script>{vp.SCRIPT}</script>")
        trail = [(vp.WORDS["back"], "/make-posts#kits"), (name, None)]

    # v28: the photos that fan out into the cards the first time this kit opens (the page's script decides whether)
    try:
        fan, fan_need = fan_facts(kit, rec, f["reel_order"])
    except Exception:  # noqa: BLE001  (the fan is a flourish: it never stops the page from being built)
        fan, fan_need = [], False
    need_previews = need_previews or fan_need

    import words_page
    page_words = {k: KIT_WORDS[k] for k in ("opening_capcut", "capcut_unreached", "how_often", "how_often_b", "adding", "cant_add", "not_saved",
                                            "which_title", "which_text", "c_putting")}      # (v36: no nocap_* words reach the page)
    page_words.update({k: OUR_KIT_WORDS[k] for k in ("opening", "unreached")})
    page_words["saved_copy"] = OUR_KIT_WORDS["saved_copy"].format(name=name)
    page_words["rhythms"] = list(words_page.RHYTHMS)          # her five chips, the words page's own list
    # v35: Rename at the top of the kit itself (not the vault: it keeps its name). Only the name the Assistant shows
    # changes; a kit they renamed says so in the path at the top too.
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
    # v38 section 5 (Nicole, Dec 2): "Ideas for this shoot" and "Trending right now" under the cards (ideas_page.py),
    # and section 4's line while the kit has no clips. Not on the vault's page, a single post's or the Single posts kit.
    ideas_html = ideas_css = ideas_tail = ""
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True:
        try:
            import ideas_page
            ideas_html, ideas_css, ideas_tail = ideas_page.kit_section(kit)
            folders = folders.replace("<p class='went' id='folderWent'></p>",
                                      ideas_page.footage_line(kit) + "<p class='went' id='folderWent'></p>", 1)
        except (Exception, SystemExit) as e:  # noqa: BLE001  (the ideas never stop the post kit page from opening)
            say(f"kit page: the ideas couldn't be drawn ({e.__class__.__name__}: {str(e)[:120]})")
            ideas_html = ideas_css = ideas_tail = ""
    head_fan = ""                 # v41: a few of the shoot's photos, fanned beside its name (real post kits only)
    if vp is None and not bare and not is_single(rec) and rec.get("singles") is not True:
        srcs = head_photos(kit, rec)
        if srcs:
            head_fan = "<div class='kcol' aria-hidden='true'>" + "".join(f"<img src='{html.escape(u, quote=True)}' alt=''>" for u in srcs) + "</div>"
            style += HEAD_CSS
    page = (_head(name + " · Post kit", style + pw_css + ideas_css + REEL_OPEN_CSS)
            + f"<body data-kit='{html.escape(kit.name)}' data-name='{html.escape(name)}' data-rhythm='{'1' if steps['rhythm'] else ''}'"
            + (" data-vault='1'" if vp is not None else "") + "><div class='wrap'>" + _bar(when_words, kit.name, trail) + points_strip
            + f"<header class='head'><span class='eyebrow'>{html.escape(KIT_WORDS['eyebrow'])}</span><h1>{html.escape(name)}<em>.</em></h1>{rename_html}"
            f"<p class='lede'>{html.escape(lede)}</p>{folders}{head_fan}</header>{pw_html}"
            f"<div id='pieces'>{cards}</div>{ideas_html}{also}</div>"
            + ASK_BOX +
            f"<script type='application/json' id='kit-words'>{json.dumps(page_words, ensure_ascii=True).replace('<', chr(92) + 'u003c')}</script>"
            f"<script type='application/json' id='kit-fan'>{json.dumps(fan, ensure_ascii=True).replace('<', chr(92) + 'u003c')}</script>"
            f"<script>{SCRIPT}</script>{tail}{pw_tail}{rename_tail}{add_tail}{ideas_tail}<script>{REEL_OPEN_SCRIPT}</script>"
            f"{_putday()}</body></html>")       # round 4: the "Put it on your calendar?" pop-up
    return page, need_previews


# Rename at the top of the kit (v35): a small link under the name opens a box with its own Save right there. The
# save is POST /kit-rename (post_kits.py, through the pickers' guard); the page is drawn again with the new name.
# + Add photos on the kit's own page: the one box that adds photos (new_kit_box.py, /box.js on this same server),
# on this kit. When it is done the page is drawn again, so the count and the cards are today's. Only on the live
# page (the saved copy opened as a file has no server behind it).
# (Nicole, Dec 2) each reel's preview on the Reels card opens THAT reel, not the reel chooser (the card is a link to it)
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

# ours (kit points): Find my photos on the post kit's own page, always there for a kit that points. The press is the
# strip's own (kit_points.banner_tag gives window.kit_points_find): the computer's folder window, then what was found,
# said right under the button that was pressed.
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
    """The saved copy of the kit page (the same page the server builds on every request), in the hidden folder."""
    page = page_html(kit)
    tidy_own_files(kit)
    _write_text_whole(page_path(kit), page)     # whole or not at all, UTF-8 (the page says charset utf-8)
    return page_path(kit)


def show(kit):
    rec = load_rec(kit)
    say(f"{rec.get('name', kit.name)}  ({kit})")
    # the count the sheet, the pages and posts.py list give (every photo numbered on the sheet, a TIFF too); before
    # there is a sheet, the finished photos in the folder. The folder is always named, so --folder can be read from it.
    import arrange
    rows = arrange.sheet_rows(kit)
    if is_pointing(kit, rec):
        # ours (kit points): no folder to name; the photos are used where they are (kit_points.py status says how they stand)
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
    # (v36 section 4, Nicole, Dec 1: no captions. The "Words:" line went from here in the fix round, Dec 2, so the
    # chat is never invited to offer a caption or a hook.)
    say(f"  Page: {page_path(kit)}" if page_path(kit).exists() else "  Page: not yet")


def read_their_file(path):
    """A file Claude wrote for a command (their words, a caption list): UTF-8, with or without the mark some PC
    editors put at the start ("-sig")."""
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
    w = sub.add_parser("words"); w.add_argument("words", nargs="?"); w.add_argument("--file")     # the old way: only says where the words are written now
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
        except OSError as e:        # T20: the settings can't be read or saved right now, and stay as they were
            say("STOP: " + (getattr(e, "words", None) or studio_file.OUR_WORDS["not_saved"]))
            return 1
        say(f"Voice: {len(vv.get('samples', []))} captions of theirs, {len(vv.get('never', []))} they'd never write, for {vv.get('audience', 'both')}.")
        return 0
    if a.cmd == "words":
        # before the kit is even looked for: nothing is read, nothing is written, an older words.json stays as it is
        say(WORDS_MOVED)
        return 2
    if a.cmd == "start":
        full = studio_file.own_disk_full()      # T22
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
            if not rec.get("photos") and not is_pointing(kit, rec):     # ours (kit points): a pointing kit's names come from its record, never a folder
                names_now = [f.name for f in photo_files(photos_dir(kit, rec))]

                def note(rec):
                    # one step under the kit's lock, and only this field (Dec 23; see set_picks)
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
        told(kit, said); say("Kept."); return 0      # v36: no captions, so it shapes none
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
        load_rec(kit)                               # can't be read: the plain line and the way on (_plain_stop)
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
