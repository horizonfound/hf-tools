#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import errno
import hashlib
import os
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from where import RECORDS, locate
import clips
import this_computer
import record_file
this_computer.utf8_output()


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def leave(why):
    say(f"Left together, on purpose: {why}")
    sys.exit(6)


RECORDS_HELD = ("Another program had one of the backup's own files open for a moment (the virus checker, or something "
                "else reading it right then), so its records could not be put away yet. The photos are already in "
                "their folders and nothing is lost. Say go and I'll finish putting them away.")


OUR_WORDS = {
    "gone": ("({n} of this backup's files {is_} no longer in {its} shoot folder (deleted or moved since the backup); "
             "left out, the rest are checked.)"),
    "saved_again": ("({n} of this backup's files {was} saved again since the backup (an edit, most likely); "
                    "left exactly as {it_is}, the rest are checked.)"),
    "damaged": ("{n} photo{s} or video clip{s} on your drive no longer match{es} what came off the card, and may be damaged. "
                "Keep the card as it is, and tell the Assistant."),
    "damaged_folder": ("{n} photo{s} or video clip{s} on your drive no longer match{es} what was in the folder you backed up, "
                       "and may be damaged. Keep that folder as it is, and tell the Assistant."),
    "missing": ("{n} file{s} from this backup {is_} no longer on your drive: {names}. Keep the card as it is. If you took "
                "{it} out yourself, nothing is wrong. If not, back the card up again to get {it} back."),
    "missing_folder": ("{n} file{s} from this backup {is_} no longer where the backup put {it}: {names}. Keep the folder you backed "
                       "up as it is. If you took {it} out yourself, nothing is wrong. If not, back that folder up again to get {it} back."),
    "unread": ("I can't read one of my own notes about this backup right now, so I can't tell whether it is still safe. Keep the "
               "card as it is, and look again in a moment. If this keeps showing, tell the Assistant."),
    "unread_folder": ("I can't read one of my own notes about this backup right now, so I can't tell whether it is still safe. Keep "
                      "the folder you backed up as it is, and look again in a moment. If this keeps showing, tell the Assistant."),
    "rename_cut": ("A rename or a join of these shoots was cut off part way, so I haven't moved anything more. "
                   "Nothing is lost. Finish that rename first, then say go."),
    "busy": ("A rename or a join is still at work on this computer, or video clips are being turned upright, so the shoots "
             "stay where they are for now. "
             "Nothing was moved. Say go and I'll put them where they belong."),
    "drive_moved": ("The drive this backup is on shows up under a different name today than when its shoots started "
                    "moving, so I haven't moved anything. Eject it, plug it back in, and say go. If you renamed the drive or "
                    "the folder your shoots go in, give it its old name back first."),
    "cant_write": ("I can't write to {place} right now, so the shoots stay together in their backup folder. "
                   "Nothing was moved."),
    "queue_not_followed": ("(I couldn't bring your editing queue up to date with where this backup is now. "
                           "Say go and I'll set it right.)"),
    "kits_not_followed": ("(A post kit that uses these photos couldn't be told where they are now. If its page can't "
                          "find them, press Find my photos there, or tell the Assistant.)"),
    "cant_read_record": ("One of this backup's own records can't be read right now, so I haven't moved anything more. "
                         "Nothing is lost: every photo is in its shoot folder. Tell the Assistant."),
    "busy_record": ("One of this backup's own records is in use right now, so I haven't moved anything more. "
                    "Say go in a moment and I'll carry on."),
    "record_prev": "(this backup's list of files was damaged; I'm using the copy of it saved just before.)",
    "cant_save_record": ("I couldn't save one of this backup's own records just now, so I stopped there. Nothing is "
                         "lost: every photo is in its shoot folder. Say go and I'll carry on."),
    "cant_read_log": ("I can't read my own note of where this backup's shoots were being moved, so I haven't moved "
                      "anything more. Nothing is lost: every photo is in its shoot folder. Tell the Assistant."),
    "log_prev": ("(my newest note of this move can't be read; the one saved just before it matches where the shoot "
                 "folders are, so I'm carrying on from that one.)"),
    "plan_again": ("(my note of an earlier try at this can't be read, and no shoot folder had moved yet, "
                   "so I'm starting it again from the beginning.)"),
    "settled_again": "(the note that this backup was put away can't be read, so I'm checking it all again.)",
    "settled_note_back": "(the note that this backup was put away couldn't be read, so I wrote it again.)",
    "index_unread": ("(this backup's list of photos can't be read right now. The photos themselves are checked and where "
                     "they belong. Tell the Assistant.)"),
    "drive_refused": ("The drive wouldn't let me carry on just now ({why}), so I stopped there. Nothing is lost: every "
                      "photo is still on your drive. Check that the drive is plugged in, has room and can be written to, and say go."),
    "cards_not_followed": ("(I couldn't update my list of memory cards just now. Your photos are where they belong.)"),
}

NOT_STARTED = "not started"
EARLIER_KEPT = 12
QUEUE_SCRIPT = HERE / "edit_queue.py"
QUEUE_FOLLOW = "follow-settle"
QUEUE_FOLLOW_LIMIT = 120


def now():
    return datetime.now().isoformat(timespec="seconds")


def save_log(log_path, log):
    record_file.write_whole(log_path, log, prev=True)


def stop_plainly(e=None, words=None):
    busy = isinstance(e, record_file.Busy)
    say(words or OUR_WORDS["busy_record" if busy else "cant_read_record"])
    sys.exit(3 if busy else 1)


def settings_cant_be_read():
    try:
        import studio_file
        (getattr(studio_file, "peek", None) or studio_file.load)()
        return studio_file.CANT_READ if studio_file.cant_read() else None
    except Exception:
        return None


