#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import errno
import json
import os
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup
import clips
import cards
import record_file
import this_computer
from where import drive_note, locate, same_place, today
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LOCK = HOME / "second-copy.lock"
RUNNING = HOME / "second-copy.running.json"
RECORD = "second-copy.json"
BEFORE = "manifest.before-second-copy.json"
MISSED = "second-missed.json"
MARGIN = 2 * 1024 ** 3

LAYOUT_MAIN = "main"
LAYOUT_CARD = "card"
MIRROR_RECORDS = ".studio-second"
FOLLOW_LOG = "second-follow-log.json"
FOLLOW_KEPT = 6
GOING = "second-copy.going.json"
LATER = "second-follow-later.json"
MOVING = ".studio-moving"
REMEMBER_SECOND = False

OUR_WORDS = {
    "no_records": "I can't find that backup's records. Is the drive your photos are on plugged in?",
    "unfinished": "That backup isn't finished yet, so there's nothing to make a second copy of. Finish the backup first.",
    "problems": "That backup stopped with a problem, so I won't copy it yet. Sort out what its report says first.",
    "sample": "That backup was a sample of the card, for a test, so it gets no second copy.",
    "no_place": "I can't see that drive right now. Is it plugged in?",
    "onto_card": "That is the memory card itself. A second copy belongs on a drive that never gets formatted.",
    "a_card": "That is a memory card. A second copy belongs on a drive that never gets formatted.",
    "inside": "That is inside the backup's own folder. Pick a different drive for the second copy.",
    "same_drive": ("That is the drive your photos are already on ({drive}). A copy there is not a second place: "
                   "if that drive fails, both are gone. Pick a different drive."),
    "no_room": ("Not enough room on {drive}: this backup is {need} and there is {free} free. "
                "Free up about {short}, or pick another drive."),
    "another_there": ("{drive} already has a folder with this backup's name, holding a different backup. "
                      "So nothing gets mixed up, I won't copy into it."),
    "folder_there": ("{drive} already has a folder called {folder} that isn't part of this second copy. So nothing "
                     "gets mixed up, I won't copy into it. Rename that folder, or pick another drive."),
    "unsorted": ("This backup's photos aren't sorted into shoots yet, and the second copy is laid out like your "
                 "shoots. Finish the backup first."),
    "mid_rename": ("One of this backup's shoots is part way through being renamed. Tell the Assistant, and once "
                   "that's finished the second copy can be made."),
    "mid_join": ("Shoots in this backup are part way through being put in one folder. Tell the Assistant, and once "
                 "that's finished the second copy can be made."),
    "rename_stands": ("After a rename, {n} file{s} in this backup could not be matched with the backup, so I won't make a "
                      "second copy yet. Tell the Assistant and it will take a look."),
    "notes_unreadable": ("I can't read this backup's own notes right now, so I haven't copied anything. Try again in a "
                         "moment. If I say this again, tell the Assistant."),
    "has_one": "This backup already has a second copy, on {drive}. Nothing to do.",
    "has_one_elsewhere": "This backup already has a second copy, on {drive}. I keep one second copy of a backup.",
    "busy": "A second copy is already being made. One at a time: try again when it's done.",
    "ready": "Ready: {n} files, {size}, to {drive}.",
    "copying": "Copying to {drive}: {done} of {total}.",
    "keep_card": "Keep your card in until this is done.",
    "done": "Second copy made on {drive}: {total} files, every one checked.",
    "like_main": " It has the same folders and photo names as {photos}.",
    "card_layout": ("This second copy was made the earlier way: its folders and names are the memory card's, "
                    "not your shoots'. Every file in it is checked all the same."),
    "from_drive": " It was made from the copy on {photos}, since the card wasn't in.",
    "some_from_drive": " {n} of them came from the copy on {photos}, since the card wasn't in for those.",
    "upright": " {n} video clip{s} the upright one{s2} from your drive.",
    "nothing_removed": "Nothing was removed. Press Make a second copy to carry on.",
    "stopped_dest": "{drive} stopped answering part way, at {done} of {total}. Is it still plugged in?",
    "stopped_full": "{drive} filled up part way, at {done} of {total}.",
    "stopped_photos": "The drive your photos are on stopped answering part way, at {done} of {total}. Is it still plugged in?",
    "stopped_readback": "A file did not read back from {drive} the way it was written, so I stopped at {done} of {total}. That drive may have a fault.",
    "stopped_killed": "The copy stopped before it finished, at {done} of {total}.",
    "stopped_folder": ("{drive} has a folder called {folder} that isn't part of this second copy, so I stopped at "
                       "{done} of {total}."),
    "differs": "{n} file{s} already on {drive} {are} different from your backup, so I left {them} alone.",
    "changed": "{n} photo{s} on your drive no longer match{es} what the backup recorded, so {they} {were} not copied.",
    "edited": ("{n} photo{s} on your drive {have} been changed since the backup (saved over, by an editing program for "
               "instance), so I can't make a checked copy of {them} from your drive. {They} {are} still on your drive. "
               "If the card still has {them}, put it in and press Make a second copy."),
    "edited_no_card": ("{n} photo{s} on {photos} {have} been changed since the backup (saved over, by an editing program "
                       "for instance), and the card isn't in, so I can't make a checked second copy from the drive alone. "
                       "Your photos on {photos} are still there. If the card still has them, put it in and press Make a "
                       "second copy. If the card has been formatted, this backup can't get a checked second copy any more."),
    "missing": "{n} photo{s} could not be found on your drive, so {they} {were} not copied.",
    "not_all": "{done} of {total} files are copied and checked so far.",
    "eject_wait": "A second copy is still being made from this card. It won't be long.",
    "missed": "Your second drive wasn't plugged in, so there's one copy for now. Plug it in and press Make a second copy.",
    "saved_unused": ("You had {drive} saved for a second copy after every backup. I ask each time now instead: "
                     "press Make a second copy whenever you want one."),
    "not_remembered": "(Not saved for every backup: the second drive is asked each time now.)",
    "follow_done": "Your second copy on {drive} has the same folders and names as {photos} again.",
    "follow_waiting": ("Your second copy on {drive} still has the folders and names from before. "
                       "Plug {drive} in and it will catch up."),
    "follow_busy": "A second copy is being made right now; it takes the new names itself before it finishes.",
    "follow_later": ("Your second copy on {drive} still has the folders and names from before. Another second copy "
                     "is being made right now; this one catches up as soon as that is done."),
    "follow_part_way": ("Your second copy on {drive} was part way through taking its new folders and names. "
                        "It finishes by itself in a moment."),
    "follow_problem": ("I couldn't give your second copy on {drive} the same folders and names as {photos}: {why} "
                       "Nothing was removed or written over. Tell the Assistant and it'll sort it out."),
    "follow_folder": "a folder called {folder} is already there that isn't part of the copy.",
    "follow_in_way": "something else already has a name one of its files should take.",
    "follow_gone": "{n} file{s} of the copy {are} not where {they} {were} left.",
    "follow_unproved": "{n} file{s} could not be proved the same after the move.",
    "follow_cant": "something unexpected stopped it.",
    "follow_notes": "I can't read this backup's own notes right now.",
    "record_unreadable": ("I can't read this second copy's own record right now, so I haven't changed anything. "
                          "Tell the Assistant."),
    "record_unreadable_made": ("I can't read this second copy's own record right now, so I can't tell whether it "
                               "still has the same folders and names as {photos}. Tell the Assistant."),
    "follow_dropped": ("Your second copy on {drive} was part way through taking its new folders and names when "
                       "{drive} stopped answering. Plug {drive} back in and it will finish by itself."),
    "follow_dropped_why": "the drive stopped answering part way.",
    "follow_not_here": ("I can't find your second copy on the drive called {drive} that is plugged in right now, "
                        "so it still has the folders and names from before. If that is a different drive with the "
                        "same name, plug in the one that has the copy and it will catch up."),
    "follow_not_here_why": "this copy's files are not on the drive that is plugged in.",
    "rechecking": "Checking what was already copied to {drive} before carrying on: {done} of {total}.",
    "lost_some": ("{n} of the {total} files in your second copy on {drive} {are} no longer there. "
                  "Press Make a second copy, pick {drive}, and I'll copy just what's missing."),
    "lost_all": ("I can't find your second copy on {drive} any more. If you moved or renamed its folders, put them back "
                 "as they were. If not, press Make a second copy to make a new one."),
    "lost_other": ("I can't find your second copy on the {drive} that's plugged in. If you erased it, press Make a second "
                   "copy and pick it. If it's another drive with that name, plug in the right one."),
    "resized": ("{n} file{s} in your second copy on {drive} {have} been changed since {they} {were} copied, so "
                "{they} no longer match{es} your backup. I never write over {them}. To have your backup's own "
                "version there again, move {them} out of that folder, then press Make a second copy."),
    "lost_elsewhere": "This backup's second copy was made on {drive}, so I won't start another one here. {line}",
    "gone_both": ("{n} photo{s} of this backup {have} been deleted or moved from both {photos} and {drive} since, so "
                  "there is nothing to copy."),
    "put_aside": (" {n} file{s} already there no longer matched your backup, so I copied {them} again. What was there "
                  "is kept in a hidden folder on {drive}."),
    "unproved_made": ("{n} file{s} in your second copy on {drive} could not be proved the same after taking "
                      "{their} new name{s}: {names}. Press Make a second copy, pick {drive}, and I'll copy {them} again."),
    "and_more": " and {n} more",
    "culled": "{n} photo{s} {have} been deleted or moved from your drive since the backup, so there was nothing to copy.",
    "culled_rest": "The other {n} {are} copied and checked.",
    "same_device": ("That is the same drive as your photos, under a second name. A copy there would not be a "
                    "second place. Pick a different drive."),
    "in_reader": "{drive} is in a card reader. Use it for your second copy only if it is a drive you never format.",
    "in_reader_say": " If it is, tell the Assistant.",
    "settling": "Making sure everything is written to {drive}...",
    "too_big": ("{drive} is formatted in a way that can't hold a file over 4 GB, and one file in this backup is {size}. "
                "Pick another drive."),
}


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def plural(n, **forms):
    one = n == 1
    return {"n": f"{n:,}", "s": "" if one else "s", "s2": "" if one else "s", "are": "is" if one else "are",
            "have": "has" if one else "have", "They": "It" if one else "They", "their": "its" if one else "their",
            "them": "it" if one else "them", "they": "it" if one else "they", "were": "was" if one else "were",
            "es": "es" if one else "", **forms}


def write_whole(path, obj, prev=False, firm=False):
    path = Path(path)
    if prev:
        try:
            record_file.write_whole(path, obj, prev=True, sync=firm)
            return
        except record_file.Busy:
            pass
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
        this_computer.replace(tmp, path, tries=60 if this_computer.WINDOWS else 25)
    except BaseException:
        for i in range(40 if this_computer.WINDOWS else 1):
            try:
                tmp.unlink()
                break
            except FileNotFoundError:
                break
            except OSError:
                time.sleep(0.05 * (i + 1) if i < 10 else 0.5)
        raise


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def read_back(path, default=None, wait=1.0):
    try:
        got, _ = record_file.read(path, missing=default, wait=wait)
        return got
    except OSError:
        return default


def notes_readable(studio):
    return not any(record_file.cant_read(record_file.look(Path(studio) / name)[0])
                   for name in ("manifest.json", "index.json", "sort-log.json"))


def save_list(mpath, m):
    if record_file.prev_path(mpath).exists():
        write_whole(mpath, m, prev=True)
        write_whole(mpath, m, prev=True)
    else:
        write_whole(mpath, m)


def mirror_name_of(studio, manifest):
    studio = Path(studio)
    session = (manifest or {}).get("session") or (studio.parent.name if studio.name == "_studio" else studio.name)
    return this_computer.safe_name(session, limit=120)


def read_record(studio, places=(), wait=1.0):
    studio = Path(studio)
    path = studio / RECORD
    try:
        rec, how = record_file.read(path, wait=wait)
    except record_file.Busy:
        return None, "busy"
    except record_file.Unreadable:
        rec, how = None, "unreadable"
    except OSError:
        return None, "busy"
    if how == "prev":
        _claim_going(studio, rec)
    if how != "unreadable":
        return rec, how
    manifest = read_json(studio / "manifest.json", {}) or {}
    files = manifest.get("files") or {}
    name = mirror_name_of(studio, manifest)
    tops = [str(p) for p in places if p] + ([str(manifest["second"])] if manifest.get("second") else [])
    try:
        tops += [str(v["path"]) for v in this_computer.volumes() if not v.get("system")]
    except Exception:
        pass
    seen = set()
    for top in tops:
        if top in seen:
            continue
        seen.add(top)
        state, got = record_file.look(Path(top) / MIRROR_RECORDS / name / RECORD, wait=0.2)
        if (state == "ok" and got.get("layout") == LAYOUT_MAIN and got.get("mirror") == name
                and isinstance(got.get("files"), dict) and set(got["files"]) <= set(files)
                and holds_copy(Path(top), got["files"], files, Names())):
            _claim_going(studio, got)
            return got, "mirror"
    return None, "unreadable"


def _claim_going(studio, rec):
    going = read_json(Path(studio) / GOING)
    if not (isinstance(rec, dict) and rec.get("layout") == LAYOUT_MAIN and isinstance(going, dict)):
        return
    rel = going.get("at")
    if not (isinstance(rel, str) and "/" in rel and same_place(str(going.get("place") or ""), str(rec.get("place") or ""))):
        return
    top = rel.split("/")[0]
    if top != MIRROR_RECORDS and not ours(rec, top):
        rec.setdefault("folders", []).append(top)


def save_record(studio, rec, rest=False, firm=False):
    path = Path(studio) / RECORD
    write_whole(path, rec, prev=True, firm=firm or rest)
    if rest:
        write_whole(path, rec, prev=True, firm=True)


def volume_of(path):
    try:
        p = Path(path).expanduser().resolve()
    except OSError:
        p = Path(path).expanduser()
    best = None
    for v in this_computer.volumes():
        try:
            top = Path(v["path"]).resolve()
        except OSError:
            continue
        if p == top or top in p.parents:
            if best is None or len(str(top)) > len(str(Path(best["path"]).resolve())):
                best = v
    return best


def drive_name(path):
    v = volume_of(path)
    if v and not v.get("system"):
        return v.get("shown") or v.get("name") or "that drive"
    return this_computer.drive_words(path) or f"this {this_computer.COMPUTER}"


