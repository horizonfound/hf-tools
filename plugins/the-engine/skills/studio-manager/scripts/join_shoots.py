#!/usr/bin/env python3
"""Join two or more shoots of one backup into one shoot folder."""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sort import safe_folder, prefix_for, sha256_of, say, Stems
from rename_shoot import on_disk, top, inside, same_text
import rename_shoot
load = rename_shoot.load
import brand
import studio_file
import record_file
import clips
import this_computer
this_computer.utf8_output()

LOG = "join-log.json"
STAGING_TAIL = " (joining)"
ASIDE = "from-joined"
MINI_NAME = "Mini sessions"
STUCK_AFTER = 2
REFUSE_IF_IN_USE = True
HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LOCK = HOME / "shoot-files.lock"
LOCK_HELD = "STUDIO_SHOOT_LOCK_HELD"
WORK_LOCK = HOME / "shoot-files.work.lock"
WORK_HELD = "STUDIO_SHOOT_WORK_LOCK_HELD"

WORDS = {
    "need_two": "Joining needs two or more shoots.",
    "no_shoot": "I can't find a shoot called {id} in that backup.",
    "not_sorted": "{name} has not been put in its folder yet, so it can't be joined.",
    "not_verified": "That backup is not fully checked yet, so nothing is joined.",
    "in_queue": ("{name} is in your editing queue with a due date. Take it out of your queue first, then join them."),
    "list_unread": "I can't read my list of your shoots right now, so nothing was joined. Try again in a moment.",
    "delivered": "{name} is marked as delivered, so it stays its own shoot. Nothing was joined.",
    "has_kit": "You already made a post kit from {name}, so it stays its own shoot. Nothing was joined.",
    "name_taken": "There is already a folder called {folder} next to these shoots. Pick another name for the joined shoot.",
    "extras": ("{folder} has things in it that I didn't put there ({names}). Move them out, or give the joined shoot "
               "another name, and I'll join them."),
    "two_same": "Two photos would get the same name ({name}), so nothing was joined.",
    "no_record": "I have no checked record for {name}, so nothing was joined.",
    "missing": "{name} is not where the backup's records say it is, so nothing was joined.",
    "busy": "I'm still working on some shoots' files. Try again when that's done.",
    "second_copy": "A second copy of this backup is being made right now. Try this again when it's done.",
    "two_backups": "Those shoots came from two different backups. I can only join shoots from the same backup.",
    "too_long": ("The joined shoot's name would make a photo's place longer than {app} can open (260 characters, counting "
                 "the drive and every folder on the way). A shorter name fixes it."),
    "already": "Already joined: {name}. Nothing to do.",
    "left": "{folder} is still there because it has things in it that I didn't put there. Nothing in it was touched.",
    "log_unreadable": ("I can't read my own notes about this backup's shoots being put in one folder, so nothing was "
                       "changed. Every photo is where it was. Tell the Assistant, and it will look at where the photos are."),
    "joining_there": ("A folder called {folder} is next to these shoots: an earlier join was cut off part way, and photos "
                      "may be waiting in it. Nothing was joined. Tell the Assistant, and it will look at where the photos are."),
    "from_before": ("(My notes about this backup's joins could not be read. The copy kept just before them matches where "
                    "the photos are, so I'm carrying on from that. The notes that could not be read are kept.)"),
    "still": ("STILL NEEDS A LOOK after shoots were put in one folder ({name}): {n} could not be matched with the backup: "
              "{files}. Nothing was changed."),
    "saved_again": ("({n} had been saved again since the backup, by you or by an editing program: noted, not a problem. "
                    "What {it} holds is yours.)"),
    "refused": "The last rename of {old} ({new}) was not done, and nothing about it has changed. Ask for that rename again.",
    "not_saved": ("I couldn't save my notes on the photos' drive, so nothing was joined. The drive may be full or "
                  "unplugged. Check it, then try again."),
    "not_saved_midway": ("Joining these shoots stopped part way: I couldn't save my notes on the photos' drive. No photo was "
                         "deleted or written over. The drive may be full or unplugged. Check it, then try again, and I'll finish it."),
}


class Stop(Exception):
    pass


def now():
    return datetime.now().isoformat(timespec="seconds")


def write_json(path, obj):
    path = Path(path)
    if path.name == LOG:
        record_file.write_whole(path, obj, prev=True, ensure_ascii=False)
        return
    if path.name == rename_shoot.LOG:
        record_file.write_whole(path, obj, prev=True)
        return
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


_SAID_BEFORE = []


def others_gathering(session, studio=None):
    out = set()
    try:
        from where import RECORDS
        rows = sorted((Path(session) / RECORDS).iterdir())
    except (OSError, ImportError):
        return out
    for rec in rows:
        if studio is not None and this_computer.same_place(rec, studio):
            continue
        if not on_disk(rec / LOG):
            continue
        state, log = record_file.look(rec / LOG, wait=0.3)
        for e in (log.get("joins") or []) if state == "ok" else []:
            if isinstance(e, dict) and not e.get("finished") and isinstance(e.get("staging"), str):
                out.add(this_computer.name_key(e["staging"]))
    return out


def agrees(session, log):
    try:
        session = Path(session)
        joins = log.get("joins") or []
        waiting = {this_computer.name_key(e["staging"]) for e in joins if not e.get("finished")}
        for n in os.listdir(session):
            if n.endswith(STAGING_TAIL) and this_computer.name_key(n) not in waiting and (session / n).is_dir():
                if this_computer.name_key(n) not in others_gathering(session):
                    return False
        for e in joins:
            if e.get("finished"):
                continue
            staging = Path(e["staging"])
            for m in e["moves"]:
                if m.get("gone"):
                    continue
                if not any(on_disk(p) for p in (session / m["from"], session / staging / inside(m["to"]), session / m["to"])):
                    return False
        return True
    except (OSError, KeyError, TypeError, AttributeError, ValueError):
        return False