def log_fits(studio, log):
    try:
        session, parent, records = Path(log["session_was"]), Path(log["parent"]), Path(log["records"])
        folders = log["folders"]
        if not isinstance(folders, list) or not folders or not isinstance(log["ident"], dict):
            return False
        here, there = same_folder(studio, session / "_studio"), same_folder(studio, records)
        if not (here or there):
            return False
        down = [f for f in folders if (session / f).exists()]
        up = [f for f in folders if (parent / f).exists()]
        if set(down) & set(up) or len(down) + len(up) != len(folders):
            return False
        if log.get("status") == NOT_STARTED and up:
            return False
        if there and down:
            return False
        return True
    except (KeyError, TypeError, OSError, AttributeError):
        return False


def nothing_moved(root, studio):
    try:
        folders = shoot_folders(studio)
        return studio.name == "_studio" and bool(folders) and all((root / f).is_dir() for f in folders)
    except (OSError, KeyError, TypeError, AttributeError):
        return False


def read_log(root, studio, log_path):
    state, log = record_file.look(log_path)
    if state == "ok":
        return log, "ok"
    if state == "busy":
        stop_plainly(record_file.Busy(log_path))
    pstate, prev = record_file.look(record_file.prev_path(log_path), wait=0.3)
    if state == "missing" and pstate != "ok":
        return None, "none"
    if pstate == "ok" and log_fits(studio, prev):
        say(OUR_WORDS["log_prev"])
        return prev, "prev"
    if state == "missing":
        return None, "none"
    if nothing_moved(root, studio):
        say(OUR_WORDS["plan_again"])
        return None, "again"
    stop_plainly(words=OUR_WORDS["cant_read_log"])


class _NoLock:
    def __enter__(self):
        return True

    def __exit__(self, *exc):
        return False


def shoot_lock(skip=False):
    if skip:
        return _NoLock()
    try:
        import join_shoots
        import rename_shoot
        return join_shoots.held(wait=float(rename_shoot.RENAME_WAIT))
    except Exception:
        return _NoLock()


def keep_earlier(log):
    if log.get("problems"):
        was = list(log["problems"])
        earlier = log.setdefault("earlier", [])
        if not earlier or earlier[-1].get("problems") != was:
            earlier.append({"noted": now(), "status": log.get("status"), "problems": was})
            del earlier[:-EARLIER_KEPT]
    log["problems"] = []


def same_folder(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def not_started(log, log_path, parent, e):
    log["status"] = NOT_STARTED
    log["not_started"] = {"when": now(), "detail": str(e)}
    try:
        save_log(log_path, log)
    except OSError:
        pass
    try:
        import studio_file
        place = studio_file.place_words(parent) or parent.name
    except Exception:
        place = parent.name or str(parent)
    leave(OUR_WORDS["cant_write"].format(place=place))


def follow_queue(session_was, records):
    try:
        if QUEUE_FOLLOW not in QUEUE_SCRIPT.read_text(encoding="utf-8"):
            return None, ""
    except OSError:
        return None, ""
    quiet = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}
    try:
        r = subprocess.run([sys.executable, str(QUEUE_SCRIPT), QUEUE_FOLLOW, "--from", str(session_was), "--to", str(records)],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=QUEUE_FOLLOW_LIMIT, **quiet)
    except (OSError, subprocess.SubprocessError) as e:
        return False, e.__class__.__name__
    said = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    return r.returncode == 0, (said[-1][:300] if said else "")


def queue_follows(log, log_path, records):
    ok, said = follow_queue(log.get("session_was"), records)
    waiting = (log.get("queue_follow") or {}).get("state") == "retry"
    if (ok or ok is None) and not waiting:
        return
    if ok or ok is None:
        log.pop("queue_follow", None)
    else:
        log["queue_follow"] = {"state": "retry", "when": now(), "detail": said}
        say(OUR_WORDS["queue_not_followed"])
    try:
        save_log(log_path, log)
    except OSError:
        pass


def kits_follow(log, log_path):
    session, parent = Path(log["session_was"]), Path(log["parent"])
    waiting = (log.get("kits_follow") or {}).get("state") == "retry"
    try:
        import kit_points
        unread = list(kit_points.follow([(str(session / f), str(parent / f)) for f in log["folders"]]).get("unread") or [])
    except (Exception, SystemExit):
        return
    if not unread and not waiting:
        return
    if unread:
        log["kits_follow"] = {"state": "retry", "when": now(), "kits": unread}
        say(OUR_WORDS["kits_not_followed"])
    else:
        log.pop("kits_follow", None)
    try:
        save_log(log_path, log)
    except OSError:
        pass


def note_words(gone, saved):
    out = []
    if gone:
        n = len(gone)
        out.append(OUR_WORDS["gone"].format(n=n, is_="is" if n == 1 else "are", its="its" if n == 1 else "their"))
    if saved:
        n = len(saved)
        out.append(OUR_WORDS["saved_again"].format(n=n, was="was" if n == 1 else "were", it_is="it is" if n == 1 else "they are"))
    return out


def from_a_folder(studio):
    try:
        return (record_file.read(Path(studio) / "manifest.json")[0] or {}).get("source_kind") == "folder"
    except (OSError, AttributeError, TypeError):
        return False


def damaged_words(damaged, studio=None):
    n, key = len(damaged), "damaged"
    if studio is not None and from_a_folder(studio):
        key = "damaged_folder"
    return OUR_WORDS[key].format(n=n, s="" if n == 1 else "s", es="es" if n == 1 else "")


NAMED = 3


def missing_words(missing, studio):
    n, names = len(missing), [Path(x).name for x in missing]
    names = ", ".join(names[:NAMED]) + (f" and {n - NAMED:,} more" if n > NAMED else "")
    return OUR_WORDS["missing_folder" if from_a_folder(studio) else "missing"].format(
        n=f"{n:,}", s="" if n == 1 else "s", is_="is" if n == 1 else "are", it="it" if n == 1 else "them", names=names)