def same_drive(a, b):
    va, vb = volume_of(a), volume_of(b)
    if va and vb:
        return same_place(va["path"], vb["path"])
    try:
        return os.stat(backup._nearest(a)).st_dev == os.stat(backup._nearest(b)).st_dev
    except (OSError, TypeError):
        return False


def room_on(path):
    v = volume_of(path)
    if v and v.get("free"):
        return int(v["free"])
    return this_computer.free_bytes(backup._nearest(path) or path)


def within(inner, outer):
    try:
        i, o = Path(inner).expanduser().resolve(), Path(outer).expanduser().resolve()
    except OSError:
        return False
    key = lambda p: os.path.normcase(str(p))
    return any(key(q) == key(o) for q in (i, *i.parents))


def running():
    info = read_json(RUNNING)
    if not isinstance(info, dict):
        return None
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(LOCK, "a+", encoding="utf-8") as f:
            got = this_computer.try_lock(f, shared=True)
            if got:
                this_computer.unlock(f)
                return None
            if got is None and not this_computer.still_running(info.get("pid")):
                return None
    except OSError:
        return None
    return info


def reading_card(card):
    info = running()
    if not info or not info.get("card"):
        return False
    try:
        same = Path(info["card"]).resolve() == Path(card).resolve()
    except OSError:
        same = same_place(str(info["card"]), str(card))
    if not same:
        return False
    rec = read_json(Path(info.get("studio") or "") / RECORD)
    if not isinstance(rec, dict):
        return True
    return rec.get("state") == "copying" and rec.get("reading", "card") == "card"


def free_words(gb):
    return f"{gb / 1000:.1f} TB free" if gb >= 1000 else f"{gb:,} GB free"


def in_reader(place):
    import studio_file
    v = volume_of(place)
    if not v or v.get("system") or this_computer.removable(v) is not True:
        return None
    if studio_file.asked(v["path"]) or studio_file.mine(v["path"]):
        return None
    return OUR_WORDS["in_reader"].format(drive=v.get("shown") or v.get("name") or "That drive")


def offered_drives(studio):
    import studio_file
    studio = Path(studio)
    manifest = read_json(studio / "manifest.json", {}) or {}
    try:
        root, _ = locate(studio)
    except SystemExit:
        root = None
    out = []
    for d in studio_file.drives():
        if root is not None and (same_drive(root, d["path"]) or within(root, d["path"])
                                 or this_computer.same_device(root, d["path"]) is True):
            continue
        if manifest.get("source") and within(manifest["source"], d["path"]):
            continue
        row = {"path": d["path"], "name": str(d["name"]), "free": free_words(int(d.get("free_gb") or 0))}
        line = in_reader(d["path"]) if d.get("maybe_card") else None
        if line:
            row.update({"confirm": True, "line": line})
        out.append(row)
    return out


def missed(studio):
    studio = Path(studio)
    if not (studio / MISSED).exists():
        return None
    manifest = read_json(studio / "manifest.json", {}) or {}
    if manifest.get("second"):
        return None
    note = read_json(studio / MISSED, {}) or {}
    if note.get("asked_each_time"):
        return str(note.get("words") or "") or None
    if note.get("there"):
        return str(note.get("words") or "") or None if read_record(studio, wait=0.3)[1] == "missing" else None
    return OUR_WORDS["missed"]


def as_listed(keys):
    on_list = clips.spelled_on_list(set(keys))
    return lambda rel: on_list(rel) or rel


def drive_places(root, studio, keys=()):
    places, listed = {}, as_listed(keys)

    def add(key, rel):
        if key and rel:
            got = places.setdefault(key, [])
            rel = Path(rel).as_posix()
            if rel not in got:
                got.append(rel)

    photos = (read_back(studio / "index.json", {}) or {}).get("photos", [])
    for p in photos:
        add(listed(p.get("original") or p.get("file")), p.get("file"))
    now = {}
    for m in (read_back(studio / "sort-log.json", {}) or {}).get("moves", []):
        if m.get("from") and m.get("to"):
            now[listed(m["from"])] = m["to"]
    for entry in ((_logs(studio) or ({}, {}))[0]).get("renames") or []:
        step = {m.get("from"): m.get("to") for m in entry.get("moves", []) if m.get("from") and m.get("to")}
        for key, at in list(now.items()):
            if at in step:
                now[key] = step[at]
    for key, at in now.items():
        add(key, at)
    if keys:
        beside = {Path(listed(p["original"])).with_suffix("").as_posix(): p["file"]
                  for p in photos if p.get("original") and p.get("file")}
        for key in keys:
            photo = beside.get(Path(key).with_suffix("").as_posix())
            if photo and Path(key).suffix.lower() == ".xmp":
                rel = Path(photo).with_suffix(Path(key).suffix).as_posix()
                got = places.setdefault(key, [])
                if rel in got:
                    got.remove(rel)
                got.insert(0, rel)
    return places


def find_on_drive(key, size, root, studio, places):
    cands = [root / rel for rel in places.get(key, [])]
    cands += [studio / "from-the-card" / key, root / key]
    for c in cands:
        try:
            if c.is_file() and c.stat().st_size == size:
                return c
        except OSError:
            continue
    return None


def there_but_changed(key, root, studio, places):
    cands = [root / rel for rel in places.get(key, [])]
    cands += [studio / "from-the-card" / key, root / key]
    for c in cands:
        try:
            if c.is_file():
                return True
        except OSError:
            continue
    return False


def main_view(root, studio, keys=()):
    root, studio = Path(root), Path(studio)
    return {"root": root, "studio": studio, "prefix": root.name if studio.name == "_studio" else "",
            "places": drive_places(root, studio, keys)}


def on_main(key, entry, view):
    size = entry.get("size")
    root, studio = view["root"], view["studio"]
    cands = [("shoot", rel, root / rel) for rel in view["places"].get(key, [])]
    cands.append(("aside", key, studio / "from-the-card" / Path(*key.split("/"))))
    other, fits, seen = None, [], set()
    for kind, rel, at in cands:
        if str(at) in seen:
            continue
        seen.add(str(at))
        try:
            if at.is_file():
                if at.stat().st_size == size:
                    fits.append((kind, rel, at))
                else:
                    other = other or (kind, rel)
        except OSError:
            continue
    if len(fits) > 1:
        hashes, claimed = view.setdefault("hashes", {}), view.setdefault("claimed", {})
        right = []
        for f in fits:
            try:
                if str(f[2]) not in hashes:
                    hashes[str(f[2])] = backup.sha256_of(f[2])
            except OSError:
                continue
            if hashes[str(f[2])] == entry.get("sha256"):
                right.append(f)
        if right:
            pick = next((f for f in right if claimed.get(str(f[2]), key) == key), right[0])
            claimed[str(pick[2])] = key
            fits = [pick]
    if fits:
        kind, rel, at = fits[0]
        return {"kind": kind, "rel": Path(rel).as_posix(), "src": at, "changed": False}
    if other:
        return {"kind": other[0], "rel": Path(other[1]).as_posix(), "src": None, "changed": True}
    return None


def _logs(studio):
    studio = Path(studio)
    if not any(p.exists() for n in ("rename-log.json", "join-log.json")
               for p in (studio / n, record_file.prev_path(studio / n))):
        return {}, {}
    try:
        import join_shoots
        import rename_shoot
        try:
            root = locate(studio)[0]
        except (OSError, SystemExit):
            root = None
        return (rename_shoot.the_log(studio, root, look_only=True) or {}, join_shoots.the_log(studio, root, look_only=True) or {})
    except (Exception, SystemExit):
        return None


def _log_state(studio):
    return _logs(studio) is not None


def join_in_hand(studio):
    try:
        if not _log_state(studio):
            return False
        import join_shoots
        return join_shoots.half_done(studio) is not None
    except (Exception, SystemExit):
        return False


def _part_way(studio):
    steps = {}

    def add(was, *now):
        got = steps.setdefault(was, [])
        got += [x for x in now if x != was and x not in got]

    for log, rows in zip(_logs(studio) or ({}, {}), ("renames", "joins")):
        for e in (log.get(rows) if isinstance(log, dict) and isinstance(log.get(rows), list) else []):
            if not isinstance(e, dict):
                continue
            moves = [m for m in (e.get("moves") if isinstance(e.get("moves"), list) else [])
                     if isinstance(m, dict) and isinstance(m.get("from"), str) and isinstance(m.get("to"), str)]
            if e.get("finished") and all(m.get("moved") or m.get("gone") for m in moves):
                continue
            for m in moves:
                was, to = Path(m["from"]), Path(m["to"])
                if len(was.parts) < 2 or len(to.parts) < 2:
                    continue
                if isinstance(e.get("staging"), str) and e["staging"]:
                    mid = Path(e["staging"], *to.parts[1:])
                else:
                    mid = Path(to.parts[0], *was.parts[1:])
                add(was.as_posix(), mid.as_posix(), to.as_posix())
    return steps


def not_in_place(root, studio):
    root, studio = Path(root), Path(studio)
    try:
        manifest, _ = record_file.read(studio / "manifest.json")
    except OSError:
        return None
    files = (manifest or {}).get("files")
    if not isinstance(files, dict) or not files:
        return None

    def missing(keys):
        view, steps = main_view(root, studio, list(files)), _part_way(studio)
        out = []
        for key in keys:
            rels = list(view["places"].get(key, []))
            for rel in rels:
                rels += [x for x in steps.get(rel, []) if x not in rels]
            cands = [root / rel for rel in rels] + [studio / "from-the-card" / Path(*key.split("/"))]
            if studio.name == "_studio":
                cands.append(root / Path(*key.split("/")))
            if not any(_is_file_exactly(c) for c in cands):
                out.append(key)
        return out

    gone = missing(files)
    if gone:
        if not _log_state(studio) or not notes_readable(studio):
            return None
        gone = missing(gone)
    return len(gone), len(files)


def _is_file_exactly(path):
    try:
        if not path.is_file():
            return False
        names = os.listdir(path.parent)
    except OSError:
        return False
    return path.name in names or this_computer.name_key(path.name) in {this_computer.name_key(n) for n in names}


HOUR = 3600
TIME_SLACK = 2.0


def _same_time(a, b):
    d = abs(a - b)
    return d <= 14 * HOUR + TIME_SLACK and min(d % HOUR, HOUR - d % HOUR) <= TIME_SLACK


def damaged_files(root, studio, card=None):
    keys = []
    _changed_in_place(root, studio, card, keys)
    return keys


def changed_in_place(root, studio, card=None):
    return _changed_in_place(root, studio, card, [])


def _changed_in_place(root, studio, card, bad):
    root, studio = Path(root), Path(studio)
    try:
        manifest, _ = record_file.read(studio / "manifest.json")
    except OSError:
        return None
    files = (manifest or {}).get("files")
    if not isinstance(files, dict) or not files or not _log_state(studio) or join_in_hand(studio) or not notes_readable(studio):
        return None
    try:
        finished = datetime.fromisoformat(str(manifest.get("finished"))).timestamp()
    except (ValueError, OverflowError, OSError):
        finished = None
    listed = as_listed(files)
    copied = {}
    for m in (read_back(studio / "sort-log.json", {}) or {}).get("moves", []):
        if isinstance(m, dict) and isinstance(m.get("ident"), list) and len(m["ident"]) == 3:
            copied[listed(m.get("from"))] = m["ident"][2] / 1e9
    view, names = main_view(root, studio, list(files)), Names()
    out, unsure = {"saved_again": 0, "damaged": 0}, False
    odd, whole_hours = [], {}

    def on_record(key):
        got = {"sort": copied[key]} if key in copied else {}
        if card is not None:
            try:
                got["card"] = os.stat(Path(card) / Path(*key.split("/"))).st_mtime
            except OSError:
                pass
        return got

    def nobody_saved(mtime, known):
        for source, x in known.items():
            seen = whole_hours.get(source)
            if (any(abs(mtime - x - h * HOUR) <= TIME_SLACK for h in seen) if seen
                    else abs(mtime - x) <= TIME_SLACK or (_same_time(mtime, x) and finished is not None and mtime < finished)):
                return True
        return False

    looked = 0
    for key, entry in files.items():
        cands = [root / rel for rel in view["places"].get(key, [])] + [studio / "from-the-card" / Path(*key.split("/"))]
        if studio.name == "_studio":
            cands.append(root / Path(*key.split("/")))
        at = next((c for c in cands if names.exact(c)), None)
        if at is None:
            continue
        try:
            st = os.stat(at)
        except OSError:
            unsure = True
            continue
        if st.st_size == entry.get("size"):
            if looked < 20:
                looked += 1
                for source, x in on_record(key).items():
                    if _same_time(st.st_mtime, x):
                        whole_hours.setdefault(source, set()).add(round((st.st_mtime - x) / HOUR))
            continue
        odd.append((key, st))
    for key, st in odd:
        if st.st_size == 0 or nobody_saved(st.st_mtime, on_record(key)):
            bad.append(key)
        elif finished is None:
            unsure = True
        elif st.st_mtime >= finished:
            out["saved_again"] += 1
        else:
            bad.append(key)
    out["damaged"] = len(bad)
    if names.failed or (unsure and not out["damaged"]):
        return None
    return out


def mirror_rel(loc, view, mirror_name):
    if loc["kind"] == "aside":
        return f"{MIRROR_RECORDS}/{mirror_name}/from-the-card/{loc['rel']}"
    return (view["prefix"] + "/" if view["prefix"] else "") + loc["rel"]


def fold(name):
    return unicodedata.normalize("NFC", str(name)).casefold()