def the_log(studio, session=None, look_only=False):
    path = Path(studio) / LOG
    state, obj = record_file.look(path)
    if state == "ok":
        return obj
    pstate, pobj = record_file.look(record_file.prev_path(path), wait=0.3)
    if state == "missing" and pstate == "missing":
        return None
    if state == "busy":
        raise Stop(record_file.BUSY_WORDS)
    if pstate == "ok" and session is not None and agrees(session, pobj):
        if look_only:
            return pobj
        if not _SAID_BEFORE:
            _SAID_BEFORE.append(True)
            say(WORDS["from_before"])
        try:
            write_json(path, pobj)
        except OSError:
            pass
        return pobj
    raise Stop(WORDS["log_unreadable"])


def waiting_joins(session, studio):
    log = the_log(studio, session, look_only=True)
    joins = (log.get("joins") if isinstance(log, dict) else None) or []
    return [e for e in joins if isinstance(e, dict) and not e.get("finished")]


def log_readable(studio):
    try:
        the_log(studio)
        return True
    except Stop:
        return False


def fold(name):
    return this_computer.name_key(name).casefold()


def sorter_named(p):
    m = rename_shoot.NUMBERED.match(Path(p["file"]).name)
    return bool(m) and fold(m["orig"]) == fold(Path(p["original"]).name)


def named_like(parent, name):
    try:
        return [n for n in os.listdir(parent) if fold(n) == fold(name)]
    except OSError:
        return []


def cut_for_tests(point):
    if os.environ.get("STUDIO_JOIN_CUT_FOR_TESTS") == point:
        os._exit(70)


def shoot_name(s, names):
    return " ".join(str(names.get(s["id"]) or s.get("name") or s.get("suggested") or s["id"]).split())


def listing(studio):
    sh = (read_json(Path(studio) / "shoots.json", {}) or {}).get("shoots") or []
    names = read_json(Path(studio) / "names.json", {}) or {}
    groups = {g["id"]: g for g in (read_json(Path(studio) / "groups.json", {}) or {}).get("groups") or []}
    out = []
    for s in sh:
        n_photos, n_clips = clips.count(f for g in s.get("groups", []) if g in groups for f in groups[g].get("files", []))
        out.append({"id": s["id"], "name": shoot_name(s, names), "folder": s.get("folder"), "photos": n_photos, "clips": n_clips})
    return out


def in_use(studio, chosen, names):
    ids = {s["id"]: shoot_name(s, names) for s in chosen}
    try:
        import edit_queue
        q, note = edit_queue.load(), rename_shoot.queue_note(edit_queue, studio)
        for x in (row for i in (ids if brand.EDITING_QUEUE else ()) for row in rename_shoot.queue_rows(edit_queue, q, studio, i, note)):
            if x.get("shoot") in ids:
                if x.get("status") == "finished":
                    return WORDS["delivered"].format(name=ids[x["shoot"]])
                if x.get("status", "waiting") == "waiting":
                    return WORDS["in_queue"].format(name=ids[x["shoot"]])
    except SystemExit:
        raise Stop("Your editing queue could not be read just now, so nothing was joined." if brand.EDITING_QUEUE else WORDS["list_unread"])
    except Exception:
        pass
    try:
        import posts
        from where import locate
        h = posts.home()
        for k in (posts.kits(h) if h else []):
            rec = read_json(Path(k["path"]) / ".kit" / "kit.json", {}) or {}
            if rec.get("shoot_id") in ids and rec.get("night"):
                try:
                    theirs = locate(rec["night"])[1]
                except (SystemExit, OSError):
                    continue
                if this_computer.same_place(theirs, studio):
                    return WORDS["has_kit"].format(name=ids[rec["shoot_id"]])
    except Stop:
        raise
    except (Exception, SystemExit):
        pass
    return None


def already_joined(studio, ids, session=None, look_only=False):
    log = the_log(studio, session, look_only) or {}
    for e in reversed(log.get("joins", [])):
        if e.get("finished") and not e.get("problems") and len(ids) > 1 and set(ids) <= set(e.get("ids", [])):
            return e
    return None