SORT_UNPROVED = ("hash mismatch after the move: ", "no hash to check against: ")
SORT_NOT_THERE = ("after the move, ", " is not there")


def unproved_in_sort(studio, unread=None):
    out = []
    for p in _record(Path(studio) / "sort-log.json", unread).get("problems") or []:
        p = str(p)
        if p.startswith(SORT_UNPROVED):
            out.append(p.split(": ", 1)[1])
        elif p.startswith(SORT_NOT_THERE[0]) and p.endswith(SORT_NOT_THERE[1]):
            out.append(p[len(SORT_NOT_THERE[0]):-len(SORT_NOT_THERE[1])])
    return out


DAMAGE_FOUND = "damage-found.json"
READ_AGAIN_MOST = 500 * 1024 * 1024
READ_AGAIN_SECONDS = 8.0
KEEP_SECONDS = 5.0
NOT_WHERE = "not where it should be after the move: "
RENAME_FAILED = ("could not verify ", "hash mismatch after the rename: ", "no hash to check against: ")
JOIN_FAILED = ("not the same file after the join: ", "no hash to check against: ")
NOT_THERE_NOW = (("after the rename, ", " is not there", "to"), ("after the join, ", " is not there", "to"), ("missing: ", "", "from"))
_FOUND, _READ, _KEEP = {}, {}, {}


def _stamp(path):
    try:
        st = os.stat(path)
        return st.st_mtime_ns, st.st_size, st.st_ino
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return "can't be asked"


def _record(path, unread=None):
    state, obj = record_file.look(path, wait=0.3)
    if record_file.cant_read(state):
        obj = record_file.look(record_file.prev_path(path), wait=0)[1]
        if unread is not None and (state == "busy" or obj is None):
            unread.append(Path(path).name)
    return obj or {}


def _record_or_stop(path):
    unread = []
    obj = _record(path, unread)
    if unread:
        raise record_file.Unreadable(path)
    return obj


def note_found(studio, files):
    try:
        path = Path(studio) / DAMAGE_FOUND
        was = _record_or_stop(path).get("files") or []
        new = [f for f in files if f not in was]
        if new:
            record_file.write_whole(path, {"files": was + new, "when": now()})
    except (OSError, TypeError, AttributeError):
        pass


def _settled(studio, unread, not_read):
    obj = _record(studio / "settled.json", not_read)
    if not_read:
        log = record_file.look(studio / "settle-log.json", wait=0.3)[1] or {}
        if log.get("status") == "done":
            return log.get("notes") or {}
        unread += not_read
    return obj


def _found_since(studio, unread):
    names = ("settled.json", "rename-log.json", "join-log.json", "clip-rotations.json", DAMAGE_FOUND)
    key = tuple(_stamp(studio / n) for n in names)
    was = _FOUND.get(str(studio))
    if was and was[0] == key:
        return was[1]
    stood_in = []
    out = [("missing", rel, None) for rel in (_settled(studio, unread, stood_in) if key[0] else {}).get("gone") or []]

    def failed(moves, lines, starts):
        for q in map(str, lines):
            kind, side, at = "damaged", "to", next((q[len(x):] for x in starts if q.startswith(x)), None)
            if at is None:
                kind = "missing"
                side, at = next(((s, q[len(a):len(q) - len(z)]) for a, z, s in NOT_THERE_NOW if q.startswith(a) and q.endswith(z)), ("to", None))
            m = next((m for m in moves or [] if isinstance(m, dict) and m.get(side) == at and not m.get("phantom")), None) if at else None
            if m and m.get("original"):
                out.append((kind, at, m["original"]))

    def lost(moves):
        out.extend(("missing", m["from"], m["original"]) for m in moves or [] if isinstance(m, dict) and m.get("gone")
                   and not m.get("gone_since") and not m.get("phantom") and m.get("original") and m.get("from"))

    for e in (_record(studio / "rename-log.json", unread) if key[1] else {}).get("renames") or []:
        if isinstance(e, dict):
            failed(e.get("moves"), list(e.get("problems") or []) + [x.get("problem") for x in e.get("stood") or [] if isinstance(x, dict)
                                                                     and x.get("how") == "no longer there"], RENAME_FAILED)
            lost(e.get("moves"))
    for e in (_record(studio / "join-log.json", unread) if key[2] else {}).get("joins") or []:
        if isinstance(e, dict):
            failed(e.get("moves"), e.get("problems") or [], JOIN_FAILED)
            failed([m for m in e.get("moves") or [] if isinstance(m, dict) and m.get("gone")], e.get("problems_were") or [], JOIN_FAILED)
            lost(e.get("moves"))
    for t in (_record(studio / "clip-rotations.json", unread) if key[3] else {}).get("turns") or []:
        if isinstance(t, dict) and t.get("original") and (t.get("problem") in clips.NOT_THE_COPY or t.get("why") in clips.NOT_THE_COPY):
            out.append(("damaged", t.get("file") or t["original"], t["original"]))
    for name in (_record(studio / DAMAGE_FOUND, unread) if key[4] else {}).get("files") or []:
        out.append(("damaged", str(name), str(name)))
    if unread or stood_in:
        return out
    if len(_FOUND) > 2000:
        _FOUND.clear()
    _FOUND[str(studio)] = (key, out)
    return out


def _still_unsettled(studio, unread):
    if (studio / "settled.json").exists():
        return [], []
    log = _record(studio / "settle-log.json", unread)
    damaged = list(log.get("damaged") or [])
    damaged += [f for f in unproved_in_sort(studio, unread) if f not in damaged]
    missing = [str(p)[len(NOT_WHERE):] for p in log.get("problems") or [] if str(p).startswith(NOT_WHERE)]
    lost = [f for f in log.get("folders") or [] if any(str(p).startswith(f"{f}: both or neither of ") for p in log.get("problems") or [])]
    if lost and Path(str(log.get("parent"))).is_dir():
        here = [Path(log[k]) for k in ("session_was", "parent") if log.get(k)]
        missing += [rel for rel in log.get("ident") or {} if Path(rel).parts[0] in lost and not any(os.path.lexists(p / rel) for p in here)]
    return damaged, missing