class Names:

    def __init__(self):
        self.dirs = {}
        self.failed = set()

    def of(self, folder):
        k = str(folder)
        if k not in self.dirs:
            try:
                got = {}
                for n in os.listdir(folder):
                    got.setdefault(fold(n), []).append(n)
                self.dirs[k] = got
            except (FileNotFoundError, NotADirectoryError):
                self.dirs[k] = None
            except OSError:
                self.dirs[k] = None
                self.failed.add(k)
        return self.dirs[k]

    def answering(self, top):
        self.dirs.pop(str(top), None)
        return self.of(top) is not None and not self.failed

    def has(self, path):
        path = Path(path)
        got = (self.of(path.parent) or {}).get(fold(path.name)) or []
        key = this_computer.name_key(path.name)
        return next((n for n in got if n == path.name), None) or next((n for n in got if this_computer.name_key(n) == key), None) \
            or (got[0] if got else None)

    def apart(self, a, b):
        a, b = Path(a), Path(b)
        if a.parent != b.parent or fold(a.name) != fold(b.name):
            return False
        here = (self.of(a.parent) or {}).get(fold(a.name)) or []
        return len(here) > 1 and not this_computer.same_entry(a, b, here)

    def exact(self, path):
        got = self.has(path)
        if got is None:
            return False
        name = Path(path).name
        return got == name or (not this_computer.WINDOWS and unicodedata.normalize("NFC", got) == unicodedata.normalize("NFC", name))

    def moved(self, src, dst):
        src, dst = Path(src), Path(dst)
        a = self.of(src.parent)
        if a is not None:
            left = [n for n in a.pop(fold(src.name), []) if this_computer.name_key(n) != this_computer.name_key(src.name)]
            if left:
                a[fold(src.name)] = left
        b = self.of(dst.parent)
        if b is None:
            self.dirs[str(dst.parent)] = b = {}
        b.setdefault(fold(dst.name), []).append(dst.name)

    def forget(self):
        self.dirs = {}


def proved(path, ident, entry):
    try:
        st = os.stat(path)
    except OSError:
        return False
    if ident and ident[0] and [st.st_ino, st.st_size, st.st_mtime_ns] == list(ident):
        return True
    try:
        return st.st_size == entry.get("size") and backup.sha256_of(path) in hashes_of(entry)
    except OSError:
        return False


def reads_as(path, entry):
    try:
        if os.stat(path).st_size != entry.get("size"):
            return False
        return backup.sha256_of(path) in hashes_of(entry)
    except OSError:
        return None


def sound(r):
    return bool(r) and bool(r.get("ok")) and not r.get("unproved")


def unproved_words(rec, drive):
    bad = sorted(Path(r.get("at") or k).name for k, r in (rec.get("files") or {}).items()
                 if isinstance(r, dict) and r.get("unproved"))
    if not bad:
        return ""
    names = ", ".join(bad[:3]) + (OUR_WORDS["and_more"].format(n=f"{len(bad) - 3:,}") if len(bad) > 3 else "")
    return OUR_WORDS["unproved_made"].format(drive=drive, names=names, **plural(len(bad)))


def same_ident(path, ident):
    try:
        st = os.stat(path)
    except OSError:
        return False
    return bool(ident and ident[0]) and [st.st_ino, st.st_size, st.st_mtime_ns] == list(ident)


def same_hash(path, entry):
    try:
        return os.stat(path).st_size == entry.get("size") and backup.sha256_of(path) in hashes_of(entry)
    except OSError:
        return False


def unlocked(do, src):
    try:
        return do()
    except (this_computer.HeldOpen, FileExistsError):
        raise
    except PermissionError:
        if not this_computer.clear_lock_mark(src):
            raise
    return do()


def place_key(rel):
    return "/".join(fold(x) for x in Path(rel).parts)


def unit_of(rel, prefix):
    parts = Path(rel).parts
    depth = len(Path(prefix).parts) if prefix else 0
    if not parts or parts[0] == MIRROR_RECORDS or len(parts) <= depth + 1:
        return None
    return "/".join(parts[:depth + 1])


def ours(rec, top):
    return fold(top) in {fold(x) for x in rec.get("folders") or []}


PROOF_TRIES = 3


def holds_copy(place, recs, files, names, keys=None, also=()):
    place = Path(place)
    cands = [(k, (recs.get(k) or {}).get("at")) for k in (recs if keys is None else keys)
             if k in files and (recs.get(k) or {}).get("ok") and (recs.get(k) or {}).get("at")]
    cands += [(k, rel) for k, rel in also if k in files and isinstance(rel, str) and rel]
    cands = [c for c in cands if (files[c[0]].get("size") or 0) > 0 and files[c[0]].get("sha256")]
    cands.sort(key=lambda c: (Path(c[1]).parts[0] == MIRROR_RECORDS, files[c[0]]["size"], c[1]))
    tried, seen = 0, set()
    for k, rel in cands:
        if (k, rel) in seen:
            continue
        seen.add((k, rel))
        p = place / Path(*rel.split("/"))
        try:
            if not names.exact(p) or os.stat(p).st_size != files[k]["size"]:
                continue
        except OSError:
            continue
        if same_hash(p, files[k]):
            return True
        tried += 1
        if tried >= PROOF_TRIES:
            break
    return False


def rec_place(rec):
    if not isinstance(rec, dict):
        return None
    if rec.get("place"):
        return Path(rec["place"])
    if not rec.get("to"):
        return None
    return Path(rec["to"]) if rec.get("layout") == LAYOUT_MAIN else Path(rec["to"]).parent


def place_now(rec):
    was = rec_place(rec)
    if was is None:
        return None
    note = rec.get("drive") if isinstance(rec.get("drive"), dict) else None
    try:
        now = today(str(was), note)
        return now if now is not None and now.is_dir() else None
    except OSError:
        return None


def same_copy_place(rec, place):
    was = rec_place(rec)
    if was is None:
        return False
    note = rec.get("drive") if isinstance(rec.get("drive"), dict) else None
    now = drive_note(place)
    if note and note.get("id") and now and now.get("id"):
        return str(note["id"]) == str(now["id"]) and place_key(note.get("rel") or "") == place_key(now.get("rel") or "")
    return same_place(str(was), str(place))


def note_drive(rec, place):
    note = drive_note(place)
    if note and (note.get("id") or not (rec.get("drive") or {}).get("id")):
        rec["drive"] = note


def align(place, mirror_name, view, studio, rec, files, save, was=None):
    place = Path(place)
    names = Names()
    out = {"moved": 0, "problems": [], "gone": 0, "unproved": 0}
    recs = rec.setdefault("files", {})
    rec.setdefault("folders", [])
    unproved = [k for k, r in recs.items() if r.get("unproved") and r.get("at") and k in files]
    for k in unproved:
        recs[k]["ok"] = False
    keys = [k for k, r in recs.items() if r.get("ok") and r.get("at") and k in files]
    was_prefix = rec.get("prefix") or ""
    log_path = Path(studio) / FOLLOW_LOG
    log = read_json(log_path)
    if not isinstance(log, dict) or not isinstance(log.get("runs"), list):
        log = {"runs": []}
    idents = {}
    dirty = False
    log_dirty = False
    changed = set()
    proven = [False]

    def at(k):
        return recs[k]["at"]

    def here(p):
        return same_place(str(p or ""), str(place)) or (was is not None and same_place(str(p or ""), str(was)))

    def dropped():
        out.update({"problems": [OUR_WORDS["follow_dropped_why"]], "gone": 0, "dropped": True, "moved": len(changed)})
        try:
            if changed or dirty:
                save()
            if changed:
                write_whole(log_path, log)
        except OSError:
            pass
        return out

    def not_here():
        out.update({"problems": [OUR_WORDS["follow_not_here_why"]], "gone": 0, "not_here": True, "moved": 0})
        return out

    def prove(only=None, also=()):
        if holds_copy(place, recs, files, names, keys=only, also=also):
            proven[0] = True
            return True
        return False

    def standing():
        n = sum(1 for r in recs.values() if r.get("unproved"))
        out["problems"] = [w for w in out["problems"] if w != OUR_WORDS["follow_unproved"]]
        if n:
            out["only_unproved"] = not out["problems"]
            out["problems"].append(OUR_WORDS["follow_unproved"].format(**plural(n)))

    if not names.answering(place):
        return dropped()
    if not notes_readable(studio):
        out["problems"] = [OUR_WORDS["follow_notes"]]
        return out

    going = read_json(Path(studio) / GOING)
    if isinstance(going, dict) and here(going.get("place")):
        k, rel = going.get("key"), going.get("at")
        if (k in files and isinstance(rel, str) and rel and not (recs.get(k) or {}).get("ok")
                and (Path(rel).parts[0] == MIRROR_RECORDS or ours(rec, Path(rel).parts[0]))
                and not any(r.get("ok") and r.get("at") and place_key(r["at"]) == place_key(rel) for r in recs.values())
                and names.exact(place / rel) and same_hash(place / rel, files[k])):
            recs[k] = {"ok": True, "from": "there", "note": "found where a copy that was cut off had left it", "at": rel}
            dirty = True
            proven[0] = True
    keys = [k for k, r in recs.items() if r.get("ok") and r.get("at") and k in files]

    cut = [r for r in log["runs"] if isinstance(r, dict) and not r.get("finished") and here(r.get("place"))]
    if cut and keys:
        also = []
        for r in cut:
            for m in (r.get("moves") if isinstance(r.get("moves"), list) else []):
                if isinstance(m, dict) and m.get("key") in recs:
                    also += [(m["key"], m.get(x)) for x in ("to", "via", "from")]
            for f in (r.get("folders") if isinstance(r.get("folders"), list) else []):
                if isinstance(f, dict) and f.get("from") and f.get("to"):
                    also += [(k, f["to"] + at(k)[len(f["from"]):]) for k in keys
                             if at(k) == f["from"] or at(k).startswith(f["from"] + "/")]
        if not prove(also=also):
            return dropped() if not names.answering(place) else not_here()

    for run in log["runs"]:
        if run.get("finished") or not here(run.get("place")):
            continue
        for f in run.get("folders", []):
            if names.exact(place / f["to"]) and not names.exact(place / f["from"]):
                if not ours(rec, Path(f["to"]).parts[0]):
                    rec["folders"].append(Path(f["to"]).parts[0])
                for k in keys + unproved:
                    if at(k) == f["from"] or at(k).startswith(f["from"] + "/"):
                        recs[k]["at"] = f["to"] + at(k)[len(f["from"]):]
                        dirty = True
        moves = [m for m in (run.get("moves") if isinstance(run.get("moves"), list) else [])
                 if isinstance(m, dict) and (m.get("key") in keys or m.get("key") in unproved)]
        claimed, found = {}, {}
        for by_hash in (False, True):
            for m in moves:
                k = m["key"]
                if k in found:
                    continue
                if m.get("ident"):
                    idents[k] = m["ident"]
                for step in (m.get("to"), m.get("via"), at(k), m.get("from")):
                    if not step or place_key(step) in claimed or not names.exact(place / step):
                        continue
                    if same_hash(place / step, files[k]) if by_hash else same_ident(place / step, m.get("ident")):
                        found[k] = step
                        claimed[place_key(step)] = k
                        break
        for k, step in found.items():
            if at(k) != step:
                recs[k]["at"] = step
                dirty = True
        for m in moves:
            step = found.get(m["key"])
            for other in (m.get("from"), m.get("via"), m.get("to")):
                if step and other and place_key(other) != place_key(step) and names.exact(place / other):
                    try:
                        if this_computer.drop_old_name(place / other, place / step):
                            names.forget()
                    except OSError:
                        pass
        run["finished"] = datetime.now().isoformat(timespec="seconds") + " (cut off; picked up by a later run)"
        log_dirty = True

    for k in unproved:
        p, r = place / at(k), recs[k]
        if not names.exact(p):
            continue
        ident = backup.identity(p)
        if r.get("left") is not None and r["left"] == ident:
            continue
        got = reads_as(p, files[k])
        if got:
            for x in ("unproved", "left", "note"):
                r.pop(x, None)
            r["ok"] = True
            keys.append(k)
            proven[0] = dirty = True
        elif got is False:
            r["left"] = ident
            dirty = True

    lost = set()
    by_place = {}
    for k in keys:
        by_place.setdefault(place_key(at(k)), []).append(k)
    for ks in by_place.values():
        if len(ks) < 2:
            continue
        holder = next((k for k in ks if same_hash(place / at(k), files[k])), None)
        for k in ks:
            if k != holder:
                lost.add(k)
    if lost:
        taken = {place_key(at(k)) for k in keys if k not in lost}
        for k in sorted(lost):
            loc = on_main(k, files[k], view)
            to = mirror_rel(loc, view, mirror_name) if loc is not None else None
            if to and place_key(to) not in taken and names.exact(place / to) and same_hash(place / to, files[k]):
                recs[k]["at"] = to
                taken.add(place_key(to))
                lost.discard(k)
                dirty = True
    if dirty:
        save()
        dirty = False

    want = {}
    for k in keys:
        if k in lost:
            continue
        loc = on_main(k, files[k], view)
        if loc is not None:
            want[k] = mirror_rel(loc, view, mirror_name)
    taken = {place_key(at(k)) for k in keys if k not in lost}
    for k in unproved:
        if recs[k].get("unproved") and place_key(at(k)) not in taken and names.exact(place / at(k)):
            taken.add(place_key(at(k)))
            loc = on_main(k, files[k], view)
            if loc is not None:
                want[k] = mirror_rel(loc, view, mirror_name)
    diffs = [k for k in want if at(k) != want[k]]
    if not names.answering(place):
        return dropped()
    if lost:
        out["gone"] += len(lost)
    if diffs and not proven[0] and not prove():
        return dropped() if not names.answering(place) else not_here()
    if not diffs:
        if rec.get("prefix") != view["prefix"] and not lost:
            rec["prefix"] = view["prefix"]
            save()
        if log_dirty:
            write_whole(log_path, log)
        if lost:
            out["problems"].append(OUR_WORDS["follow_gone"].format(**plural(len(lost))))
        standing()
        return out

    run = {"place": str(place), "started": datetime.now().isoformat(timespec="seconds"), "folders": [], "moves": []}
    log["runs"].append(run)
    for old in log["runs"][:-FOLLOW_KEPT]:
        if isinstance(old.get("moves"), list):
            old["moves"] = len(old["moves"])
    place_dev = os.stat(place).st_dev

    def stop(words, **count):
        if words not in out["problems"]:
            out["problems"].append(words)
        for name, n in count.items():
            out[name] += n

    def theirs(top):
        holder = names.has(place / top)
        if holder is None:
            return False
        if not ours(rec, top):
            return True
        mine = {this_computer.name_key(x) for x in rec["folders"]}
        return this_computer.name_key(holder) not in mine and any(names.apart(place / holder, place / x) for x in rec["folders"])

    under = {}
    for k in keys:
        if k in lost:
            continue
        u = unit_of(at(k), was_prefix)
        if u:
            under.setdefault(u, []).append(k)
    steps = []
    for u, ks in sorted(under.items()):
        to = {unit_of(want[k], view["prefix"]) if k in want else None for k in ks}
        if len(to) != 1:
            continue
        v = to.pop()
        if not v or v == u or not names.exact(place / u):
            continue
        if names.apart(place / u, place / v):
            stop(OUR_WORDS["follow_folder"].format(folder=Path(v).name))
            continue
        holder = names.has(place / v)
        twin = holder is not None and Path(u).parent == Path(v).parent and fold(Path(u).name) == fold(Path(v).name)
        if holder is not None and not twin:
            continue
        top = Path(v).parts[0]
        if len(Path(v).parts) > 1 and theirs(top):
            continue
        if not prove(only=ks):
            continue
        steps.append({"from": u, "to": v})
    if out["problems"]:
        log["runs"].remove(run)
        if log_dirty:
            write_whole(log_path, log)
        return out
    if steps:
        run["folders"] = steps
        write_whole(log_path, log)
        for f in steps:
            src, dst = place / f["from"], place / f["to"]
            top = Path(f["to"]).parts[0]
            if not ours(rec, top):
                rec["folders"].append(top)
                save()
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if os.stat(src).st_dev != place_dev or os.stat(dst.parent).st_dev != place_dev:
                    stop(OUR_WORDS["follow_cant"])
                    continue
                names.forget()
                holder = names.has(dst)
                if holder is not None and (names.apart(src, dst) or not (src.parent == dst.parent and fold(src.name) == fold(dst.name))):
                    continue
                this_computer.rename(src, dst)
            except OSError:
                stop(OUR_WORDS["follow_cant"])
                continue
            f["moved"] = True
            for k in under[f["from"]]:
                recs[k]["at"] = f["to"] + at(k)[len(f["from"]):]
                changed.add(k)
            for r in recs.values():
                if r.get("unproved") and str(r.get("at") or "").startswith(f["from"] + "/"):
                    r["at"] = f["to"] + r["at"][len(f["from"]):]
            names.forget()
            write_whole(log_path, log)
            save()
        if out["problems"]:
            if not names.answering(place):
                return dropped()
            run["problems"] = list(out["problems"])
            out["moved"] = len(changed)
            write_whole(log_path, log)
            return out

    names.forget()
    moves, taken_to = [], {}
    sources = {}
    for k in sorted(k for k in want if at(k) != want[k]):
        src, dst = place / at(k), place / want[k]
        if not names.exact(src):
            if names.exact(dst) and proved(dst, idents.get(k), files[k]):
                recs[k]["at"] = want[k]
                continue
            out["gone"] += 1
            continue
        key_to = "/".join(fold(x) for x in Path(want[k]).parts)
        if key_to in taken_to:
            stop(OUR_WORDS["follow_in_way"])
            continue
        taken_to[key_to] = k
        top = Path(want[k]).parts[0]
        if top != MIRROR_RECORDS and len(Path(want[k]).parts) > 1 and theirs(top):
            stop(OUR_WORDS["follow_folder"].format(folder=top))
            continue
        sources["/".join(fold(x) for x in Path(at(k)).parts)] = k
        moves.append({"key": k, "from": at(k), "to": want[k]})
    for m in moves:
        dst = place / m["to"]
        if names.apart(place / m["from"], dst):
            stop(OUR_WORDS["follow_in_way"])
        if names.has(dst) is not None and "/".join(fold(x) for x in Path(m["to"]).parts) not in sources \
                and not this_computer.same_file_twice(place / m["from"], dst):
            stop(OUR_WORDS["follow_in_way"])
    if not names.answering(place):
        return dropped()
    if out["problems"]:
        run["problems"] = list(out["problems"])
        out["moved"] = len(changed)
        if not changed and not run["folders"]:
            log["runs"].remove(run)
            if log_dirty:
                write_whole(log_path, log)
        else:
            write_whole(log_path, log)
            save()
        return out
    for m in moves:
        try:
            st = os.stat(place / m["from"])
            m["ident"] = [st.st_ino, st.st_size, st.st_mtime_ns]
        except OSError:
            m["ident"] = None
    run["moves"] = moves
    write_whole(log_path, log)

    def one(m, dst_rel):
        nonlocal dirty
        k = m["key"]
        src, dst = place / at(k), place / dst_rel
        twin = src.parent == dst.parent and fold(src.name) == fold(dst.name) and not names.apart(src, dst)
        if twin and os.path.lexists(dst) and not os.path.samefile(src, dst) and not this_computer.same_entry(src, dst):
            return None
        linked = not twin and this_computer.same_file_twice(src, dst)
        if names.has(dst) is not None and not twin and not linked:
            return None
        top = Path(dst_rel).parts[0]
        if top != MIRROR_RECORDS and len(Path(dst_rel).parts) > 1 and not ours(rec, top):
            rec["folders"].append(top)
            save()
        dst.parent.mkdir(parents=True, exist_ok=True)
        if os.stat(src).st_dev != os.stat(dst.parent).st_dev:
            raise OSError("the place it should go is on another drive")
        if twin:
            unlocked(lambda: this_computer.rename(src, dst), src)
        elif linked:
            if not unlocked(lambda: this_computer.drop_old_name(src, dst), src):
                return None
        elif not unlocked(lambda: this_computer.rename_new(src, dst), src):
            return None
        names.moved(src, dst)
        recs[k]["at"] = dst_rel
        if not proved(dst, m.get("ident"), files[k]):
            if not names.answering(place):
                raise OSError("the drive stopped answering")
            got = reads_as(dst, files[k])
            if got:
                return True
            recs[k].update({"ok": False, "unproved": True, "note": "could not be proved the same after it was renamed"})
            recs[k]["left"] = backup.identity(dst) if got is False else None
            dirty = True
            stop(OUR_WORDS["follow_unproved"], unproved=1)
            return False
        return True

    waiting, turns = list(moves), 0
    try:
        while waiting:
            m = waiting.pop(0)
            got = one(m, m["to"])
            if got is None:
                waiting.append(m)
                turns += 1
                if turns > len(waiting):
                    m = next((x for x in waiting if not x.get("via")), None)
                    if m is None:
                        stop(OUR_WORDS["follow_in_way"])
                        break
                    waiting.remove(m)
                    src = place / at(m["key"])
                    n, via = 0, None
                    while via is None or names.has(place / via) is not None:
                        n += 1
                        via = f".{src.name}.{n}{MOVING}"
                        if len(via.encode("utf-8")) > 250:
                            via = f".{backup.short_scratch(src).stem}.{n}{MOVING}"
                        via = (Path(at(m["key"])).parent / via).as_posix()
                    m["via"] = via
                    write_whole(log_path, log)
                    if one(m, via) is None:
                        stop(OUR_WORDS["follow_in_way"])
                        break
                    waiting.append(m)
                    turns = 0
                continue
            turns = 0
            if got and m["to"] == at(m["key"]):
                m["moved"] = True
                changed.add(m["key"])
                if len(changed) % 200 == 0:
                    write_whole(log_path, log)
                    save()
    except OSError:
        stop(OUR_WORDS["follow_cant"])
    if not names.answering(place):
        return dropped()
    out["moved"] = len(changed)
    if out["gone"]:
        out["problems"].append(OUR_WORDS["follow_gone"].format(**plural(out["gone"])))
    standing()

    left = set()
    for was_at in [m["from"] for m in moves] + [f["from"] + "/x" for f in steps if f.get("moved")]:
        for parent in Path(was_at).parents:
            if parent.as_posix() not in (".", "") and parent.parts[0] != MIRROR_RECORDS and ours(rec, parent.parts[0]):
                left.add(parent.as_posix())
    import settle
    aside = place / MIRROR_RECORDS / mirror_name / "set-aside"
    for rel in sorted(left, key=lambda r: -len(Path(r).parts)):
        d = place / rel
        try:
            entries = list(d.iterdir())
            if any(not (x.is_file() and this_computer.housekeeping_file(x.name)) for x in entries):
                continue
            for x in entries:
                (aside / rel).mkdir(parents=True, exist_ok=True)
                this_computer.rename_new(x, aside / rel / x.name)
            settle.rmdir_any_spelling(d)
        except OSError:
            continue
    names.forget()
    listed = names.of(place)
    if listed is None or names.failed:
        return dropped()
    rec["folders"] = [t for t in rec["folders"] if fold(t) in listed]
    if not out["problems"] or out.get("only_unproved"):
        rec["prefix"] = view["prefix"]
        run["finished"] = datetime.now().isoformat(timespec="seconds")
    else:
        run["problems"] = list(out["problems"])
    run["done"] = out["moved"]
    save()
    write_whole(log_path, log)
    return out