def make_plan(session, studio, ids, name=None, known=()):
    session, studio = Path(session), Path(studio)
    manifest = load(studio, "manifest.json")
    index = load(studio, "index.json")
    groups = {g["id"]: g for g in load(studio, "groups.json")["groups"]}
    sh = load(studio, "shoots.json")["shoots"]
    names = load(studio, "names.json", required=False) or {}
    files = manifest.get("files", {})
    if manifest.get("problems") or any(not v.get("dest", {}).get("ok") for v in files.values()):
        raise Stop(WORDS["not_verified"])

    ids = list(dict.fromkeys(ids))
    by_id = {s["id"]: s for s in sh}
    for i in ids:
        if i not in by_id:
            raise Stop(WORDS["no_shoot"].format(id=i))
    chosen = [s for s in sh if s["id"] in ids]
    if len(chosen) < 2:
        raise Stop(WORDS["need_two"])
    known = {this_computer.name_key(k) for k in known}
    try:
        waiting = sorted(n for n in os.listdir(session) if n.endswith(STAGING_TAIL) and (session / n).is_dir()
                         and this_computer.name_key(n) not in known)
    except OSError:
        waiting = []
    if waiting:
        theirs = others_gathering(session, studio)
        waiting = [n for n in waiting if this_computer.name_key(n) not in theirs]
    if waiting:
        raise Stop(WORDS["joining_there"].format(folder=waiting[0]))
    for s in chosen:
        if not s.get("folder") or len(Path(s["folder"]).parts) != 1:
            raise Stop(WORDS["not_sorted"].format(name=shoot_name(s, names)))
        if not on_disk(session / s["folder"]) or not (session / s["folder"]).is_dir():
            raise Stop(WORDS["missing"].format(name=s["folder"]))
    if REFUSE_IF_IN_USE:
        why = in_use(studio, chosen, names)
        if why:
            raise Stop(why)
    try:
        import backup_lock
        if backup_lock.working_on(studio):
            raise Stop(backup_lock.BEING_MADE)
    except (ImportError, AttributeError):
        pass
    try:
        import second_copy
        if second_copy.status(studio, quick=True).get("state") == "copying":
            raise Stop(WORDS["second_copy"])
    except Stop:
        raise
    except Exception:
        pass

    kept = chosen[0]
    name = " ".join((name or shoot_name(kept, names)).split())
    naming = studio_file.load().get("naming", {})
    if studio_file.cant_read():
        raise Stop(studio_file.CANT_READ)
    keep_names = studio_file.camera_names(naming)
    recorded = rename_shoot.on_record(files)
    stems = Stems()
    folders = [Path(s["folder"]) for s in chosen]
    photos = [p for p in index["photos"] if p.get("original") and top(p["file"]) in folders]
    known = {p["file"] for p in photos}
    for s in chosen:
        for g in s.get("groups", []):
            for f in groups.get(g, {}).get("files", []):
                if f not in known and top(f) in folders:
                    raise Stop(WORDS["no_record"].format(name=Path(f).name))
    gone = [p["file"] for p in photos if not on_disk(session / p["file"])]
    for f in folders:
        mine = [p["file"] for p in photos if top(p["file"]) == f]
        if mine and all(x in gone for x in mine):
            raise Stop(WORDS["missing"].format(name=f))
    photos = [p for p in photos if p["file"] not in gone]
    if not photos:
        raise Stop(WORDS["missing"].format(name=folders[0]))
    photos.sort(key=lambda p: (p.get("taken") or "", p["original"]))
    kept_given = False
    if not keep_names and any(not sorter_named(p) for p in photos):
        keep_names = kept_given = True
    shoot_date = min((p["taken"] for p in photos if p.get("taken")), default=None)
    final = Path(safe_folder(studio_file.render(naming, name, shoot_date)) if naming.get("folder_pattern") and shoot_date
                 else safe_folder(name))
    staging = Path(safe_folder(final.name[:80 - len(STAGING_TAIL)].rstrip(" .") + STAGING_TAIL))
    prefix = prefix_for(name)

    stills, videos = [p for p in photos if not clips.is_clip(p)], [p for p in photos if clips.is_clip(p)]
    if stills and videos:
        placed = ([(final / clips.PHOTOS_FOLDER, n, p) for n, p in enumerate(stills, 1)]
                  + [(final / clips.VIDEOS_FOLDER, n, p) for n, p in enumerate(videos, 1)])
    else:
        placed = [(final, n, p) for n, p in enumerate(photos, 1)]

    listings = {}

    def names_in(folder):
        if folder not in listings:
            try:
                listings[folder] = os.listdir(session / folder)
            except OSError:
                listings[folder] = []
        return listings[folder]

    moves, planned_from, dests = [], set(), set()
    edits_in, photo_places = {}, {fold(p["file"]) for p in photos}
    for into, n, p in placed:
        cur = Path(p["file"])
        orig_name = Path(p["original"]).name
        rec = recorded(p["original"])
        if not rec or not rec.get("sha256"):
            raise Stop(WORDS["no_record"].format(name=cur.name))
        if cur.name not in names_in(cur.parent) and not on_disk(session / cur):
            raise Stop(WORDS["missing"].format(name=cur.name))
        twin = False
        if keep_names:
            stem, twin = stems.take(into, cur.stem, cur.with_suffix("").as_posix())
            new = into / (stem + cur.suffix)
        else:
            new = into / f"{prefix}_{n:04d}_{orig_name}"
        cands = [(cur, new, p["original"], rec["sha256"], None)]
        for found in sorted(names_in(cur.parent)):
            fp = Path(found)
            if fp.suffix.lower() == ".xmp" and fold(fp.stem) == fold(cur.stem):
                sc = cur.parent / found
                if sc.as_posix() in planned_from or not (session / sc).is_file():
                    continue
                cands.append((sc, into / f"{new.stem}{fp.suffix}", None, sha256_of(session / sc), "sidecar"))
        if cur.parent not in edits_in:
            edits_in[cur.parent] = rename_shoot.edit_files(names_in(cur.parent))
        for found in edits_in[cur.parent].get(fold(cur.name), []):
            sc = cur.parent / found
            if fold(sc.as_posix()) in photo_places or sc.as_posix() in planned_from or not (session / sc).is_file():
                continue
            cands.append((sc, into / (new.name + found[len(found.rpartition(".")[0]):]), None, sha256_of(session / sc), "sidecar"))
        for a, b, original, digest, kind in cands:
            key = fold(b.as_posix())
            if key in dests:
                raise Stop(WORDS["two_same"].format(name=b.name))
            dests.add(key)
            planned_from.add(a.as_posix())
            m = {"from": a.as_posix(), "to": b.as_posix(), "sha256": digest}
            if twin:
                m["same_name"] = True
            if original:
                m["original"] = original
            if kind:
                m["kind"] = kind
            moves.append(m)

    here_now = this_computer.listing(session)
    planned_as = {this_computer.name_key(x): Path(x).name for x in planned_from}
    for there in named_like(session, final.name):
        if not any(there == f.name or this_computer.same_entry(session / there, session / f.name, here_now) for f in folders):
            raise Stop(WORDS["name_taken"].format(folder=there))
        extras = []
        for dirpath, dirnames, filenames in os.walk(session / there):
            here = Path(dirpath).relative_to(session)
            for fn in filenames:
                rel = (here / fn).as_posix()
                if rel in planned_from or this_computer.housekeeping_file(fn):
                    continue
                planned = planned_as.get(this_computer.name_key(rel))
                if planned is None or (planned != fn and planned in filenames):
                    extras.append(rel)
        if extras:
            raise Stop(WORDS["extras"].format(folder=there, names=", ".join(Path(x).name for x in extras[:3])
                                              + (f" and {len(extras) - 3} more" if len(extras) > 3 else "")))
    if named_like(session, staging.name):
        raise Stop(WORDS["name_taken"].format(folder=named_like(session, staging.name)[0]))
    for m in moves:
        if not (session / m["from"]).is_file():
            raise Stop(WORDS["missing"].format(name=Path(m["from"]).name))
    dev = os.stat(session).st_dev
    for f in folders:
        if os.stat(session / f).st_dev != dev:
            raise Stop("Those shoots are on two different drives, so nothing was joined.")
    long = [m["to"] for m in moves if this_computer.path_too_long(session / m["to"])
            or this_computer.path_too_long(session / staging / inside(m["to"]))]
    if long or this_computer.path_too_long(session / staging, folder=True):
        raise Stop(WORDS["too_long"].format(app=this_computer.FILES_APP))

    return {**({"kept_given_names": True} if kept_given else {}),
            "ids": [s["id"] for s in chosen], "kept": kept["id"], "name": name,
            "from_names": {s["id"]: shoot_name(s, names) for s in chosen},
            "folders": {s["id"]: s["folder"] for s in chosen},
            "shoots_before": [dict(s) for s in chosen], "names_before": {s["id"]: names.get(s["id"]) for s in chosen},
            "final": final.as_posix(), "staging": staging.as_posix(), "moves": moves,
            "photos": len(stills), "clips": len(videos), "planned": now(), "problems": [],
            **({"gone": gone} if gone else {})}