def _names_of(studio, on_list):
    out, at = {}, {}
    for m in _record_or_stop(studio / "sort-log.json").get("moves") or []:
        if m.get("from") and m.get("to"):
            at[on_list(m["from"]) or m["from"]] = m["to"]
    for p in _record_or_stop(studio / "index.json").get("photos") or []:
        if p.get("file"):
            at.setdefault(on_list(p.get("original") or p["file"]) or p.get("original") or p["file"], p["file"])
    for k, rel in at.items():
        out.setdefault(Path(rel).as_posix(), set()).add(k)
    for _done, moves, _staging in later_moves(studio, ""):
        for k, rel in at.items():
            if rel in moves:
                at[k] = moves[rel]
                out.setdefault(moves[rel], set()).add(k)
    return out


def _look_now(studio, found):
    import rename_shoot
    import second_copy
    manifest = record_file.read(studio / "manifest.json")[0] or {}
    files = manifest["files"]
    root = Path(locate(studio)[0])
    on_list = clips.spelled_on_list(files)
    names, asked = None, {}
    for kind, rel, key in found:
        if key is None:
            names = _names_of(studio, on_list) if names is None else names
            for k in names.get(rel) or ():
                asked.setdefault(k, (kind, rel))
        else:
            asked.setdefault(on_list(key) or key, (kind, rel))
    asked = {k: v for k, v in asked.items() if k in files}
    if not asked:
        return [], []
    view = second_copy.main_view(root, studio, list(files))
    owner = {Path(p["file"]).as_posix(): on_list(p.get("original") or p["file"]) for p in _record_or_stop(studio / "index.json").get("photos") or [] if p.get("file")}
    until, damaged, missing = time.monotonic() + READ_AGAIN_SECONDS, [], []
    try:
        finished = int(datetime.fromisoformat(str(manifest.get("finished"))).timestamp() * 1e9)
    except (ValueError, OverflowError, OSError):
        finished = 1 << 62
    for key, (kind, rel) in asked.items():
        want, there, good = files[key], False, False
        spots = [root / x for x in view["places"].get(key) or [] if owner.get(Path(x).as_posix()) in (None, key)]
        for at in dict.fromkeys(spots + [studio / "from-the-card" / Path(*key.split("/")), root / Path(*key.split("/"))]):
            try:
                st = os.stat(at)
            except OSError:
                continue
            there = True
            if st.st_size == want.get("size") and want.get("sha256"):
                k = (str(at), st.st_ino, st.st_size, st.st_mtime_ns)
                if k not in _READ and st.st_size <= READ_AGAIN_MOST and time.monotonic() < until:
                    try:
                        _READ[k] = sha256_of(at)
                    except OSError:
                        pass
                good = _READ.get(k) == want["sha256"]
            good = good or looks_edited(at, st, [0, want.get("size") or 0, rename_shoot.sorted_at(studio).get(key) or finished])
            if good:
                break
        if not good:
            (damaged if there else missing).append(rel)
    return damaged, missing


def keep_card(studio):
    out, unread = {"damaged": [], "missing": [], "line": "", "unread": False}, []
    try:
        studio = Path(studio)
        damaged, missing = _still_unsettled(studio, unread)
        found = _found_since(studio, unread)
        if found:
            was = _KEEP.get(str(studio))
            if was and was[0] is found and time.monotonic() - was[1] < KEEP_SECONDS:
                now_bad, now_gone = was[2]
            else:
                try:
                    now_bad, now_gone = _look_now(studio, found)
                except (Exception, SystemExit):
                    now_bad = [rel for kind, rel, _ in found if kind == "damaged"]
                    now_gone = [rel for kind, rel, _ in found if kind == "missing"]
                _KEEP[str(studio)] = (found, time.monotonic(), (now_bad, now_gone))
            damaged += [x for x in dict.fromkeys(now_bad) if x not in damaged]
            missing += [x for x in dict.fromkeys(now_gone) if x not in missing]
        out.update(damaged=damaged, missing=missing,
                   line=" ".join(([damaged_words(damaged, studio)] if damaged else []) + ([missing_words(missing, studio)] if missing else [])))
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        unread.append("one of them")
    if unread and not out["line"]:
        out.update(unread=True, line=OUR_WORDS["unread_folder" if from_a_folder(studio) else "unread"])
    return out


def settled_notes(studio):
    try:
        d = record_file.look(Path(studio) / "settled.json")[1] or {}
        gone, saved = list(d.get("gone") or []), list(d.get("saved_again") or [])
    except (OSError, ValueError, AttributeError, TypeError):
        gone, saved = [], []
    keep = keep_card(studio)
    quiet = [] if keep["missing"] else gone
    return {"gone": gone, "saved_again": saved, "damaged": keep["damaged"], "missing": keep["missing"], "keep": keep["line"],
            "words": note_words(quiet, saved) + ([keep["line"]] if keep["line"] else [])}


def stopped(log, log_path, e, words):
    log.setdefault("stops", []).append({"when": datetime.now().isoformat(timespec="seconds"), "status": log.get("status"),
                                        "file": e.src, "detail": str(e)})
    save_log(log_path, log)
    what = "take down the empty folder" if e.src == e.dst else "move"
    say(f"Stopped part way: the {this_computer.COMPUTER} would not {what} {Path(e.src).name} ({e.cause}). "
        "Every move so far is in settle-log.json.")
    say(words)
    sys.exit(1)