def rebuild_report(studio):
    for script in ("first_look.py", "report_page.py"):
        try:
            subprocess.run([sys.executable, str(HERE / script), str(studio)], capture_output=True, timeout=600,
                           **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))
        except (OSError, subprocess.SubprocessError):
            pass


def keep_mirror_record(place, mirror_name, rec):
    try:
        d = Path(place) / MIRROR_RECORDS / mirror_name
        if d.is_dir():
            write_whole(d / RECORD, rec)
    except OSError:
        pass


def _held_lock():
    HOME.mkdir(parents=True, exist_ok=True)
    lock = open(LOCK, "a+", encoding="utf-8")
    got = this_computer.try_lock(lock)
    for _ in range(10):
        if got is not False:
            break
        time.sleep(0.1)
        got = this_computer.try_lock(lock)
    if got is False:
        lock.close()
        return None
    return lock, got


def follow(arg):
    try:
        return _follow(arg)
    except (Exception, SystemExit) as e:
        return {"state": "problem", "moved": 0, "words": "", "error": e.__class__.__name__}


def _follow(arg):
    root, studio = locate(arg)
    rec, how = read_record(studio)
    if how in ("unreadable", "busy"):
        return {"state": "problem", "moved": 0, "words": OUR_WORDS["record_unreadable"]}
    if not isinstance(rec, dict) or not any(r.get("ok") for r in (rec.get("files") or {}).values()):
        return {"state": "none", "moved": 0, "words": ""}
    if rec.get("layout") != LAYOUT_MAIN:
        return {"state": "card", "moved": 0, "words": ""}
    manifest = read_json(studio / "manifest.json", {}) or {}
    files = manifest.get("files") or {}
    name = str(rec.get("to_name") or "your second drive")
    photos = drive_name(root)
    was = dict(rec.get("follow") or {})

    def note(state, line="", **more):
        rec["follow"] = dict({"state": state, "when": datetime.now().isoformat(timespec="seconds"), "line": line}, **more)
        save_record(studio, rec, rest=True)
        behind = lambda f: (f.get("state"), f.get("line")) if f.get("state") in ("waiting", "problem") else None
        if behind(was) != behind(rec["follow"]) and (studio / "report.html").is_file():
            rebuild_report(studio)

    held = _held_lock()
    if held is None:
        info = running() or {}
        try:
            own = (bool(info.get("studio")) and Path(info["studio"]).resolve() == Path(studio).resolve()
                   and bool(this_computer.still_running(info.get("pid"))))
        except OSError:
            own = False
        if own or rec.get("state") == "copying":
            return {"state": "busy", "moved": 0, "words": OUR_WORDS["follow_busy"]}
        line = OUR_WORDS["follow_later"].format(drive=name)
        try:
            had = read_json(studio / LATER, {}) or {}
            if (had.get("state"), had.get("line")) != ("waiting", line):
                write_whole(studio / LATER, {"state": "waiting", "line": line, "when": datetime.now().isoformat(timespec="seconds")})
                if was.get("state") not in ("waiting", "problem") and (studio / "report.html").is_file():
                    rebuild_report(studio)
        except OSError:
            pass
        return {"state": "waiting", "moved": 0, "words": line}
    lock, got = held
    try:
        fresh, how = read_record(studio)
        if how in ("unreadable", "busy"):
            return {"state": "problem", "moved": 0, "words": OUR_WORDS["record_unreadable"]}
        if isinstance(fresh, dict) and fresh.get("layout") == LAYOUT_MAIN:
            rec.clear()
            rec.update(fresh)
            was = dict(rec.get("follow") or {})
        later = read_json(studio / LATER, {}) or {}
        if later.get("state") == "waiting":
            write_whole(studio / LATER, {"state": "", "when": datetime.now().isoformat(timespec="seconds")})
            if was.get("state") not in ("waiting", "problem"):
                was = {"state": "waiting", "line": str(later.get("line") or "")}
        mirror_name = rec.get("mirror") or this_computer.safe_name(manifest.get("session") or studio.name, limit=120)

        place = place_now(rec)
        if place is None:
            line = OUR_WORDS["follow_waiting"].format(drive=name)
            if (was.get("state"), was.get("line")) != ("waiting", line):
                note("waiting", line)
            return {"state": "waiting", "moved": 0, "words": line}
        view = main_view(root, studio, files)
        saved = []
        try:
            got_ = align(place, mirror_name, view, studio, rec, files, lambda: (saved.append(1), save_record(studio, rec)),
                         was=rec_place(rec))
        except OSError:
            got_ = {"moved": 0, "problems": [OUR_WORDS["follow_cant"]]}
        if got_.get("dropped") or got_.get("not_here"):
            line = OUR_WORDS["follow_dropped" if got_.get("dropped") else "follow_not_here"].format(drive=name)
            if got_["moved"] or saved or (was.get("state"), was.get("line")) != ("waiting", line):
                note("waiting", line, moved=got_["moved"])
            return {"state": "waiting", "moved": got_["moved"], "words": line}
        mend = how != "ok"
        if not (rec.get("drive") or {}).get("id"):
            learned = drive_note(place)
            if learned and learned.get("id") and holds_copy(place, rec.get("files") or {}, files, Names()):
                rec["drive"] = learned
                mend = True
        if got_.get("only_unproved"):
            line = unproved_words(rec, name)
            if got_["moved"] or saved or mend or (was.get("state"), was.get("line")) != ("problem", line):
                note("problem", line, moved=got_["moved"], only="unproved")
                keep_mirror_record(place, mirror_name, rec)
            return {"state": "problem", "moved": got_["moved"], "words": line}
        if got_["problems"]:
            line = OUR_WORDS["follow_problem"].format(drive=name, photos=photos, why=" ".join(got_["problems"]))
            if got_["moved"] or saved or mend or (was.get("state"), was.get("line")) != ("problem", line):
                note("problem", line, moved=got_["moved"])
                keep_mirror_record(place, mirror_name, rec)
            return {"state": "problem", "moved": got_["moved"], "words": line}
        if not got_["moved"] and not saved and was.get("state") not in ("waiting", "problem"):
            if mend:
                save_record(studio, rec, rest=True)
                keep_mirror_record(place, mirror_name, rec)
            return {"state": "same", "moved": 0, "words": ""}
        line = OUR_WORDS["follow_done"].format(drive=name, photos=photos)
        note("done", line, moved=got_["moved"])
        keep_mirror_record(place, mirror_name, rec)
        return {"state": "followed" if got_["moved"] or saved else "same", "moved": got_["moved"], "words": line}
    finally:
        if got:
            this_computer.unlock(lock)
        lock.close()