def proved(path, m, deep=False):
    try:
        st = os.stat(path)
    except OSError:
        return False, False
    ident = m.get("ident")
    if not deep and ident and ident[0] and [st.st_ino, st.st_size, st.st_mtime_ns] == ident:
        return True, False
    if not m.get("sha256"):
        return False, False
    try:
        return sha256_of(path) == m["sha256"], True
    except OSError:
        return False, False


def where_now(session, entry):
    staging = Path(entry["staging"])
    named = bool(entry.get("named"))
    out = {}
    for m in entry["moves"]:
        between = (staging / inside(m["to"])).as_posix()
        if m.get("gone"):
            here = m["from"]
        elif named:
            here = m["to"]
        elif on_disk(session / between):
            here = between
        else:
            here = m["from"]
        out[m["from"]] = here
        out.setdefault(between, here)
    return out


def write_places(studio, new_path):
    index = load(studio, "index.json")
    for p in index["photos"]:
        p["file"] = new_path.get(p["file"], p["file"])
    write_json(studio / "index.json", index)
    g = load(studio, "groups.json")
    for grp in g["groups"]:
        grp["files"] = [new_path.get(f, f) for f in grp["files"]]
    write_json(studio / "groups.json", g)


def follow_picks(studio, entry, new_path):
    pj = studio / "sneak-peeks.json"
    d = read_json(pj)
    if not isinstance(d, dict):
        return
    gone = set(entry["ids"]) - {entry["kept"]}
    for pk in d.get("picks", []):
        to = new_path.get(pk.get("file"))
        if to and to != pk["file"]:
            rename_shoot.carry_picture(studio, pk.get("shoot"), entry["kept"], pk["file"], to, d["picks"])
            pk["file"] = to
        if pk.get("shoot") in gone:
            pk["shoot_was"], pk["shoot"] = pk["shoot"], entry["kept"]
            if "n" in pk:
                pk["n_was"] = pk.pop("n")
    picks = d.get("picks", [])
    mine = [p for p in picks if p.get("shoot") == entry["kept"]]
    if any(p.get("shoot_was") for p in mine):
        rows, order = {}, []
        for p in mine:
            k = p.get("shoot_was") or entry["kept"]
            if k not in rows:
                rows[k] = []
                order.append(k)
            rows[k].append(p)
        turn = []
        while any(rows.values()):
            for k in order:
                if rows[k]:
                    turn.append(rows[k].pop(0))
        it = iter(turn)
        d["picks"] = [next(it) if p.get("shoot") == entry["kept"] else p for p in picks]
    write_json(pj, d)


def write_records(session, studio, entry):
    new_path = where_now(session, entry)
    write_places(studio, new_path)
    follow_picks(studio, entry, new_path)
    groups = {g["id"]: g for g in load(studio, "groups.json")["groups"]}
    before = {s["id"]: s for s in entry["shoots_before"]}
    kept_before = before[entry["kept"]]
    gone = [i for i in entry["ids"] if i != entry["kept"]]
    sh = load(studio, "shoots.json")
    out = []
    for s in sh["shoots"]:
        if s["id"] in gone:
            continue
        if s["id"] == entry["kept"]:
            s = dict(kept_before)
            gs = [g for i in entry["ids"] for g in before[i].get("groups", [])]
            s["groups"] = sorted(dict.fromkeys(gs), key=lambda g: (groups.get(g, {}).get("start") or "", g))
            s["name"], s["folder"] = entry["name"], entry["final"]
            if "photos" in kept_before:
                s["photos"] = sum(int(before[i].get("photos") or 0) for i in entry["ids"])
            s["joined"] = list(kept_before.get("joined") or []) + [
                {"id": i, "name": entry["from_names"].get(i), "folder": entry["folders"].get(i),
                 "groups": before[i].get("groups", []), "recap": before[i].get("recap"), "when": entry.get("started")}
                for i in gone]
        out.append(s)
    sh["shoots"] = out
    write_json(studio / "shoots.json", sh)
    names = load(studio, "names.json", required=False) or {}
    names[entry["kept"]] = entry["name"]
    for i in gone:
        names.pop(i, None)
    write_json(studio / "names.json", names)


def update_queue(session, studio, entry):
    try:
        import edit_queue
        gone = set(entry["ids"]) - {entry["kept"]}
        note = rename_shoot.queue_note(edit_queue, studio)

        def change(q):
            changed, stay, away = False, [], []
            its = [x for i in entry["ids"] for x in rename_shoot.queue_rows(edit_queue, q, studio, i, note)]
            for x in q["shoots"]:
                mine = any(x is y for y in its)
                if mine and x.get("shoot") == entry["kept"]:
                    x["name"], x["folder"] = entry["name"], str(session / entry["final"])
                    x["count"], x["clips"] = entry.get("photos", x.get("count")), entry.get("clips", x.get("clips", 0))
                    changed = True
                elif mine and x.get("shoot") in gone:
                    q.setdefault("joined", []).append(dict(x, joined_into=entry["kept"], joined_at=now()))
                    away.append(x)
                    changed = True
                    continue
                stay.append(x)
            if not changed:
                return record_file.SAME
            q["shoots"] = stay
            if away:
                carry(edit_queue, q, [x for x in stay if any(x is y for y in its)], away, session, entry)
            return None
        rename_shoot.change_queue(edit_queue, change)
        return True
    except (Exception, SystemExit):
        return False