def too_long(session, studio, parent, records, folders, ident):
    theirs = [(parent / f, True) for f in folders] + [(parent / rel, False) for rel in ident]
    own = [(records, True)]
    for dirpath, _, names in os.walk(studio):
        here = records / Path(dirpath).relative_to(studio)
        own.append((here, True))
        own += [(here / n, False) for n in names]
    own += [(records / "from-the-card" / x.name, False) for x in session.iterdir()
            if x.is_file() and this_computer.housekeeping_file(x.name)]
    return ([str(p) for p, folder in theirs if this_computer.path_too_long(p, folder=folder)]
            + [str(p) for p, folder in own if this_computer.records_path_too_long(p, folder=folder)])


def shoot_folders(studio):
    index = record_file.read(studio / "index.json", prev=False, missing={})[0]
    tops = {Path(p["file"]).parts[0] for p in index["photos"] if p.get("original") and len(Path(p["file"]).parts) > 1}
    return sorted(tops)


def identity(root, folders):
    out = {}
    for name in folders:
        for dirpath, _, files in os.walk(root / name):
            for fn in files:
                if this_computer.housekeeping_file(fn):
                    continue
                p = Path(dirpath) / fn
                st = os.stat(p)
                out[p.relative_to(root).as_posix()] = [st.st_ino, st.st_size, st.st_mtime_ns]
    return out