def behind_how(studio, rec):
    f = rec.get("follow") or {}
    if f.get("state") in ("waiting", "problem"):
        return f["state"]
    if (read_json(Path(studio) / LATER, {}) or {}).get("state") == "waiting":
        return "waiting"
    log = read_json(Path(studio) / FOLLOW_LOG)
    place = str(rec.get("place") or "")
    now = []
    for run in (log.get("runs") if isinstance(log, dict) and isinstance(log.get("runs"), list) else []):
        if isinstance(run, dict) and not run.get("finished") and "done" not in run and not run.get("problems"):
            at = str(run.get("place") or "")
            if same_place(at, place):
                return "cut"
            if not now:
                now.append(place_now(rec))
            if now[0] is not None and same_place(at, str(now[0])):
                return "cut"
    return ""


def unread(rec):
    return any(isinstance(r, dict) and r.get("unproved") and "left" not in r for r in (rec.get("files") or {}).values())


def learn_drive(studio, rec):
    if (rec.get("drive") or {}).get("id") or rec.get("state") == "copying" or place_now(rec) is None:
        return
    if not (drive_note(place_now(rec)) or {}).get("id"):
        return
    held = _held_lock()
    if held is None:
        return
    lock, got = held
    try:
        rec, how = read_record(studio, wait=0.3)
        if how != "ok" or (rec.get("drive") or {}).get("id"):
            return
        place = place_now(rec)
        files = (read_json(Path(studio) / "manifest.json", {}) or {}).get("files") or {}
        if place is not None and holds_copy(place, rec.get("files") or {}, files, Names()):
            note_drive(rec, place)
            save_record(studio, rec, rest=True)
    finally:
        if got:
            this_computer.unlock(lock)
        lock.close()


def follow_all():
    n = 0
    try:
        sessions = [cards.folder_today(s) for entry in (cards.load().get("cards") or {}).values()
                    for s in (entry.get("sessions") or []) if isinstance(s, dict) and s.get("folder")]
    except (Exception, SystemExit):
        return 0
    for folder in dict.fromkeys(x for x in sessions if x):
        try:
            _, studio = locate(folder)
            rec, how = read_record(studio, wait=0.3)
            if not isinstance(rec, dict) or rec.get("layout") != LAYOUT_MAIN:
                continue
            if not behind_how(studio, rec) and how == "ok" and not unread(rec):
                learn_drive(studio, rec)
                continue
            if place_now(rec) is None:
                continue
            if follow(studio).get("state") in ("followed", "same"):
                n += 1
        except (Exception, SystemExit):
            continue
    return n


def rec_ok(studio, second, key, entry):
    try:
        return (second / Path(*key.split("/"))).stat().st_size == entry.get("size")
    except OSError:
        return False


def gate(studio):
    import settle
    why = settle.gates(studio)
    if why and "rename" in why:
        rows = settle.standing(studio)
        if rows and all(isinstance(x, dict) and x.get("unreadable") for x in rows):
            raise record_file.Unreadable(Path(studio) / "rename-log.json")
    return why


def stands(studio):
    try:
        import rename_shoot
        rows = rename_shoot.standing(studio)
        if not rows or any(x.get("unreadable") for x in rows) or join_in_hand(studio) or not _log_state(studio):
            return ""
        return OUR_WORDS["rename_stands"].format(**plural(len(rows)))
    except (Exception, SystemExit):
        return ""


class Refused(Exception):
    def __init__(self, state, words):
        super().__init__(words)
        self.state, self.words = state, words


def whole(manifest):
    files = manifest.get("files") or {}
    if manifest.get("sample"):
        return "sample"
    if manifest.get("problems"):
        return "problems"
    if not files or not manifest.get("finished") or not all((v.get("dest") or {}).get("ok") for v in files.values()):
        return "unfinished"
    return None


def has_second(manifest, studio=None):
    files = manifest.get("files") or {}
    if manifest.get("second") and files and all((v.get("second") or {}).get("ok") for v in files.values()):
        if studio is not None and trouble(look_at(studio, read_record(studio, wait=0.3)[0], manifest)):
            return None
        return manifest["second"]
    return None


QUICK_SECONDS = 60.0
FULL_SECONDS = 15.0
_TOPS, _FULL = {}, {}


def drive_in(path, note=None):
    if isinstance(note, dict) and note.get("id"):
        top = this_computer.drive_there(note, strict=True)
    else:
        v = volume_of(path)
        top = v["path"] if v and not v.get("system") else None
    return bool(top) and this_computer.listing(top) is not None


def cut_places(studio, rec, place):
    moves, folders = {}, []
    log = read_json(Path(studio) / FOLLOW_LOG)
    for run in (log.get("runs") if isinstance(log, dict) and isinstance(log.get("runs"), list) else []):
        if not isinstance(run, dict) or run.get("finished"):
            continue
        folders += [(f["from"], f["to"]) for f in (run.get("folders") if isinstance(run.get("folders"), list) else [])
                    if isinstance(f, dict) and f.get("from") and f.get("to")]
        for m in (run.get("moves") if isinstance(run.get("moves"), list) else []):
            if isinstance(m, dict) and m.get("key"):
                moves.setdefault(m["key"], []).extend(x for x in (m.get("via"), m.get("to")) if x)
    return lambda k, rel: moves.get(k, []) + [to + rel[len(was):] for was, to in folders if rel.startswith(was + "/")]


def follow_open(studio):
    log = read_json(Path(studio) / FOLLOW_LOG)
    runs = log.get("runs") if isinstance(log, dict) else None
    return any(isinstance(r, dict) and not r.get("finished") for r in (runs if isinstance(runs, list) else []))


def top_names(folder, changed=None):
    kept = _TOPS.get(str(folder))
    old = QUICK_SECONDS if changed is None else 5
    if kept is None or time.monotonic() - kept[0] > old or (changed is not None and kept[2] - changed <= 3):
        now, got = (time.monotonic(), time.time()), this_computer.listing(folder)
        kept = _TOPS[str(folder)] = (now[0], None if got is None else {fold(n) for n in got}, now[1])
    return kept[1]


def stand_in(rec):
    note, was = rec.get("drive"), rec_place(rec)
    if was is None or not isinstance(note, dict) or not note.get("id") or not note.get("name"):
        return None
    import studio_file
    for v in this_computer.volumes():
        if v.get("system") or v.get("name") != note["name"]:
            continue
        vid = this_computer.drive_id(v["path"])
        if not vid or str(vid) == str(note["id"]) or studio_file.card_for_place(v["path"]) is not None:
            continue
        there = Path(v["path"]).joinpath(*[x for x in str(note.get("rel") or "").split("/") if x])
        own = (there / MIRROR_RECORDS / str(rec.get("mirror") or "") if rec.get("layout") == LAYOUT_MAIN
               else there / Path(str(rec.get("to") or "")).name)
        if top_names(v["path"]) is not None and not os.path.lexists(own):
            return there
    return None


def nowhere(view, key):
    for at in [view["root"] / rel for rel in view["places"].get(key, [])] + [view["studio"] / "from-the-card" / Path(*key.split("/"))]:
        try:
            os.lstat(at)
            return False
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return False
    return True


def on_neither(studio, keys, files):
    if not keys:
        return []
    try:
        root, studio = locate(studio)
        if (not Path(root).is_dir() or record_file.look(Path(studio) / "index.json")[0] != "ok" or not notes_readable(studio)
                or not _log_state(studio) or join_in_hand(studio)):
            return []
        view = main_view(root, studio, list(files))
        return sorted(k for k in keys if nowhere(view, k))
    except (Exception, SystemExit):
        return []


def look_at(studio, rec, manifest, quick=False):
    had, files = manifest.get("second"), manifest.get("files") or {}
    out = {"where": "out", "total": len(files), "gone": [], "resized": [], "unproved": [], "all": False, "place": None, "rec": None,
           "nowhere": [], "other": None}
    try:
        main = manifest.get("second_layout") == LAYOUT_MAIN
        if not (isinstance(rec, dict) and rec.get("files") and same_place(str(Path(rec.get("to") or "")), str(Path(had)))):
            if main:
                return out
            rec = {"to": str(had), "to_name": drive_name(had), "state": "done", "finished": manifest.get("finished"),
                   "total": len(files), "files": {k: {"ok": True, "from": "card"} for k in files}}
        recs = rec["files"]
        out["rec"] = rec
        out["unproved"] = sorted(k for k, r in recs.items() if k in files and not sound(r))
        note, was = rec.get("drive"), rec_place(rec)
        place = place_now(rec)
        second = None if place is None else place if main else place / Path(rec["to"]).name
        if place is None:
            here = drive_in(was, note)
            other = None if here else stand_in(rec)
            if here or other is not None:
                out.update({"where": "in", "all": True, "other": other, "gone": sorted(k for k in files if sound(recs.get(k)))})
            return out
        out["place"] = place
        if quick:
            there = top_names(place)
            if there is None:
                return out
            tops = [str(f) for f in rec.get("folders") or []] or [MIRROR_RECORDS] if main else [Path(rec["to"]).name]
            if not all(fold(t) in there for t in tops):
                try:
                    changed = os.stat(Path(studio) / RECORD).st_mtime
                except OSError:
                    changed = time.time()
                there = top_names(place, changed)
                if there is None:
                    return out
            here = [t for t in tops if fold(t) in there]
            if len(here) == len(tops) or not here and not follow_open(studio):
                out.update({"where": "in", "all": not here})
                return out

        dirs = {}

        def size_at(rel):
            p = second / Path(*rel.split("/"))
            d = str(p.parent)
            if d not in dirs:
                try:
                    with os.scandir(d) as it:
                        got = {}
                        for e in it:
                            got.setdefault(fold(e.name), e)
                            got[e.name] = e
                        dirs[d] = got
                except (FileNotFoundError, NotADirectoryError):
                    dirs[d] = {}
            e = dirs[d].get(p.name) or dirs[d].get(fold(p.name))
            if e is None or not e.is_file():
                return None
            return os.stat(e.path).st_size if this_computer.WINDOWS else e.stat().st_size

        away = []
        for k in files:
            r = recs.get(k)
            if not sound(r) or (main and not r.get("at")):
                continue
            n = size_at(r["at"] if main else k)
            if n is None:
                away.append(k)
            elif n != files[k].get("size"):
                out["resized"].append(k)
        if away and main:
            also = cut_places(studio, rec, place)
            dirs.clear()
            away = [k for k in away if all(size_at(x) != files[k].get("size") for x in [recs[k]["at"], *also(k, recs[k]["at"])])]
        if this_computer.listing(place) is None:
            out["resized"] = []
            return out
        out.update({"where": "in", "gone": sorted(away)})
        out["resized"].sort()
        shown = [k for k in files if sound(recs.get(k)) and not (main and str(recs[k].get("at") or "").startswith(MIRROR_RECORDS + "/"))]
        out["all"] = bool(shown or away) and set(shown or away) <= set(away)
        if not out["all"]:
            out["nowhere"] = on_neither(studio, out["gone"], files)
        return out
    except (Exception, SystemExit):
        return dict(out, where="out", gone=[], resized=[], all=False, nowhere=[], other=None)


def trouble(look):
    return bool(look["unproved"] or (look["where"] == "in" and (look["all"] or missing_there(look) or look["resized"])))


def missing_there(look):
    return sorted(set(look["gone"]) - set(look["nowhere"]))


def lost_words(look, drive):
    total = f"{look['total']:,}"
    if look["where"] == "in" and look["all"]:
        known = look["other"] is None and ((look["rec"] or {}).get("drive") or {}).get("id")
        return OUR_WORDS["lost_all" if known else "lost_other"].format(drive=drive)
    parts = []
    if look["where"] == "in" and missing_there(look):
        parts.append(OUR_WORDS["lost_some"].format(drive=drive, total=total, **plural(len(missing_there(look)))))
    if look["where"] == "in" and look["resized"]:
        parts.append(OUR_WORDS["resized"].format(drive=drive, **plural(len(look["resized"]))))
    if look["unproved"]:
        parts.append(unproved_words(look["rec"], drive))
    return " ".join(p for p in parts if p)


def look_kept(studio, rec, manifest, quick):
    if quick:
        return look_at(studio, rec, manifest, quick=True)
    key = [str(studio)]
    for name in (RECORD, "manifest.json"):
        try:
            st = os.stat(Path(studio) / name)
            key += [st.st_mtime_ns, st.st_size]
        except OSError:
            key.append(None)
    key = tuple(key)
    kept = _FULL.get(key)
    if kept is None or time.monotonic() - kept[0] > FULL_SECONDS:
        if len(_FULL) > 50:
            _FULL.clear()
        kept = _FULL[key] = (time.monotonic(), look_at(studio, rec, manifest))
    return kept[1]


def holds_nothing(folder):
    failed = []
    for _, _, names in os.walk(folder, onerror=failed.append):
        if any(not this_computer.housekeeping_file(n) for n in names):
            return False
    return not failed


def forget_made(studio):
    mpath = Path(studio) / "manifest.json"
    m, how = record_file.read(mpath)
    if how != "ok" or not isinstance(m.get("files"), dict):
        raise OSError("the backup's list of files can't be read")
    if not m.get("second"):
        return
    for name in ("second", "second_layout", "second_made"):
        m.pop(name, None)
    for e in m["files"].values():
        e.pop("second", None)
    save_list(mpath, m)


def hashes_of(entry):
    return {h for h in (entry.get("sha256"), entry.get("card_sha256")) if h}


def list_lost(arg):
    p = Path(arg).expanduser()
    try:
        return any(record_file.prev_path(x / "manifest.json").exists() for x in (p, p / "_studio", p.parent / ".studio" / p.name))
    except OSError:
        return False