def carry(edit_queue, q, kept, away, session, entry):
    if not kept:
        x = dict(next((a for a in away if edit_queue.is_waiting(a)), away[0]), shoot=entry["kept"],
                 name=entry["name"], folder=str(session / entry["final"]))
        x["count"], x["clips"] = entry.get("photos", x.get("count")), entry.get("clips", x.get("clips", 0))
        x.pop("shown", None)
        q["shoots"].append(x)
        kept = [x]
    if not any(edit_queue.is_waiting(a) for a in away):
        return
    x = next((k for k in kept if edit_queue.is_waiting(k)), kept[0])
    due = min((r["due"] for r in [x, *away] if edit_queue.is_waiting(r) and r.get("due") and isinstance(r["due"], str)), default=None)
    if edit_queue.is_waiting(x) and x.get("due") == due:
        return
    if not any(x.get("id") == a.get("id") for a in away):
        q.setdefault("joined", []).append(dict(x, joined_into=entry["kept"], joined_at=now()))
    edit_queue.back_in_queue(q, x, due)


def after(session, studio, second=True):
    try:
        subprocess.run([sys.executable, str(HERE / "report_page.py"), str(studio)],
                       capture_output=True, encoding="utf-8", errors="replace", timeout=300,
                       **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))
    except (OSError, subprocess.SubprocessError):
        pass
    if second:
        follow_second(studio)


def follow_second(studio):
    try:
        import second_copy
        second_copy.follow(str(studio))
    except (ImportError, AttributeError):
        pass
    except (Exception, SystemExit) as e:
        say(f"  (the second copy could not be brought in line just now: {e.__class__.__name__})")


GONE_SINCE = ("  ({n} of these shoots' files {is_} no longer in {their} folder (deleted or moved since the join "
              "was planned); left out, the rest are joined.)")


def culled(session, entry, m, seen=None):
    session, staging = Path(session), Path(entry["staging"])

    def places(x):
        return (session / x["from"], session / staging / inside(x["to"]), session / x["to"])

    if any(on_disk(p) for p in places(m)):
        return False
    home = (session / m["to"]).parent if entry.get("named") else (session / m["from"]).parent
    if not entry.get("named") and m.get("moved"):
        home = session / staging / inside(m["to"]).parent
    if not (on_disk(home) and home.is_dir()):
        return False
    shoot = top(m["from"])
    seen = seen if seen is not None else {}
    if shoot not in seen:
        seen[shoot] = any(x is not m and not x.get("gone") and top(x["from"]) == shoot and any(on_disk(p) for p in places(x))
                          for x in entry["moves"])
    return bool(seen[shoot])


def note_culled(entry, m):
    m["gone"] = True
    if m["from"] not in entry.setdefault("gone", []):
        entry["gone"].append(m["from"])


def stop_part_way(session, studio, log, log_path, entry, words, detail=None):
    entry.setdefault("stops", []).append({"when": now(), "detail": detail or words})
    write_json(log_path, log)
    try:
        write_places(studio, where_now(session, entry))
    except (OSError, SystemExit):
        pass
    say(f"  stopped part way: {words} Every move so far is in {LOG}; nothing is lost. Run this again to finish it.")
    sys.exit(1)


def take_down(session, studio, entry):
    import settle
    left = []
    for folder in dict.fromkeys(entry["folders"].values()):
        root = session / folder
        if not on_disk(root):
            continue
        for d in sorted([p for p in root.rglob("*") if p.is_dir()] + [root], key=lambda p: -len(p.parts)):
            try:
                entries = list(d.iterdir())
            except OSError:
                continue
            if entries and all(x.is_file() and this_computer.housekeeping_file(x.name) for x in entries):
                for x in entries:
                    dst = studio / ASIDE / x.relative_to(session)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    k = 1
                    while named_like(dst.parent, dst.name):
                        k += 1
                        dst = dst.with_name(f"{x.name} ({k})")
                    this_computer.rename(x, dst)
                    entry.setdefault("aside", []).append(x.relative_to(session).as_posix())
            try:
                settle.rmdir_any_spelling(d)
            except this_computer.HeldOpen:
                raise
            except OSError:
                pass
        if on_disk(root):
            left.append(folder)
    entry["left"] = left