def sha256_of(path, chunk=4 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def list_covers(records, m):
    try:
        files = m.get("files") or {}
        if not m.get("finished") or not files:
            return False
        have = {}
        for k, v in files.items():
            have.setdefault(this_computer.name_key(str(k).replace("\\", "/") if this_computer.WINDOWS else k), []).append(v)
        photos = (record_file.read(Path(records) / "index.json", prev=False)[0] or {}).get("photos") or []
        moves = (record_file.read(Path(records) / "sort-log.json", prev=False, missing={})[0] or {}).get("moves") or []
        asked = [(x.get("original") or x.get("file"), x.get("sha256")) for x in photos] + [(x.get("from"), None) for x in moves]
        for rel, digest in asked:
            got = have.get(this_computer.name_key(rel)) or []
            if not got or (digest and not any(v.get("sha256") == digest for v in got)):
                return False
        return True
    except (OSError, AttributeError, TypeError):
        return False


def backup_hashes(records, strict=False):
    try:
        listed, how = record_file.read(records / "manifest.json", missing={})
        if how == "prev" and not list_covers(records, listed):
            raise record_file.Unreadable(records / "manifest.json", "its version before is not the whole list")
        files = (listed or {}).get("files", {})
        photos = (record_file.read(records / "index.json", prev=False, missing={})[0] or {}).get("photos", [])
    except record_file.Unreadable:
        if strict:
            raise
        return {}
    except (OSError, ValueError):
        return {}
    on_list = clips.spelled_on_list(files)
    out = {}
    for p in photos:
        orig = p.get("original") or p.get("file")
        rec = files.get(orig) or {}
        if not rec and this_computer.WINDOWS:
            rec = files.get(str(orig).replace("/", "\\")) or {}
        if not rec and orig:
            rec = files.get(on_list(orig)) or {}
        if rec.get("sha256"):
            out[Path(p["file"]).as_posix()] = rec["sha256"]
    return out


def moves_log(studio, name):
    path = Path(studio) / name
    state, obj = record_file.look(path)
    if state == "ok":
        return obj
    if state == "busy":
        raise record_file.Busy(path)
    if state == "missing" and record_file.look(record_file.prev_path(path), wait=0.3)[0] == "missing":
        return {}
    try:
        import join_shoots
        import rename_shoot
        its = rename_shoot if name == rename_shoot.LOG else join_shoots
        return its.the_log(studio, locate(studio)[0], look_only=True) or {}
    except (Exception, SystemExit):
        raise record_file.Unreadable(path)


def gates(studio):
    log, how = record_file.read(studio / "sort-log.json", prev=False)
    if how == "missing":
        return "the photos have not been sorted yet"
    if log.get("problems"):
        return "the sort reported problems"
    if log.get("verified", 0) < len(log.get("moves", [])):
        return "not every sorted photo has been checked"
    renames = moves_log(studio, "rename-log.json").get("renames") or []
    for e in renames:
        if not e.get("finished") or e.get("problems"):
            return "a rename is unfinished or had problems"
    if renames and standing(studio):
        return "a rename is unfinished or had problems"
    for e in moves_log(studio, "join-log.json").get("joins") or []:
        if not e.get("finished") or e.get("problems"):
            return "a join of two shoots is unfinished or had problems"
    return None


def standing(studio):
    try:
        import rename_shoot
        ask = getattr(rename_shoot, "standing", None)
        if not callable(ask):
            return None
        got = ask(studio)
    except (Exception, SystemExit):
        return None
    if got is None:
        return None
    return list(got) if isinstance(got, (list, tuple)) else [got]


def plan(session, studio):
    parent = session.parent
    try:
        why = gates(studio)
        folders = None if why else shoot_folders(studio)
        known = None if why else backup_hashes(studio, strict=True)
    except record_file.Unreadable as e:
        stop_plainly(e)
    if why:
        leave(why)
    if not folders:
        leave("no shoot folders found")
    extras, hidden = [], []
    shoots_here = set(folders) if this_computer.WINDOWS else {unicodedata.normalize("NFC", f) for f in folders}
    for x in session.iterdir():
        if x.name == "_studio" or (x.name if this_computer.WINDOWS else unicodedata.normalize("NFC", x.name)) in shoots_here:
            continue
        (hidden if this_computer.housekeeping_file(x.name) and x.is_file() else extras).append(x.name)
    if extras:
        leave(f"there is something else in {session.name}: {', '.join(extras[:5])}")
    clash = [f for f in folders if (parent / f).exists()]
    if clash:
        leave(f"a folder called {clash[0]} is already in {parent.name or parent}")
    if os.stat(session).st_dev != os.stat(parent).st_dev:
        leave("the day folder is on a different drive from its parent")
    records = parent / RECORDS / session.name
    n = 2
    while records.exists():
        records = parent / RECORDS / f"{session.name} {n}"
        n += 1
    ident = identity(session, folders)
    long = too_long(session, studio, parent, records, folders, ident)
    if long:
        say(f"  too long for this {this_computer.COMPUTER}: {long[0]}" + (f" (and {len(long) - 1} more)" if len(long) > 1 else ""))
        leave(f"a photo's new place would be longer than this {this_computer.COMPUTER} allows (260 characters, counting "
              "the drive and every folder on the way), so the shoots stay together in the day folder")
    extra = {}
    for rel in ident:
        if rel not in known:
            try:
                extra[rel] = sha256_of(session / rel)
            except OSError:
                pass
    return {"session_was": str(session), "parent": str(parent), "records": str(records), "folders": folders,
            "hidden_files": hidden, "ident": ident, "extra_hash": extra, "status": "planned",
            "started": datetime.now().isoformat(timespec="seconds"), "problems": []}


def rmdir_any_spelling(path):
    try:
        return this_computer.rmdir(path)
    except FileNotFoundError:
        if this_computer.WINDOWS:
            raise
        for form in ("NFC", "NFD"):
            other = unicodedata.normalize(form, str(path))
            if other != str(path):
                try:
                    return this_computer.rmdir(other)
                except FileNotFoundError:
                    pass
        raise


def take_down_day_folder(session, records):
    for x in list(session.iterdir()):
        if x.is_file() and this_computer.housekeeping_file(x.name):
            dst = records / "from-the-card" / x.name
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                this_computer.rename(x, dst)
    rmdir_any_spelling(session)


DAY_FOLDER_LEFT = ("Everything is in its place and checked. One empty folder, {name}, is still there because a folder "
                   "window has it open. It holds nothing now, so you can delete it whenever you like.")


SAVED_OVER = {".jpg", ".jpeg", ".tif", ".tiff", ".psd", ".psb", ".dng", ".png", ".heic", ".heif"}


def looks_edited(path, st, was):
    kind = Path(path).suffix.lower()
    if st.st_size == 0 or st.st_mtime_ns <= was[2] or (kind != ".xmp" and kind not in SAVED_OVER):
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(16)
            f.seek(max(0, st.st_size - 4096))
            tail = f.read()
    except OSError:
        return False
    if not tail.strip(b"\0"):
        return False
    if kind == ".xmp":
        return head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<") and tail.rstrip(b"\0 \t\r\n").endswith(b">")
    if kind in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in tail
    if kind == ".png":
        return head.startswith(b"\x89PNG") and b"IEND" in tail
    if st.st_size < was[1]:
        return False
    if kind in (".heic", ".heif"):
        return head[4:8] == b"ftyp"
    if kind in (".psd", ".psb"):
        return head.startswith(b"8BPS")
    return head[:4] in (b"II*\0", b"MM\0*", b"II+\0", b"MM\0+")


def finish(log, log_path):
    session, parent, records = Path(log["session_was"]), Path(log["parent"]), Path(log["records"])
    studio_now = session / "_studio"
    log["problems"] = []
    log.pop("day_folder_left", None)
    if studio_now.exists() and not records.exists():
        try:
            m, how = record_file.read(studio_now / "manifest.json")
            if how == "missing" or (how == "prev" and not list_covers(studio_now, m)):
                raise record_file.Unreadable(studio_now / "manifest.json", "not there, or its version before is not the whole list")
        except record_file.Unreadable as e:
            stop_plainly(e)
        if how == "prev":
            say(OUR_WORDS["record_prev"])
        m.setdefault("dest_was", m.get("dest"))
        m["dest"] = str(parent)
        try:
            record_file.write_whole(studio_now / "manifest.json", m, prev=True)
        except record_file.Busy as e:
            stop_plainly(e)
        except OSError:
            stop_plainly(words=OUR_WORDS["cant_save_record"])
        records.parent.mkdir(parents=True, exist_ok=True)
        if this_computer.WINDOWS:
            this_computer.hide(records.parent)
        log["status"] = "records moving"
        save_log(log_path, log)
        try:
            this_computer.rename(studio_now, records)
        except this_computer.HeldOpen as e:
            stopped(log, log_path, e, RECORDS_HELD)
    log_path = records / "settle-log.json"
    if session.exists():
        try:
            take_down_day_folder(session, records)
        except this_computer.HeldOpen as e:
            log["day_folder_left"] = {"when": datetime.now().isoformat(timespec="seconds"), "detail": str(e)}
        except OSError:
            left = [x.name for x in session.iterdir()]
            log["problems"].append(f"the day folder still has something in it, so it stays: {', '.join(left[:5])}")
    checked = hashed = 0
    hashes = None
    gone, saved_again, damaged = [], [], []
    place_there = parent.is_dir()
    for rel, want in log["ident"].items():
        if this_computer.housekeeping_file(Path(rel).name):
            continue
        p = parent / rel
        try:
            st = os.stat(p)
        except (FileNotFoundError, NotADirectoryError):
            if place_there:
                gone.append(rel)
            else:
                log["problems"].append(f"not where it should be after the move: {rel}")
            continue
        except OSError:
            log["problems"].append(f"not where it should be after the move: {rel}")
            continue
        if [st.st_ino, st.st_size, st.st_mtime_ns] != want or not want[0]:
            if hashes is None:
                hashes = dict(backup_hashes(records), **log.get("extra_hash", {}))
            want_hash = hashes.get(rel)
            try:
                same = bool(want_hash) and st.st_size == want[1] and sha256_of(p) == want_hash
            except OSError:
                same = False
            if not same:
                if looks_edited(p, st, want):
                    saved_again.append(rel)
                    continue
                damaged.append(rel)
                log["problems"].append(f"not the same file after the move: {rel}" if want_hash
                                       else f"could not prove it is the same file after the move (no hash on record): {rel}")
                continue
            hashed += 1
        checked += 1
    if gone and not records.is_dir():
        log["problems"] += [f"not where it should be after the move: {rel}" for rel in gone]
        gone = []
    log["checked"] = checked
    log["checked_by_reading"] = hashed
    log.pop("notes", None)
    log.pop("damaged", None)
    if damaged:
        log["damaged"] = damaged
    if gone or saved_again:
        log["notes"] = {"gone": gone, "saved_again": saved_again}
    log["status"] = "done" if not log["problems"] else "done with problems"
    log["finished"] = datetime.now().isoformat(timespec="seconds")
    if not log["problems"]:
        for k in ("kits_follow", "queue_follow"):
            log.setdefault(k, {"state": "retry", "when": log["finished"]})
    save_log(log_path, log)
    if not log["problems"]:
        record_file.write_whole(records / "settled.json", settled_note(log), prev=True)
        if not cards_follow(log["session_was"], records):
            say(OUR_WORDS["cards_not_followed"])
    return records, checked


def settled_note(log):
    note = {"session_was": log["session_was"], "folders": log["folders"], "when": log["finished"], "checked": log["checked"]}
    for k in ("gone", "saved_again"):
        if (log.get("notes") or {}).get(k):
            note[k] = log["notes"][k]
    return note


def later_moves(studio, since):
    out = []
    for name, key in (("rename-log.json", "renames"), ("join-log.json", "joins")):
        for e in moves_log(studio, name).get(key) or []:
            when = str(e.get("started") or e.get("planned") or "")
            if when >= str(since or ""):
                moves = {m["from"]: m["to"] for m in e.get("moves") or [] if m.get("from") and m.get("to") and not m.get("phantom")}
                out.append((when, bool(e.get("finished")), moves, e.get("staging")))
    return [x[1:] for x in sorted(out, key=lambda x: x[0])]


def follow_names(log, studio):
    steps = later_moves(studio, log.get("started"))
    if not steps:
        return False
    session, parent = Path(log["session_was"]), Path(log["parent"])

    def find(rel):
        for root in (session, parent):
            try:
                return os.stat(root / rel)
            except OSError:
                pass
        return None

    def names(rel):
        seen = [rel]
        for _done, moves, staging in steps:
            for r in list(seen):
                if r in moves:
                    to = moves[r]
                    rest = Path(*Path(r).parts[1:])
                    seen += [(Path(staging) / Path(*Path(to).parts[1:])).as_posix()] if staging else []
                    seen += [(Path(Path(to).parts[0]) / rest).as_posix(), to]
        return [x for x in dict.fromkeys(reversed(seen)) if x != rel]

    halfway = {r for done, moves, _s in steps if not done for r in moves}
    ident, extra, changed = {}, {}, False
    for rel, want in log["ident"].items():
        old = find(rel)
        now_at = rel
        for r in names(rel):
            st = find(r)
            if st is not None and (old is None or (want[0] and [st.st_ino, st.st_size, st.st_mtime_ns] == want)):
                now_at = r
                break
        if halfway and (find(now_at) is None or now_at != rel) and ({rel, now_at} | set(names(rel))) & halfway:
            say(OUR_WORDS["rename_cut"])
            sys.exit(1)
        ident[now_at] = want
        if rel in (log.get("extra_hash") or {}):
            extra[now_at] = log["extra_hash"][rel]
        changed = changed or now_at != rel
    folders = []
    for f in log["folders"]:
        to = [Path(b).parts[0] for a, b in zip(log["ident"], ident) if Path(a).parts[0] == f and Path(b).parts[0] != f]
        gone_from = find(f) is None or any(same_folder(r / f, r / t) for r in (session, parent) for t in to)
        folders += ([] if to and gone_from else [f]) + to
    if not changed or len(ident) != len(log["ident"]):
        return False
    log["followed"] = {"when": now(), "folders_were": log["folders"]}
    log["ident"], log["folders"] = ident, list(dict.fromkeys(folders))
    if log.get("extra_hash"):
        log["extra_hash"] = extra
    return True


def cards_follow(session_was, records):
    try:
        import cards
        if callable(getattr(cards, "repoint", None)):
            cards.repoint(str(session_was), str(records))
            how = getattr(cards, "state", None)
            if callable(how) and how() == "unreadable":
                return False
            return not any(this_computer.same_place(s.get("folder") or "", session_was)
                           for entry in (cards.load().get("cards") or {}).values() for s in entry.get("sessions") or [])
        if record_file.cant_read(record_file.look(cards.LEDGER)[0]):
            return False
        ledger = cards.load()
        for entry in ledger.get("cards", {}).values():
            for s in entry.get("sessions", []):
                if this_computer.same_place(s.get("folder") or "", session_was):
                    s["folder"] = str(records)
        cards.save(ledger)
        return True
    except Exception:
        return False


def already(root, studio, quiet=False):
    sstate, sdone = record_file.look(studio / "settled.json")
    if sstate == "damaged":
        log = record_file.look(studio / "settle-log.json")[1] or {}
        try:
            if log.get("status") != "done" or log.get("problems") or studio.name == "_studio":
                raise KeyError("status")
            sdone = settled_note(log)
            record_file.write_whole(studio / "settled.json", sdone, prev=True)
            say(OUR_WORDS["settled_note_back"])
        except (OSError, KeyError, TypeError, AttributeError):
            if not quiet:
                say(OUR_WORDS["settled_again"])
            return False
    elif sstate == "missing":
        return False
    say(f"Already settled: the shoots are in {root}.")
    try:
        was = Path((sdone or {})["session_was"])
        if was.is_dir() and was.parent == root and all(x.is_file() and this_computer.housekeeping_file(x.name)
                                                       for x in was.iterdir()):
            take_down_day_folder(was, studio)
            say(f"The empty folder {was.name} is gone now.")
    except (OSError, ValueError, KeyError):
        pass
    try:
        done = record_file.look(studio / "settle-log.json")[1] or {}
        if (done.get("queue_follow") or {}).get("state") == "retry":
            queue_follows(done, studio / "settle-log.json", studio)
        if (done.get("kits_follow") or {}).get("state") == "retry":
            kits_follow(done, studio / "settle-log.json")
    except (OSError, ValueError, AttributeError):
        pass
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session", help="the day folder (or where it was)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    root, studio = locate(a.session)
    if already(root, studio):
        return
    cant = settings_cant_be_read()
    if cant:
        say(cant)
        sys.exit(1)
    log_path = studio / "settle-log.json"
    with shoot_lock(skip=a.dry_run and not log_path.exists() and not record_file.prev_path(log_path).exists()) as got:
        if not got:
            say(OUR_WORDS["busy"])
            sys.exit(3)
        try:
            root, studio = locate(a.session)
        except SystemExit:
            root, studio = locate(root)
        if already(root, studio, quiet=True):
            return
        log_path = studio / "settle-log.json"
        done = work(a, root, studio, log_path)
    if done is None:
        return
    log, records, checked = done
    session, parent = Path(log["session_was"]), Path(log["parent"])
    say(f"Settled. {len(log['folders'])} shoot folders in {parent}, {checked:,} files checked, nothing overwritten.")
    for line in note_words(*[(log.get("notes") or {}).get(k) or [] for k in ("gone", "saved_again")]):
        say(line)
    try:
        import second_copy
        got = second_copy.follow(records)
        if got.get("words"):
            say(got["words"])
    except Exception:
        pass
    kits_follow(log, records / "settle-log.json")
    queue_follows(log, records / "settle-log.json", records)
    if log.get("day_folder_left"):
        say(DAY_FOLDER_LEFT.format(name=session.name))


def work(a, root, studio, log_path):
    earlier = []
    log, _how = read_log(root, studio, log_path)
    if log is not None:
        if log.get("status") == NOT_STARTED:
            earlier = list(log.get("earlier") or []) + [dict(log.get("not_started") or {}, status=NOT_STARTED)]
            log = None
    if log is not None:
        say("Finishing a settle that was cut off.")
        if not (same_folder(studio, Path(log["session_was"]) / "_studio") or same_folder(studio, log["records"])):
            say(OUR_WORDS["drive_moved"])
            sys.exit(1)
        if a.dry_run:
            say("Dry run. Running this without --dry-run finishes it. Nothing moved.")
            return None
        if log.get("status") == "planned":
            try:
                backup_hashes(studio, strict=True)
            except record_file.Unreadable as e:
                stop_plainly(e)
        elif record_file.cant_read(record_file.look(studio / "index.json", wait=0.3)[0]):
            say(OUR_WORDS["index_unread"])
        keep_earlier(log)
        try:
            if follow_names(log, studio):
                save_log(log_path, log)
        except record_file.Unreadable as e:
            if not all(any((Path(log[k]) / rel).exists() for k in ("session_was", "parent")) for rel in log["ident"]):
                stop_plainly(e)
        except OSError:
            stop_plainly(words=OUR_WORDS["cant_save_record"])
    else:
        if studio.name != "_studio":
            sys.exit("STOP: these records were moved without a settle log; will not guess.")
        log = plan(root, studio)
        if earlier:
            log["earlier"] = earlier[-EARLIER_KEPT:]
        session, parent = root, root.parent
        say(f"Moving {len(log['folders'])} shoot folder{'s' if len(log['folders']) != 1 else ''} into {parent}:")
        for f in log["folders"]:
            say(f"  {f}")
        say(f"  ({len(log['ident']):,} files; the day folder {session.name} goes once it is empty)")
        if a.dry_run:
            say("Dry run. Nothing moved.")
            return None
        try:
            save_log(log_path, log)
        except record_file.Busy as e:
            stop_plainly(e)
        except OSError as e:
            not_started(log, log_path, parent, e)

    session, parent = Path(log["session_was"]), Path(log["parent"])
    if log["status"] == "planned":
        up = 0
        try:
            for f in log["folders"]:
                src, dst = session / f, parent / f
                if src.exists() and not dst.exists():
                    try:
                        this_computer.rename(src, dst)
                    except this_computer.HeldOpen:
                        raise
                    except OSError as e:
                        if up:
                            raise
                        not_started(log, log_path, parent, e)
                    up += 1
                elif dst.exists() and not src.exists():
                    up += 1
                    continue
                else:
                    log["problems"].append(f"{f}: both or neither of {src} and {dst} exist; left as they are")
        except this_computer.HeldOpen as e:
            stopped(log, log_path, e, this_computer.HeldOpen.words)
        if log["problems"]:
            save_log(log_path, log)
            say("STOP:")
            for p in log["problems"]:
                say(f"  - {p}")
            sys.exit(1)
        log["status"] = "folders moved"
        save_log(log_path, log)

    records, checked = finish(log, log_path)
    if log["problems"]:
        say("PROBLEMS (every move is in settle-log.json):")
        for p in log["problems"][:10]:
            say(f"  - {p}")
        if log.get("damaged"):
            say(damaged_words(log["damaged"], records))
        sys.exit(1)
    return log, records, checked


def drive_said_no(e):
    why = {errno.ENOSPC: "it is full", errno.EROFS: "it can only be read right now", errno.EIO: "it had trouble reading or writing",
           errno.EACCES: "it isn't letting me change anything", errno.EPERM: "it isn't letting me change anything", errno.ENXIO: "it stopped answering",
           errno.ENODEV: "it stopped answering"}
    if getattr(errno, "EDQUOT", None):
        why[errno.EDQUOT] = "it is full"
    if isinstance(e, this_computer.HeldOpen):
        return e.words
    said = why.get(e.errno)
    return OUR_WORDS["drive_refused"].format(why=said) if said else None


if __name__ == "__main__":
    try:
        main()
    except OSError as e:
        line = drive_said_no(e)
        if not line:
            raise
        say(line)
        sys.exit(1)