def preflight(arg, to, replace_lost=False, asked=False):
    import studio_file
    full = studio_file.own_disk_full()
    if full:
        raise Refused("disk_full", full)
    try:
        root, studio = locate(arg)
    except SystemExit:
        why = "notes_unreadable" if list_lost(arg) else "no_records"
        raise Refused(why, OUR_WORDS[why])
    manifest = read_json(studio / "manifest.json")
    if not isinstance(manifest, dict):
        raise Refused("notes_unreadable", OUR_WORDS["notes_unreadable"])
    why = whole(manifest)
    if why:
        raise Refused(why, OUR_WORDS[why])
    files = manifest["files"]
    session = manifest.get("session") or (studio.parent.name if studio.name == "_studio" else studio.name)
    place = this_computer.drive_root(to).expanduser()
    try:
        there = place.is_dir()
    except OSError:
        there = False
    if not there:
        raise Refused("no_place", OUR_WORDS["no_place"])
    place = place.resolve()
    mirror_name = this_computer.safe_name(session, limit=120)
    name = drive_name(place)
    old, how = read_record(studio, places=[place])
    if how in ("unreadable", "busy"):
        raise Refused("record_unreadable", OUR_WORDS["record_unreadable"])
    had = has_second(manifest)
    look = look_at(studio, old, manifest) if had else None
    redo = None
    if had and look["rec"] is not None:
        old = look["rec"]
    at_now = None
    if had and look["where"] == "in" and not look["all"] and trouble(look):
        at_now = look["place"]
    elif not had and isinstance(old, dict) and old.get("again"):
        at_now = place_now(old)
    if at_now is not None and not same_place(str(at_now), str(place)):
        a, b = volume_of(at_now), volume_of(place)
        if a and b and same_place(a["path"], b["path"]):
            place = Path(at_now).resolve()
    layout = LAYOUT_MAIN
    if (isinstance(old, dict) and old.get("layout", LAYOUT_CARD) == LAYOUT_CARD and old.get("files")
            and same_copy_place(old, place) and same_place(Path(str(old.get("to") or "")).name, mirror_name)):
        layout = LAYOUT_CARD
    main = layout == LAYOUT_MAIN
    second = place if main else place / mirror_name
    mirror = place / MIRROR_RECORDS / mirror_name if main else second / "_studio"
    if had:
        here = same_place(str(Path(had)), str(place)) or same_place(str(Path(had)), str(place / mirror_name))
        on = drive_name(had)
        if isinstance(old, dict) and same_place(str(Path(old.get("to") or "")), str(Path(had))):
            if (old.get("drive") or {}).get("id"):
                here = same_copy_place(old, place)
            now = place_now(old)
            if now is not None and not same_place(str(now), str(rec_place(old))):
                on = drive_name(now)
        bad = trouble(look)
        if bad and look["where"] == "in" and look["all"] and (look["other"] is None or same_drive(look["other"], place)):
            redo = "all"
        elif bad and look["where"] == "in" and here:
            redo = "some" if (manifest.get("second_layout") == LAYOUT_MAIN) == main else "all"
        elif replace_lost and not here and (bad or look["where"] == "out"):
            redo = "all"
        elif bad:
            raise Refused("lost_elsewhere", OUR_WORDS["lost_elsewhere"].format(drive=on, line=lost_words(look, on)))
        elif here:
            raise Refused("has_one", OUR_WORDS["has_one"].format(drive=on))
        else:
            raise Refused("has_one_elsewhere", OUR_WORDS["has_one_elsewhere"].format(drive=on))
        if redo == "all" and not main:
            layout, main, second, mirror = LAYOUT_MAIN, True, place, place / MIRROR_RECORDS / mirror_name
    if main:
        try:
            why = gate(studio)
            if not notes_readable(studio):
                why = "unreadable"
        except (OSError, ValueError):
            why = "unreadable"
        if why == "unreadable":
            raise Refused("notes_unreadable", OUR_WORDS["notes_unreadable"])
        if why:
            key = "mid_rename" if "rename" in why else "mid_join" if "join" in why else "unsorted"
            raise Refused(key, (stands(studio) if key == "mid_rename" else "") or OUR_WORDS[key])
    card = Path(manifest["source"]) if manifest.get("source") else None
    card_in = False
    try:
        card_in = bool(card) and card.is_dir()
    except OSError:
        pass
    if card_in and (within(place, card) or (backup.onto_itself(card, place, "the second copy")
                                              and (backup._top_of_drive(card.resolve()) / "DCIM").is_dir())):
        raise Refused("onto_card", OUR_WORDS["onto_card"])
    if studio_file.card_for_place(place) is not None:
        raise Refused("onto_card", OUR_WORDS["a_card"])
    shoots = [x.get("folder") for x in (read_json(studio / "shoots.json", {}) or {}).get("shoots", []) if x.get("folder")]
    if (within(place, studio) or (studio.name == "_studio" and within(place, root))
            or any(within(place, root / f) for f in shoots if isinstance(f, str))):
        raise Refused("inside", OUR_WORDS["inside"])
    if backup.onto_itself(root, place, "the second copy") or same_drive(root, place):
        raise Refused("same_drive", OUR_WORDS["same_drive"].format(drive=drive_name(root)))
    if this_computer.same_device(root, place) is True:
        raise Refused("same_drive", OUR_WORDS["same_device"])
    line = in_reader(place)
    asked = bool(line) and (asked or (isinstance(old, dict) and redo != "all" and old.get("asked") is True and same_copy_place(old, place)))
    if line and not asked:
        raise Refused("in_reader", line + OUR_WORDS["in_reader_say"])
    theirs = read_json(mirror / "manifest.json")
    if isinstance(theirs, dict):
        other = theirs.get("files") or {}
        if set(other) != set(files) or any(not (hashes_of(other[k]) & hashes_of(files[k])) for k in files):
            raise Refused("another_there", OUR_WORDS["another_there"].format(drive=name))
    view, where_to = None, {}
    if main:
        view = main_view(root, studio, files)
        mine = (old.get("folders") or [] if isinstance(old, dict) and old.get("layout") == LAYOUT_MAIN
                and same_copy_place(old, place) else [])
        if redo == "all":
            mine = [f for f in mine if (place / f).is_dir() and holds_nothing(place / f)]
        names = Names()
        for key, e in files.items():
            loc = on_main(key, e, view)
            if loc is None:
                continue
            where_to[key] = (mirror_rel(loc, view, mirror_name), loc)
        for top in sorted({rel.split("/")[0] for rel, _ in where_to.values()} - {MIRROR_RECORDS}):
            holder = names.has(place / top)
            if holder is not None and fold(top) not in {fold(x) for x in mine}:
                raise Refused("folder_there", OUR_WORDS["folder_there"].format(drive=name, folder=holder))

    def dest_of(key):
        if not main:
            return second / Path(*key.split("/"))
        return place / Path(*where_to[key][0].split("/")) if key in where_to else None

    if redo and main and not where_to:
        raise Refused("nothing_left", OUR_WORDS["culled"].format(**plural(len(files))))
    if redo == "some" and not missing_there(look) and not look["unproved"]:
        raise Refused("changed_there", lost_words(look, name))
    in_copy = set()
    if redo == "some":
        in_copy = {k for k in files if sound(old["files"].get(k))} - set(missing_there(look)) - set(look["resized"])

    need = biggest = 0
    for key, e in files.items():
        if key in in_copy:
            continue
        try:
            if dest_of(key) is not None and dest_of(key).stat().st_size == e.get("size"):
                continue
        except OSError:
            pass
        need += max(0, e.get("size") or 0)
        biggest = max(biggest, e.get("size") or 0)
    if biggest > this_computer.FAT_FILE_LIMIT:
        most = this_computer.file_limit(place)
        if most is not None and biggest > most:
            raise Refused("too_big", OUR_WORDS["too_big"].format(drive=name, size=backup.human(biggest)))
    free = room_on(place)
    if need and free is not None and free < need * 1.05 + MARGIN:
        raise Refused("no_room", OUR_WORDS["no_room"].format(
            drive=name, need=backup.human(need), free=backup.human(free), short=backup.human(need * 1.05 + MARGIN - free)))
    if running():
        raise Refused("busy", OUR_WORDS["busy"])
    if not card_in:
        def there(k, e):
            if k in in_copy:
                return True
            try:
                return dest_of(k) is not None and dest_of(k).stat().st_size == e.get("size")
            except OSError:
                return False

        if main:
            edited = [k for k, e in files.items() if not there(k, e) and k in where_to and where_to[k][1]["changed"]]
        else:
            places = drive_places(root, studio, files)
            edited = [k for k, e in files.items()
                      if k not in in_copy and not (rec_ok(studio, second, k, e))
                      and find_on_drive(k, e.get("size"), root, studio, places) is None
                      and there_but_changed(k, root, studio, places)]
        if edited:
            raise Refused("edited", OUR_WORDS["edited_no_card"].format(photos=drive_name(root), **plural(len(edited))))
    return {"arg": str(arg), "root": root, "studio": studio, "manifest": manifest, "session": session, "place": place,
            "second": second, "name": name, "card": card if card_in else None, "layout": layout, "mirror": mirror,
            "mirror_name": mirror_name, "redo": redo, "gone": missing_there(look) if redo == "some" else [],
            "nowhere": look["nowhere"] if redo == "some" else [], "asked": asked,
            "old": old if redo else None, "folders": mine if main and redo == "all" else [],
            "bytes": sum(max(0, e.get("size") or 0) for e in files.values())}


class Stop(Exception):
    def __init__(self, words_key, **more):
        super().__init__(words_key)
        self.key, self.more = words_key, more


def readable(path):
    try:
        with open(path, "rb") as f:
            f.read(1)
        return True
    except OSError:
        return False


def our_failed_copy(r, dst):
    if not r or r.get("ours") is False or "left" not in r:
        return False
    return backup.ours_to_redo(r, dst)


def set_aside_failed(dst, aside, rel):
    target = Path(aside) / Path(*str(rel).split("/"))
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.stat(dst).st_dev != os.stat(target.parent).st_dev:
            return False
        for n in range(1, 100):
            to = target if n == 1 else target.with_name(f"{target.name}.{n}")
            if unlocked(lambda: this_computer.rename_new(dst, to), dst):
                return True
    except OSError:
        pass
    return False


def set_aside_unchecked(dst):
    for to in (dst.with_name(dst.name + ".studio-partial"), backup.short_scratch(dst)):
        try:
            this_computer.replace(dst, to)
            return
        except OSError:
            continue


MOVING_SECONDS = 120.0


class moving:
    def __init__(self, dst):
        self.dst, self.beats, self.over = Path(dst), 0, threading.Event()
        self.thread = threading.Thread(target=self.watch, daemon=True)

    def beat(self):
        self.beats += 1

    def far(self):
        size = 0
        for p in (self.dst.with_name(self.dst.name + ".studio-partial"), backup.short_scratch(self.dst)):
            try:
                size = max(size, os.stat(p).st_size)
            except OSError:
                pass
        return size, self.beats

    def watch(self):
        was = self.far()
        while not self.over.wait(MOVING_SECONDS):
            now = self.far()
            if now != was:
                was = now
                say(f"  second copy: still on a large file ({'checking it' if now[1] else 'copying it'})")

    def __enter__(self):
        self.thread.start()
        return self.beat

    def __exit__(self, *_):
        self.over.set()
        self.thread.join(5)
        return False