def carry_out(session, studio, log, log_path, entry, deep=False):
    session, studio = Path(session), Path(studio)
    final, staging, moves = Path(entry["final"]), Path(entry["staging"]), entry["moves"]
    st, fin = session / staging, session / final
    entry["problems"] = []
    newly_gone = []
    rename_shoot.note_kits(session, entry, set(entry["folders"].values()) | {staging.as_posix()})
    if not entry.get("started"):
        for m in moves:
            try:
                s = os.stat(session / m["from"])
                m["ident"] = [s.st_ino, s.st_size, s.st_mtime_ns]
                if os.environ.get("STUDIO_JOIN_NO_IDENT_FOR_TESTS"):
                    m["ident"][0] = 0
            except OSError:
                m["ident"] = None
        entry["started"] = now()
        write_json(log_path, log)
    cut_for_tests("after-log")

    if not entry.get("named") and not on_disk(st):
        new_names = {m["to"] for m in moves}
        olds = [m for m in moves if m["from"] not in new_names]
        all_there, asked = all(on_disk(session / m["to"]) for m in moves), {}
        if olds and not any(on_disk(session / m["from"]) for m in olds) and (
                all_there or any(on_disk(session / m["to"]) and proved(session / m["to"], m)[0] for m in olds)):
            entry["named"] = True
            write_json(log_path, log)
        elif any(not on_disk(session / m["from"]) and not m.get("gone") and not culled(session, entry, m, asked) for m in moves):
            entry["problems"].append("some photos are not where the log says they were, and the joined folder is not whole; nothing more was moved")
            write_json(log_path, log)
            say(f"  PROBLEMS: {entry['problems'][0]}")
            sys.exit(1)

    try:
        if not entry.get("named"):
            if not on_disk(st):
                if named_like(session, staging.name):
                    stop_part_way(session, studio, log, log_path, entry, f"a folder called {staging.name} is in the way.")
                st.mkdir()
            if os.stat(st).st_dev != os.stat(session).st_dev:
                stop_part_way(session, studio, log, log_path, entry, "the folders are on two different drives; refusing to copy and delete.")
            done = 0
            seen = {}
            for m in moves:
                a, b = session / m["from"], st / inside(m["to"])
                if on_disk(b):
                    m["moved"] = True
                    done += 1
                    continue
                if not on_disk(a):
                    if m.get("gone") or culled(session, entry, m, seen):
                        if not m.get("gone"):
                            note_culled(entry, m)
                            newly_gone.append(m["from"])
                        continue
                    entry["problems"].append(f"missing: {m['from']}")
                    break
                if m.pop("gone", None):
                    entry["gone"] = [g for g in entry.get("gone", []) if g != m["from"]]
                if named_like(b.parent, b.name):
                    entry["problems"].append(f"{b.name} is already there; not overwritten")
                    break
                b.parent.mkdir(parents=True, exist_ok=True)
                if os.stat(a).st_dev != os.stat(b.parent).st_dev:
                    entry["problems"].append(f"{m['from']}: on a different drive; refusing to copy and delete")
                    break
                try:
                    this_computer.rename(a, b)
                except FileExistsError:
                    entry["problems"].append(f"{b.name} is already there; not overwritten")
                    break
                m["moved"] = True
                done += 1
                if done % 200 == 0:
                    write_json(log_path, log)
                    say(f"  {done} of {len(moves)} moved")
                cut_for_tests(f"moves:{done}")
            write_json(log_path, log)
            if entry["problems"]:
                stop_part_way(session, studio, log, log_path, entry, entry["problems"][-1] + ".")
            cut_for_tests("before-take-down")
            take_down(session, studio, entry)
            write_json(log_path, log)
            cut_for_tests("before-name")
            if named_like(session, final.name):
                stop_part_way(session, studio, log, log_path, entry,
                              f"{final.name} still has something in it, so the joined shoot is waiting in \"{staging.name}\".")
            this_computer.rename(st, fin)
            cut_for_tests("after-name")
            entry["named"] = True
            write_json(log_path, log)
    except this_computer.HeldOpen as e:
        stop_part_way(session, studio, log, log_path, entry,
                      f"the {this_computer.COMPUTER} would not move {Path(e.src).name} ({e.cause}). " + e.words, str(e))
    except OSError as e:
        stop_part_way(session, studio, log, log_path, entry, f"{e.__class__.__name__}.", f"{e.__class__.__name__}: {e}")

    checked = hashed = 0
    seen = {}
    for m in moves:
        dst = session / m["to"]
        if m.get("gone") and not on_disk(dst):
            continue
        if not on_disk(dst):
            if culled(session, entry, m, seen):
                note_culled(entry, m)
                newly_gone.append(m["from"])
                continue
            entry["problems"].append(f"after the join, {m['to']} is not there")
            continue
        if m.pop("gone", None):
            entry["gone"] = [g for g in entry.get("gone", []) if g != m["from"]]
        same, read = proved(dst, m, deep=deep)
        if not same and m.get("kind") == "sidecar" and not m.get("original") and dst.is_file():
            if not m.get("saved_again"):
                m["saved_again"] = now()
            same, read = True, False
        if not same and rename_shoot.saved_since(studio, m, dst):
            if not m.get("saved_again"):
                m["saved_again"] = now()
            same, read = True, False
        if not same:
            entry["problems"].append(f"not the same file after the join: {m['to']}" if m.get("sha256")
                                     else f"no hash to check against: {m['to']}")
            continue
        m["checked"] = True
        checked += 1
        hashed += 1 if read else 0
    entry["verified"], entry["hashed_in_full"] = checked, hashed
    write_json(log_path, log)
    cut_for_tests("before-records")
    write_records(session, studio, entry)
    cut_for_tests("after-records")
    entry["finished"] = now()
    entry["queue_told"] = False
    write_json(log_path, log)
    cut_for_tests("before-kits")
    if rename_shoot.tell_kits(session, studio, entry):
        write_json(log_path, log)
    left_out = sum(1 for m in moves if m.get("gone"))
    say(f"  {checked} of {len(moves) - left_out} files checked" + (f" ({hashed} read in full)" if hashed else ""))
    if newly_gone:
        n = len(newly_gone)
        say(GONE_SINCE.format(n=n, is_="is" if n == 1 else "are", their="its" if n == 1 else "their"))
    edited = sum(1 for m in moves if m.get("saved_again") and m.get("original"))
    if edited:
        say("  " + WORDS["saved_again"].format(n=rename_shoot._files(edited), it="it" if edited == 1 else "each"))
    again = sum(1 for m in moves if m.get("saved_again") and not m.get("original"))
    if again:
        say(f"  ({again} sidecar{'s were' if again != 1 else ' was'} saved again by an editing program since the plan; "
            f"{'each is' if again != 1 else 'it is'} beside its photo under its new name)")
    if update_queue(session, studio, entry):
        entry.pop("queue_told", None)
        try:
            write_json(log_path, log)
        except OSError:
            pass
    if entry["problems"]:
        after(session, studio, second=False)
        say(f"  PROBLEMS (every move is in {LOG}):")
        for p in entry["problems"][:10]:
            say(f"    - {p}")
        sys.exit(1)
    for folder in entry.get("left") or []:
        say("  " + WORDS["left"].format(folder=folder))
    after(session, studio)
    return True


def look_again(session, studio, log, log_path, entry):
    session, studio = Path(session), Path(studio)
    try:
        now_at = {p.get("original"): p["file"] for p in load(studio, "index.json")["photos"] if p.get("original") and p.get("file")}
        folder = next((s.get("folder") for s in load(studio, "shoots.json")["shoots"] if s["id"] == entry["kept"]), None)
    except (Exception, SystemExit):
        return False
    at = {}
    for m in entry.get("moves", []):
        here = next((x for x in (now_at.get(m.get("original")), m["to"]) if x and on_disk(session / x)), None)
        if here is None:
            rel = rename_shoot.now_named(studio, m["from"])
            here = rel if on_disk(session / rel) else None
        at[m["from"]] = here
    gone, again = [], []
    for m in entry.get("moves", []):
        here = at[m["from"]]
        if here is None:
            if m.get("gone") or culled(session, entry, m) or any(
                    at[x["from"]] and x is not m and top(x["from"]) == top(m["from"]) and top(at[x["from"]]) == Path(folder or "") for x in entry["moves"]):
                gone.append(m)
                continue
            return False
        same, _ = proved(session / here, m)
        if not same and rename_shoot.saved_since(studio, m, session / here):
            again.append(m)
        elif not same and not (m.get("kind") == "sidecar" and not m.get("original") and (session / here).is_file()):
            return False
    for m in entry["moves"]:
        if any(m is g for g in gone):
            if not m.get("gone"):
                m["gone_since"] = True
            note_culled(entry, m)
        else:
            m.pop("gone", None)
            m.pop("gone_since", None)
            m["checked"] = True
            if any(m is x for x in again) and not m.get("saved_again"):
                m["saved_again"] = now()
    if "gone" in entry:
        entry["gone"] = [g for g in entry["gone"] if not any(x["from"] == g and not x.get("gone") for x in entry["moves"])]
        if not entry["gone"]:
            del entry["gone"]
    entry["problems_were"], entry["problems"] = entry.get("problems"), []
    entry["verified"], entry["looked_again"] = len(entry["moves"]) - len(gone), now()
    write_json(log_path, log)
    say(f"A join that ended with a problem checks out now: {entry.get('name')}")
    if again:
        say("  " + WORDS["saved_again"].format(n=rename_shoot._files(len(again)), it="it" if len(again) == 1 else "each"))
    if same_text(folder or "", entry["final"]) and not update_queue(session, studio, entry):
        entry["queue_told"] = False
        write_json(log_path, log)
    after(session, studio)
    return True