def copy_all(plan, always=False):
    arg, manifest, second, name = plan["arg"], plan["manifest"], plan["second"], plan["name"]
    main = plan.get("layout", LAYOUT_MAIN) == LAYOUT_MAIN
    place, mirror, mirror_name = plan["place"], plan["mirror"], plan["mirror_name"]
    files = manifest["files"]
    total = len(files)
    where = {"root": plan["root"], "studio": plan["studio"]}
    where["places"] = drive_places(where["root"], where["studio"], files)
    where["view"] = main_view(where["root"], where["studio"], files)

    def really_gone(key):
        if not nowhere(where["view"], key):
            return False
        if hand[0] is None:
            hand[0] = not _log_state(where["studio"]) or not notes_readable(where["studio"]) or join_in_hand(where["studio"])
        return not hand[0]

    hand = [None]

    def relocate():
        try:
            where["root"], where["studio"] = locate(arg)
        except SystemExit:
            try:
                where["root"], where["studio"] = locate(where["studio"])
            except SystemExit:
                return False
        where["places"] = drive_places(where["root"], where["studio"], files)
        where["view"] = main_view(where["root"], where["studio"], files)
        info = read_json(RUNNING)
        if isinstance(info, dict) and info.get("pid") == os.getpid() and info.get("studio") != str(where["studio"]):
            try:
                write_whole(RUNNING, dict(info, studio=str(where["studio"])))
            except OSError:
                pass
        return True

    card = plan["card"]
    if card is not None:
        try:
            ok = cards.answers(card)
            _, held = cards.check(card) if ok else (None, None)
            if not held or Path(held["studio"]).resolve() != where["studio"].resolve():
                card = None
        except (Exception, SystemExit):
            card = None

    rec_path = where["studio"] / RECORD
    rec, how = read_record(where["studio"], places=[place])
    if how in ("unreadable", "busy"):
        say("REFUSED, before anything was written: " + OUR_WORDS["record_unreadable"])
        return 2, OUR_WORDS["record_unreadable"]
    redo, earlier = plan.get("redo"), []
    if redo:
        try:
            forget_made(where["studio"])
        except OSError:
            line = OUR_WORDS["stopped_photos"].format(drive=name, done="0", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"]
            say("STOPPED: " + line)
            return 3, line
        if not isinstance(rec, dict):
            rec = json.loads(json.dumps(plan["old"])) if isinstance(plan.get("old"), dict) else None
    if redo == "all":
        was = rec if isinstance(rec, dict) else {"to": manifest.get("second"), "to_name": drive_name(manifest["second"]),
                                                 "layout": manifest.get("second_layout") or LAYOUT_CARD}
        earlier = [x for x in was.get("earlier") or [] if isinstance(x, dict)] + [
            {k: was[k] for k in ("to", "to_name", "layout", "drive", "started", "finished", "total") if k in was}]
        log = read_json(where["studio"] / FOLLOW_LOG)
        open_runs = [x for x in (log.get("runs") if isinstance(log, dict) and isinstance(log.get("runs"), list) else [])
                     if isinstance(x, dict) and not x.get("finished")]
        for x in open_runs:
            x["finished"] = datetime.now().isoformat(timespec="seconds") + " (that copy is gone; a new one is made)"
        if open_runs:
            write_whole(where["studio"] / FOLLOW_LOG, log)
    if isinstance(rec, dict) and (redo == "all" or not (same_copy_place(rec, place)
                                      and (main or same_place(Path(str(rec.get("to") or "")).name, mirror_name))
                                      and rec.get("layout", LAYOUT_CARD) == plan.get("layout", LAYOUT_MAIN))):
        stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
        for had_, kept_ in ((record_file.prev_path(rec_path), f"second-copy.older-{stamp}.prev.json"),
                            (rec_path, f"second-copy.older-{stamp}.json")):
            try:
                this_computer.rename_new(had_, rec_path.with_name(kept_))
            except OSError:
                pass
        rec = None
    through = isinstance(rec, dict) and how == "ok" and bool(rec.get("finished")) and rec.get("through") is True
    reread = isinstance(rec, dict) and not through and (how != "ok" or not rec.get("finished") or rec.get("state") == "stopped")
    was_place = rec_place(rec) if isinstance(rec, dict) else None
    if not isinstance(rec, dict):
        rec = {"to": str(second), "to_name": name, "started": datetime.now().isoformat(timespec="seconds"), "files": {}}
        if main:
            rec.update({"layout": LAYOUT_MAIN, "place": str(place), "mirror": mirror_name, "folders": list(plan.get("folders") or []),
                        "prefix": where["view"]["prefix"]})
        if earlier:
            rec["earlier"] = earlier
    elif not same_place(str(Path(rec.get("to") or "")), str(second)):
        rec["to"] = str(second)
        if main:
            rec["place"] = str(place)
    note_drive(rec, place)
    rec.update({"to_name": name, "state": "copying", "total": total, "bytes": plan["bytes"], "problems": [],
                "reading": "card" if card is not None else "drive", "pid": os.getpid(),
                "photos_name": drive_name(where["root"])})
    rec.setdefault("files", {})
    for k in plan.get("gone") or []:
        if rec["files"].get(k, {}).get("ok"):
            rec["files"][k] = {"ok": False, "note": "no longer on the second drive", "left": None, "ours": False}
    if redo == "some":
        rec["again"] = True
        rec["gone_both"] = list(plan.get("nowhere") or [])
    both = {k for k in rec.get("gone_both") or [] if sound(rec["files"].get(k))}
    if plan.get("asked"):
        rec["asked"] = True
    for x in ("finished", "through"):
        rec.pop(x, None)
    recheck = sum(1 for x in rec["files"].values() if x.get("ok")) if reread else 0
    rechecked = [0, 0.0]

    def counts():
        ok = [r for r in rec["files"].values() if r.get("ok")]
        rec["done"] = len(ok)
        rec["from_card"] = sum(1 for r in ok if r.get("from") == "card")
        rec["from_drive"] = sum(1 for r in ok if r.get("from") == "drive")

    def save(line=None, rest=False, firm=False):
        counts()
        if line is not None:
            rec["line"] = line
        if not where["studio"].is_dir():
            relocate()
        save_record(where["studio"], rec, rest=rest, firm=firm)

    def still_right(kept, entry, there=False):
        rechecked[0] += 1
        if rechecked[0] == 1 or rechecked[0] % 25 == 0 or time.time() - rechecked[1] >= 20:
            rechecked[1] = time.time()
            of = max(recheck, rechecked[0])
            save(OUR_WORDS["rechecking"].format(drive=name, done=f"{rechecked[0]:,}", total=f"{of:,}"))
            say(f"  second copy: reading again what was already copied, {rechecked[0]}/{of} files")
        return reads_right(kept, entry, there)

    def reads_right(kept, entry, there=False):
        try:
            with moving(kept) as beat:
                return backup.sha256_of(kept, beat=beat) in ({entry.get("sha256")} if main and not there else hashes_of(entry))
        except OSError as e:
            if e.errno == errno.EIO and this_computer.listing(kept.parent) is not None:
                return False
            raise Stop("stopped_dest")

    def still_in():
        if this_computer.listing(place) is None:
            raise Stop("stopped_dest")

    def all_there():
        short = []
        for k, x in rec["files"].items():
            if x.get("ok") and k in files and k not in both:
                try:
                    if os.stat(second / Path(*(x.get("at") or k).split("/"))).st_size == files[k].get("size"):
                        continue
                except OSError:
                    pass
                short.append(k)
        for k in short:
            rec["files"][k] = {"ok": False, "note": "not in its place at the end", "left": None, "ours": False}
        return not short

    def put_down():
        wrote = next((k for k, r in rec["files"].items() if r.get("ok") and r.get("from") in ("card", "drive") and k not in both), None)
        of_ours = second / Path(*(rec["files"][wrote].get("at") or wrote).split("/")) if wrote else mirror
        this_computer.flush_drive(of_ours if this_computer.WINDOWS else mirror)
        return this_computer.listing(place) is not None and all_there()

    def not_right(key, r, kept, rel):
        if r.get("from") != "there" and set_aside_failed(kept, mirror / "set-aside" / "unchecked", rel):
            rec["files"][key] = {"ok": False, "note": "no longer read as the backup's after the copy had stopped; set aside, copied again",
                                 "left": None}
            if not r.get("unproved"):
                aside.append(key)
            save()
            return rec["files"][key]
        still_in()
        rec["files"][key] = {"ok": False, "note": backup.DIFFERS}
        differs.append(key)
        save()
        return None

    save(OUR_WORDS["copying"].format(drive=name, done=f"{sum(1 for r in rec['files'].values() if r.get('ok')):,}", total=f"{total:,}"),
         rest=True)
    try:
        mirror.mkdir(parents=True, exist_ok=True)
    except OSError:
        return finish_stopped(rec, save, "stopped_dest", name, total)
    backup.hide(mirror if not main else mirror.parent)

    def in_line():
        if not where["studio"].is_dir():
            relocate()
        where["view"] = main_view(where["root"], where["studio"], files)
        try:
            got = align(place, mirror_name, where["view"], where["studio"], rec, files, save, was=was_place)
        except OSError:
            got = {"problems": [OUR_WORDS["follow_cant"]]}
        if got.get("dropped"):
            done = sum(1 for x in rec["files"].values() if x.get("ok"))
            return OUR_WORDS["stopped_dest"].format(drive=name, done=f"{done:,}", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"]
        if not got["problems"] or got.get("only_unproved"):
            rec.pop("follow", None)
            try:
                if (read_json(where["studio"] / LATER, {}) or {}).get("state") == "waiting":
                    write_whole(where["studio"] / LATER, {"state": "", "when": datetime.now().isoformat(timespec="seconds")})
            except OSError:
                pass
            return None
        return OUR_WORDS["follow_problem"].format(drive=name, photos=drive_name(where["root"]), why=" ".join(got["problems"]))

    if main:
        line = in_line()
        if line:
            rec["state"] = "stopped"
            rec["finished"] = datetime.now().isoformat(timespec="seconds")
            if through:
                rec["through"] = True
            save(line, rest=True)
            say("PROBLEM: " + line)
            return 1, line
    made = Names()

    pause = 0.0
    try:
        pause = float(os.environ.get("STUDIO_SECOND_COPY_PAUSE_FOR_TESTS") or 0)
    except ValueError:
        pass
    differs, changed, missing, edited, culled, aside = [], [], [], [], [], []
    t0 = time.time()
    stop = None
    for key in sorted(files):
        entry = files[key]
        size = entry.get("size")
        r = rec["files"].get(key)
        turned = bool(entry.get("card_sha256")) and entry["card_sha256"] != entry.get("sha256")
        at, loc = {}, None
        if key in both:
            continue
        try:
            if main:
                if r and r.get("unproved") and r.get("at"):
                    kept = place / Path(*r["at"].split("/"))
                    if kept.is_file():
                        good = reads_as(kept, entry)
                        if good or (good is None and reads_right(kept, entry)):
                            for x in ("unproved", "left", "note"):
                                r.pop(x, None)
                            r["ok"] = True
                            save()
                            continue
                        r = not_right(key, r, kept, r["at"])
                        if r is None:
                            continue
                    else:
                        still_in()
                        r = rec["files"][key] = {"ok": False, "note": "no longer on the second drive", "left": None, "ours": False}
                if r and r.get("ok") and r.get("at"):
                    kept = place / Path(*r["at"].split("/"))
                    if kept.is_file() and kept.stat().st_size == size:
                        if not reread or still_right(kept, entry, r.get("from") == "there"):
                            continue
                        r = not_right(key, r, kept, r["at"])
                        if r is None:
                            continue
                loc = on_main(key, entry, where["view"])
                if loc is None and relocate():
                    loc = on_main(key, entry, where["view"])
                if loc is None:
                    if not where["root"].is_dir():
                        raise Stop("stopped_photos")
                    left = r.get("left") if r and not r.get("ok") and r.get("ours") is not False else None
                    rec["files"][key] = {"ok": False, "note": "not found on the drive", "left": left, "ours": left is not None}
                    (culled if really_gone(key) else missing).append(key)
                    save()
                    continue
                rel = mirror_rel(loc, where["view"], mirror_name)
                at = {"at": rel}
                dst = place / Path(*rel.split("/"))
                top = rel.split("/")[0]
                if top != MIRROR_RECORDS and "/" in rel and not ours(rec, top):
                    made.forget()
                    holder = made.has(place / top)
                    if holder is not None:
                        raise Stop("stopped_folder", folder=holder)
                    rec["folders"].append(top)
                    save(firm=True)
            else:
                dst = second / Path(*key.split("/"))
                if r and r.get("ok") and dst.is_file() and dst.stat().st_size == size:
                    if not reread or still_right(dst, entry):
                        continue
                    r = not_right(key, r, dst, key)
                    if r is None:
                        continue
            if os.path.lexists(dst) and not our_failed_copy(r, dst):
                same = False
                try:
                    right = {entry.get("sha256")} if main else hashes_of(entry)
                    if dst.is_file() and dst.stat().st_size == size:
                        with moving(dst) as beat:
                            same = backup.sha256_of(dst, beat=beat) in right
                except OSError:
                    pass
                if same:
                    rec["files"][key] = dict({"ok": True, "from": "there", "note": "already there, identical"}, **at)
                else:
                    rec["files"][key] = {"ok": False, "note": backup.DIFFERS}
                    differs.append(key)
                save()
                continue
            only_drive = False
            while True:
                from_card = card is not None and not only_drive and not (main and turned)
                if from_card:
                    src = card / Path(*key.split("/"))
                    want = entry.get("sha256") if main else (entry.get("card_sha256") or entry.get("sha256"))
                else:
                    want = entry.get("sha256")
                    if main:
                        src, was_changed = loc["src"], loc["changed"]
                    else:
                        src = find_on_drive(key, size, where["root"], where["studio"], where["places"])
                        if src is None and relocate():
                            src = find_on_drive(key, size, where["root"], where["studio"], where["places"])
                        was_changed = src is None and there_but_changed(key, where["root"], where["studio"], where["places"])
                    if src is None:
                        if not where["root"].is_dir():
                            raise Stop("stopped_photos")
                        if only_drive:
                            changed.append(key)
                        elif was_changed:
                            rec["files"][key] = {"ok": False, "note": "changed on the drive since the backup", "left": backup.identity(dst)}
                            edited.append(key)
                        else:
                            rec["files"][key] = {"ok": False, "note": "not found on the drive", "left": backup.identity(dst)}
                            (culled if really_gone(key) else missing).append(key)
                        break
                if rec.get("reading") != ("card" if from_card else "drive"):
                    rec["reading"] = "card" if from_card else "drive"
                    save()
                if main:
                    try:
                        if not where["studio"].is_dir():
                            relocate()
                        write_whole(where["studio"] / GOING, {"key": key, "at": at["at"], "place": str(place)})
                    except OSError:
                        pass
                try:
                    this_computer.clear_lock_mark(dst)
                    with moving(dst) as beat:
                        read_hash, back_hash = backup.copy_with_hash(src, dst, beat=beat)
                except OSError as e:
                    rec["files"][key] = {"ok": False, "note": f"{e.__class__.__name__}: {e.strerror or e}", "left": backup.identity(dst)}
                    if not readable(src):
                        if from_card:
                            card = None
                            say("  the card is not answering any more; carrying on from the copy on the drive")
                            continue
                        if not where["root"].is_dir():
                            raise Stop("stopped_photos")
                        if main and relocate() and (on_main(key, entry, where["view"]) or {}).get("src") not in (None, src):
                            raise Stop("stopped_killed")
                        missing.append(key)
                        break
                    raise Stop("stopped_full" if e.errno == errno.ENOSPC else "stopped_dest")
                if read_hash != back_hash:
                    rec["files"][key] = {"ok": False, "note": "the copy did not read back the same", "left": backup.identity(dst)}
                    raise Stop("stopped_readback")
                if not want or read_hash != want:
                    set_aside_unchecked(dst)
                    rec["files"][key] = {"ok": False, "note": f"the {'card' if from_card else 'drive'}'s file no longer matches the backup's record",
                                         "left": backup.identity(dst)}
                    if from_card:
                        rec.setdefault("notes", []).append(f"{key}: the card's file no longer matches the backup's record")
                        only_drive = True
                        continue
                    changed.append(key)
                    break
                rec["files"][key] = dict({"ok": True, "from": "card" if from_card else "drive"}, **at)
                if not from_card and turned:
                    rec["files"][key]["turned"] = True
                break
        except Stop as halt:
            stop = halt
            try:
                save()
            except OSError:
                pass
            break
        done = sum(1 for x in rec["files"].values() if x.get("ok"))
        save(OUR_WORDS["copying"].format(drive=name, done=f"{done:,}", total=f"{total:,}"))
        if done % 25 == 0 or done == total:
            say(f"  second copy: {done}/{total} files, {time.time() - t0:.0f} s")
        if pause:
            time.sleep(pause)

    if stop:
        return finish_stopped(rec, save, stop.key, name, total, **stop.more)
    behind = in_line() if main else None
    counts()
    if differs or changed or missing or culled or edited or behind or rec["done"] != total:
        settled = not behind and put_down()
        counts()
        parts = []
        if behind:
            parts.append(behind)
        if differs:
            parts.append(OUR_WORDS["differs"].format(drive=name, **plural(len(differs))))
        if changed:
            parts.append(OUR_WORDS["changed"].format(**plural(len(changed))))
        if edited:
            parts.append(OUR_WORDS["edited"].format(**plural(len(edited))))
        if missing:
            parts.append(OUR_WORDS["missing"].format(**plural(len(missing))))
        unsure = unproved_words(rec, name)
        if unsure:
            parts.append(unsure)
        if aside:
            parts.append(OUR_WORDS["put_aside"].format(drive=name, **plural(len(aside))).strip())
        rest = rec["done"]
        if culled:
            parts.append(OUR_WORDS["culled"].format(**plural(len(culled))))
        if culled and rest and rest == total - len(culled):
            parts.append(OUR_WORDS["culled_rest"].format(**plural(rest)))
        else:
            parts.append(OUR_WORDS["not_all"].format(done=f"{rest:,}", total=f"{total:,}"))
        rec["problems"] = ([f"{k} already exists on the second drive and is different. Not overwritten; check it by hand." for k in differs]
                           + [f"{k} no longer matches what the backup recorded. Not copied." for k in changed]
                           + [f"{k} has been changed on the drive since the backup. Not copied." for k in edited]
                           + [f"{k} could not be found on the drive. Not copied." for k in missing + culled])
        rec["state"] = "stopped"
        rec["finished"] = datetime.now().isoformat(timespec="seconds")
        if settled:
            rec["through"] = True
        save(" ".join(parts), rest=True)
        for p in rec["problems"][:20]:
            say("PROBLEM: " + p)
        say(rec["line"])
        return 1, rec["line"]

    say(OUR_WORDS["settling"].format(drive=name))
    if not put_down():
        return finish_stopped(rec, save, "stopped_dest", name, total)

    if not where["studio"].is_dir():
        relocate()
    studio = where["studio"]
    mpath = studio / "manifest.json"
    fresh = read_json(mpath)
    if not isinstance(fresh, dict) or set(fresh.get("files") or {}) != set(files) or any(
            not rec["files"].get(k, {}).get("ok") for k in fresh["files"]):
        rec["state"] = "stopped"
        save(OUR_WORDS["stopped_killed"].format(done=f"{rec['done']:,}", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"], rest=True)
        say("STOPPED: the backup's records changed while the copy ran. Run it again.")
        return 3, rec["line"]
    before = studio / BEFORE
    if not before.exists():
        try:
            tmp = before.with_name(f".{before.name}.{os.getpid()}.tmp")
            tmp.write_bytes(mpath.read_bytes())
            if not this_computer.rename_new(tmp, before):
                tmp.unlink()
        except OSError:
            pass
    fresh["second"] = str(second)
    if main:
        fresh["second_layout"] = LAYOUT_MAIN
    for k, e in fresh["files"].items():
        e["second"] = {"ok": True}
        if rec["files"][k].get("turned"):
            e["second"]["turned"] = True
    fresh["second_made"] = datetime.now().isoformat(timespec="seconds")
    save_list(mpath, fresh)
    try:
        write_whole(mirror / "manifest.json", fresh)
        backup.hide(mirror if not main else mirror.parent)
    except OSError:
        pass
    upright = sum(1 for x in rec["files"].values() if x.get("turned"))
    line = OUR_WORDS["done"].format(drive=name, total=f"{total:,}")
    photos = drive_name(where["root"])
    no_card = rec["from_drive"] - (upright if main else 0)
    if no_card and not rec["from_card"]:
        line += OUR_WORDS["from_drive"].format(photos=photos)
    elif no_card:
        line += OUR_WORDS["some_from_drive"].format(n=f"{no_card:,}", photos=photos)
    if upright:
        line += OUR_WORDS["upright"].format(n=f"{upright:,}", s=" is" if upright == 1 else "s are", s2="" if upright == 1 else "s")
    if aside:
        line += OUR_WORDS["put_aside"].format(drive=name, **plural(len(aside)))
    if main:
        line += OUR_WORDS["like_main"].format(photos=photos)
    if always and not REMEMBER_SECOND:
        say(OUR_WORDS["not_remembered"])
    if always and REMEMBER_SECOND:
        try:
            import studio_file
            sf = studio_file.load()
            why = []
            if studio_file.set_drive(sf.setdefault("drives", {}), "second", str(plan["place"]), why):
                studio_file.save(sf)
                say("Saved: every backup from now on gets a second copy there.")
            elif why:
                say(why[0])
        except Exception as e:
            say(f"(could not save it as the usual second copy: {e.__class__.__name__})")
    rebuild_report(studio)
    rec["state"] = "done"
    rec["finished"] = fresh["second_made"]
    rec["upright"] = upright
    rec["reading"] = None
    rec.pop("again", None)
    try:
        save(line, rest=True)
    except OSError:
        pass
    if main:
        keep_mirror_record(place, mirror_name, rec)
    say(line)
    return 0, line


def finish_stopped(rec, save, key, name, total, **more):
    rec["state"] = "stopped"
    rec["finished"] = datetime.now().isoformat(timespec="seconds")
    done = sum(1 for x in rec["files"].values() if x.get("ok"))
    line = OUR_WORDS[key].format(drive=name, done=f"{done:,}", total=f"{total:,}", **more) + " " + OUR_WORDS["nothing_removed"]
    try:
        save(line, rest=True)
    except OSError:
        rec["line"] = line
    say("STOPPED: " + line.replace(OUR_WORDS["nothing_removed"], "Nothing was removed. Run it again to carry on."))
    return 3, line


def status(studio, quick=False, manifest=None):
    studio = Path(studio)
    rec, read_how = read_record(studio, wait=0.3)
    if manifest is None:
        manifest = read_back(studio / "manifest.json", {}, wait=0.3) or {}
    out = _status(studio, rec, read_how, manifest, quick)
    out.setdefault("lost", "")
    out.update({"behind": "", "catch": False, "old": False})
    both = out.pop("both", 0)
    if out["state"] == "done":
        out["old"] = manifest.get("second_layout") != LAYOUT_MAIN
        if read_how == "unreadable":
            try:
                photos = drive_name(locate(studio)[0])
            except (SystemExit, OSError):
                photos = "your photo drive"
            out["behind"] = OUR_WORDS["record_unreadable_made"].format(photos=photos)
    if quick:
        return out
    if isinstance(rec, dict) and rec.get("layout") == LAYOUT_MAIN and out["state"] != "copying" and out["lost"] != "all":
        how = behind_how(studio, rec)
        if how == "problem" and (rec.get("follow") or {}).get("only") == "unproved":
            how = ""
        if not how and unread(rec):
            try:
                out["catch"] = place_now(rec) is not None and not running()
            except OSError:
                pass
        if read_how in ("prev", "mirror") and not how:
            try:
                out["catch"] = place_now(rec) is not None and not running()
            except OSError:
                pass
        if how:
            f = rec.get("follow") or {}
            if f.get("state") not in ("waiting", "problem"):
                f = read_json(studio / LATER, {}) or {}
            out["behind"] = (str(f.get("line") or "") if how != "cut" else "") or OUR_WORDS["follow_part_way"].format(
                drive=str(rec.get("to_name") or "your second drive"))
            try:
                out["catch"] = place_now(rec) is not None and not running()
            except OSError:
                pass
            cut = out["line"].find(OUR_WORDS["like_main"].split("{photos}")[0])
            if cut >= 0:
                out["line"] = out["line"][:cut]
    if both:
        try:
            photos = drive_name(locate(studio)[0])
        except (SystemExit, OSError):
            photos = "your photo drive"
        out["line"] = (out["line"] + " " + OUR_WORDS["gone_both"].format(photos=photos, drive=out["name"], **plural(both))).strip()
    return out


def _status(studio, rec, read_how, manifest, quick=False):
    n = len(manifest.get("files") or {})
    had = has_second(manifest)
    if not isinstance(rec, dict):
        rec = None
    alive = False
    if rec and rec.get("state") == "copying":
        info = running()
        try:
            alive = bool(info) and Path(info.get("studio") or "").resolve() == studio.resolve()
        except OSError:
            alive = False
    if had:
        mine = bool(rec) and same_place(str(Path(rec.get("to") or "")), str(Path(had)))
        if not (mine and alive):
            on = drive_name(had)
            if mine:
                now = place_now(rec)
                if now is not None and not same_place(str(now), str(rec_place(rec))):
                    on = drive_name(now)
            look = look_kept(studio, rec, manifest, quick)
            if trouble(look):
                everything = look["where"] == "in" and look["all"]
                short = look["where"] == "in" and (missing_there(look) or look["resized"])
                left = 0 if everything else n - len(set(look["gone"]) | set(look["resized"]) | set(look["unproved"]))
                if everything:
                    on = str((look["rec"] or {}).get("to_name") or on)
                return {"state": "stopped", "done": left, "total": n, "name": on, "card": False,
                        "lost": "all" if everything else "some" if short else "unproved", "line": lost_words(look, on)}
            both = len(look["nowhere"]) if look["where"] == "in" else 0
            return {"state": "done", "done": n, "total": n, "name": on, "card": False, "both": both,
                    "line": str(rec.get("line") or "") if mine and rec.get("state") == "done" else ""}
    if not rec and read_how == "unreadable":
        return {"state": "stopped", "done": 0, "total": n, "name": "", "card": False, "line": OUR_WORDS["record_unreadable"]}
    if not rec:
        return {"state": "none", "done": 0, "total": n, "name": "", "card": False, "line": ""}
    state = rec.get("state")
    done, total, name = int(rec.get("done") or 0), int(rec.get("total") or 0), str(rec.get("to_name") or "")
    line = str(rec.get("line") or "")
    stopped = OUR_WORDS["stopped_killed"].format(done=f"{done:,}", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"]
    if state == "copying" and not alive:
        state, line = "stopped", stopped
    elif state == "done":
        state, line = "stopped", stopped
    return {"state": state if state in ("copying", "stopped") else "none", "done": done, "total": total, "name": name,
            "card": state == "copying" and rec.get("reading") == "card", "line": line}


def follow_main(args):
    as_json = "--json" in args
    args = [x for x in args if x != "--json"]
    if args == ["--all"]:
        n = follow_all()
        say(json.dumps({"ok": True, "followed": n}) if as_json else f"{n} second cop{'y' if n == 1 else 'ies'} brought in line.")
        return 0
    if len(args) != 1:
        sys.exit('usage: second_copy.py follow "<the backup>" [--json]   or   second_copy.py follow --all')
    got = follow(args[0])
    plain = {"none": "This backup has no second copy to bring in line.",
             "card": "This backup's second copy is the earlier kind, laid out as the card was. It is left as it is.",
             "same": "The second copy already has the same folders and names. Nothing to do."}
    line = got.get("words") or plain.get(got["state"]) or OUR_WORDS["follow_cant"]
    if as_json:
        say(json.dumps({"ok": got["state"] in ("followed", "same", "none", "card"), "state": got["state"], "words": line,
                        "moved": got.get("moved", 0)}))
    else:
        say(line)
    return 0 if got["state"] in ("followed", "same", "none", "card") else 3 if got["state"] in ("waiting", "busy") else 1


def main():
    if sys.argv[1:2] == ["follow"]:
        sys.exit(follow_main(sys.argv[2:]))
    ap = argparse.ArgumentParser(
        description=("A second copy of a finished backup, on another drive, with the same shoot folders and photo names as "
                     "the photo drive. Nothing is deleted or written over. "
                     "(second_copy.py follow \"<backup>\" brings a copy in line after a rename or a join.)"),
        epilog="Exit codes: 0 done (or nothing to do), 1 problems, 2 refused before anything was written, 3 stopped part way (run it again).")
    ap.add_argument("backup", help="the backup: its folder, where it was, or its records")
    ap.add_argument("--to", required=True, help="the drive (or a folder on it) the second copy goes on")
    ap.add_argument("--check", action="store_true", help="only ask the questions; write nothing")
    ap.add_argument("--json", action="store_true", help="end with one JSON line {ok, state, words}")
    ap.add_argument("--always", action="store_true",
                    help="no longer saves anything (the second drive is asked each time); kept so an older command still runs")
    ap.add_argument("--replace-lost", action="store_true",
                    help="the drive with this backup's second copy is lost or dead (ask first, and only on their yes): "
                         "make a new one here; the old one stays on record")
    ap.add_argument("--asked", action="store_true",
                    help="the drive is in a card reader, and they have said it is their own and never formatted (ask first)")
    a = ap.parse_args()

    def out(code, state, words):
        if a.json:
            say(json.dumps({"ok": code == 0, "state": state, "words": words}))
        sys.exit(code)

    try:
        plan = preflight(a.backup, a.to, replace_lost=a.replace_lost, asked=a.asked)
    except Refused as r:
        nothing = r.state == "has_one"
        say(("" if nothing else "REFUSED, before anything was written: ") + r.words)
        out(0 if nothing else 2, r.state, r.words)
    ready = OUR_WORDS["ready"].format(n=f"{len(plan['manifest']['files']):,}", size=backup.human(plan["bytes"]), drive=plan["name"])
    if a.check:
        say("OK. " + ready + " Nothing written (a check).")
        out(0, "ready", ready)
    if a.asked and in_reader(plan["place"]):
        import studio_file
        studio_file.mark_asked(plan["place"])

    HOME.mkdir(parents=True, exist_ok=True)
    lock = open(LOCK, "a+", encoding="utf-8")
    got = this_computer.try_lock(lock)
    for _ in range(10):
        if got is not False:
            break
        time.sleep(0.1)
        got = this_computer.try_lock(lock)
    if got is False:
        lock.close()
        say("REFUSED, before anything was written: " + OUR_WORDS["busy"])
        out(2, "busy", OUR_WORDS["busy"])
    try:
        write_whole(RUNNING, {"pid": os.getpid(), "studio": str(plan["studio"]), "card": str(plan["card"]) if plan["card"] else None,
                              "to_name": plan["name"], "started": datetime.now().isoformat(timespec="seconds")})
        this_computer.awake_while()
        say(f"Second copy of {plan['session']} onto {plan['name']}: {len(plan['manifest']['files']):,} files, {backup.human(plan['bytes'])}.")
        code, line = copy_all(plan, always=a.always)
    finally:
        if got:
            this_computer.unlock(lock)
        lock.close()
    out(code, {0: "done", 1: "problems", 2: "record_unreadable", 3: "stopped"}.get(code, "stopped"), line)


if __name__ == "__main__":
    main()