def still_standing(entry):
    names = []
    for q in map(str, entry.get("problems") or []):
        m = next((m for m in entry.get("moves") or [] if q.endswith((": " + m["to"], f", {m['to']} is not there"))), None)
        names.append(Path(m["to"]).name if m else q)
    names = list(dict.fromkeys(names))
    return WORDS["still"].format(name=entry.get("name"), n=rename_shoot._files(len(names)),
                                 files=", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else ""))


def unproved(studio):
    try:
        joins = [e for e in (the_log(studio) or {}).get("joins") or [] if isinstance(e, dict)]
    except (Stop, OSError, AttributeError):
        return 0
    if not joins or not joins[-1].get("finished"):
        return 0
    return len({str(q) for q in joins[-1].get("problems") or []})


def not_saved(e, midway=True):
    say(f"  ({e.__class__.__name__}: {e})")
    say("STOP: " + WORDS["not_saved_midway" if midway else "not_saved"])
    sys.exit(1 if midway else 2)


def finish_unfinished(session, studio):
    log_path = Path(studio) / LOG
    log = the_log(studio, session)
    if not isinstance(log, dict):
        return False
    did = False
    for entry in log.get("joins", []):
        if entry.get("finished") and not entry.get("problems"):
            continue
        if entry.get("finished"):
            try:
                if look_again(session, studio, log, log_path, entry):
                    did = True
                else:
                    say(still_standing(entry))
            except OSError as e:
                not_saved(e)
            continue
        say(f"Finishing a join that was cut off: {entry.get('name')}")
        try:
            carry_out(session, studio, log, log_path, entry)
        except OSError as e:
            not_saved(e)
        did = True
    return did


def _next_to(studio):
    try:
        from where import locate
        return locate(studio)[0]
    except (OSError, SystemExit):
        return None


def half_done(studio):
    studio = Path(studio)
    out = None
    try:
        joins = the_log(studio) or {}
    except Stop:
        return "stuck"
    try:
        renames = rename_shoot.the_log(studio, _next_to(studio), look_only=True) or {}
    except OSError:
        return "stuck"
    for e in joins.get("joins", []):
        if not isinstance(e, dict) or e.get("finished"):
            continue
        if e.get("problems") or len(e.get("stops") or []) >= STUCK_AFTER:
            return "stuck"
        out = "half"
    for e in renames.get("renames", []):
        if not isinstance(e, dict):
            continue
        tos = [str(m.get("to", "")).lower() for m in e.get("moves", [])]
        real = [m for m in e.get("moves", [])
                if not m.get("phantom") and not (not m.get("sha256") and tos.count(str(m.get("to", "")).lower()) > 1)]
        if e.get("finished") and all(m.get("moved") or m.get("gone") for m in real):
            continue
        if e.get("problems") or len(e.get("stops") or []) >= STUCK_AFTER:
            return "stuck"
        out = "half"
    return out


def refused_last(studio):
    try:
        renames = (rename_shoot.the_log(studio, look_only=True) or {}).get("renames") or []
        shoots = {s["id"]: s for s in load(Path(studio), "shoots.json")["shoots"]}
    except (OSError, KeyError, TypeError, SystemExit):
        return []
    newest = {e.get("shoot"): e for e in renames if isinstance(e, dict)}
    for j in (read_json(Path(studio) / LOG, {}) or {}).get("joins", []):
        for i in j.get("ids") or []:
            if str(j.get("started") or "") >= str(((newest.get(i) or {}).get("refused") or {}).get("when") or "~"):
                newest.pop(i, None)
    return [WORDS["refused"].format(old=e.get("from_name") or shoots[i].get("name") or i, new=rename_shoot._entry_name(e))
            for i, e in newest.items() if i in shoots and e.get("refused")
            and (e.get("files_only") or shoots[i].get("name") != e.get("to_name"))]


def unfinished(studio):
    if not log_readable(studio):
        return True
    log = read_json(Path(studio) / LOG, {}) or {}
    return any(not e.get("finished") or e.get("problems") for e in log.get("joins", []))


def _lock(lock_file, until):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        f = open(lock_file, "ab")
    except OSError:
        return None, True
    while True:
        got = this_computer.try_lock(f)
        if got:
            return f, True
        if got is None or time.time() > until:
            f.close()
            return None, got is None
        time.sleep(0.05)


def _let_go(f):
    if f is not None:
        try:
            this_computer.unlock(f)
        except OSError:
            pass
        f.close()


def work_outlived():
    if not WORK_LOCK.exists():
        return False
    try:
        f = open(WORK_LOCK, "ab")
    except OSError:
        return False
    try:
        got = this_computer.try_lock(f)
        if got:
            this_computer.unlock(f)
        return got is False
    finally:
        f.close()


class held:
    def __init__(self, wait=2.0):
        self.wait = wait

    def __enter__(self):
        self.f, self.mine = None, False
        until = time.time() + self.wait
        if os.environ.get(LOCK_HELD):
            if os.environ.get(WORK_HELD):
                return True
            self.f, ok = _lock(WORK_LOCK, until)
            if ok:
                self.mine = True
                os.environ[WORK_HELD] = "1"
            return ok
        self.f, ok = _lock(LOCK, until)
        if ok and WORK_LOCK.exists():
            work, ok = _lock(WORK_LOCK, until)
            _let_go(work)
            if not ok:
                _let_go(self.f)
                self.f = None
        return ok

    def __exit__(self, *exc):
        if self.mine:
            os.environ.pop(WORK_HELD, None)
        _let_go(self.f)
        self.f = None
        return False


def join(session, studio, ids, name=None, dry=False, deep=False):
    session, studio = Path(session), Path(studio)
    waiting = []
    if dry:
        try:
            midway, waiting = rename_shoot.waiting_first(session, studio)
        except OSError as e:
            raise Stop(str(e))
        for s in listing(studio):
            if s["id"] in ids and s["id"] in midway:
                raise Stop(rename_shoot.WAIT_WORDS["midway"].format(name=s["name"]))
    else:
        rename_shoot.finish_unfinished(session, studio)
        finish_unfinished(session, studio)
        rename_shoot.told_later(session, studio)
    done = already_joined(studio, ids, session, look_only=dry)
    if done and (not name or " ".join(name.split()) == done.get("name")):
        say(WORDS["already"].format(name=done.get("name")))
        return done
    entry = make_plan(session, studio, ids, name, known=[e["staging"] for e in waiting if e.get("staging")])
    say(f"Joining {len(entry['ids'])} shoots into \"{entry['name']}\":")
    for i in entry["ids"]:
        say(f"  {i}  {entry['from_names'][i]}   ({entry['folders'][i]})")
    say(f"  ->  {entry['final']}/   {clips.words(entry['photos'], entry['clips'])}, {len(entry['moves'])} files")
    first = entry["moves"][0]
    say(f"  e.g. {first['from']}  ->  {first['to']}")
    if entry.get("kept_given_names"):
        say("  (files that were given a name of their own keep it, so every file keeps the name it has now)")
    if entry.get("gone"):
        n = len(entry["gone"])
        say(f"  ({n} of these shoots' photos {'is' if n == 1 else 'are'} no longer in {'its' if n == 1 else 'their'} folder "
            "(deleted or moved since the backup); left out, the rest are joined.)")
    if dry:
        say("  Dry run. Nothing joined.")
        return entry
    full = studio_file.own_disk_full()
    if full:
        raise Stop(full)
    log_path = studio / LOG
    log = the_log(studio, session) or {"joins": []}
    log["joins"].append(entry)
    try:
        write_json(log_path, log)
    except OSError as e:
        not_saved(e, midway=False)
    try:
        carry_out(session, studio, log, log_path, entry, deep=deep)
    except OSError as e:
        not_saved(e)
    say("  Joined.")
    return entry


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("backup", help="the backup: its folder, its records, or where it was")
    ap.add_argument("--list", action="store_true", help="this backup's shoots, by id")
    ap.add_argument("--shoots", nargs="+", help="the ids of the shoots to join, e.g. s1 s2")
    ap.add_argument("--all", action="store_true", help="every shoot of this backup into one")
    ap.add_argument("--name", help="what the joined shoot is called (the first shoot's name when left out)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--deep", action="store_true", help="read every moved file in full instead of the identity check")
    ap.add_argument("--finish", action="store_true", help="only finish a join that was cut off")
    a = ap.parse_args()
    from where import locate
    session, studio = locate(a.backup)
    if a.list:
        for s in listing(studio):
            say(f"{s['id']} | {s['name']} | {s['folder'] or 'not in a folder yet'} | {clips.words(s['photos'], s['clips'])}")
        return
    with held(wait=rename_shoot.RENAME_WAIT) as got:
        if not got:
            say("STOP: " + WORDS["busy"])
            sys.exit(2)
        session, studio = locate(a.backup)
        if a.finish and a.dry_run:
            try:
                waits = rename_shoot.waiting_first(session, studio)[0]
            except OSError as e:
                say(f"STOP: {e}")
                sys.exit(2)
            if waits:
                sys.exit(1)
            say("No join is waiting to be finished.")
            return
        if a.finish:
            was = half_done(studio)
            rename_shoot.finish_unfinished(session, studio)
            try:
                finished_one = finish_unfinished(session, studio)
            except Stop as e:
                say(f"STOP: {e}")
                sys.exit(2)
            not_done = refused_last(studio) if was is None and not finished_one and not unfinished(studio) else []
            if not finished_one and not unfinished(studio) and not not_done:
                say("No join is waiting to be finished.")
            rename_shoot.told_later(session, studio)
            if unfinished(studio):
                sys.exit(1)
            if rename_shoot.REFUSED_NOW:
                say("STOP: " + rename_shoot.REFUSED_NOW[-1])
                sys.exit(1)
            if not_done:
                say("STOP: " + " ".join(not_done))
                sys.exit(1)
            return
        ids = a.shoots or []
        if a.all:
            ids = [s["id"] for s in listing(studio)]
            if len(ids) == 1:
                if not a.dry_run:
                    rename_shoot.finish_unfinished(session, studio)
                try:
                    if a.dry_run:
                        rename_shoot.waiting_first(session, studio)
                    else:
                        finish_unfinished(session, studio)
                    log = the_log(studio, session, look_only=a.dry_run) or {}
                except (Stop, OSError) as e:
                    say(f"STOP: {e}")
                    sys.exit(2)
                if not a.dry_run:
                    rename_shoot.told_later(session, studio)
                done = any(e.get("finished") and e.get("kept") == ids[0] for e in log.get("joins", []))
                say(WORDS["already"].format(name=listing(studio)[0]["name"]) if done else "This backup has one shoot. Nothing to join.")
                return
        if not ids:
            sys.exit("usage: --shoots <id> <id> [...] [--name <name>], or --all, or --list")
        try:
            join(session, studio, ids, a.name, dry=a.dry_run, deep=a.deep)
        except Stop as e:
            say(f"STOP: {e}")
            sys.exit(2)


if __name__ == "__main__":
    main()
