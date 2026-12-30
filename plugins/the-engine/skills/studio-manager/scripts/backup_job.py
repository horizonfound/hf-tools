#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup_lock
import this_computer

HOME = backup_lock.HOME
JOB = backup_lock.JOB
PROGRESS = HOME / "backup-progress.json"
START_LOCK = HOME / "backup-job.start.lock"
STARTING_SECONDS = 30
QUIET_COPY_SECONDS = 300
QUIET_SORT_SECONDS = 1500
QUIET_SECOND_SECONDS = 600
RERUNS = 1


def _for_tests(name, default=None):
    v = os.environ.get(f"STUDIO_BACKUP_JOB_{name}_FOR_TESTS")
    try:
        return float(v) if v not in (None, "") else default
    except ValueError:
        return default

OUR_WORDS = {
    "busy": backup_lock.BUSY,
    "no_source": "I can't see that memory card or folder any more. Is it still there?",
    "no_card": "I can't see that memory card any more. Is it still in?",
    "no_folder": "I can't see that folder any more.",
    "no_dest": "I can't see the folder your photos go in. Is the drive plugged in?",
    "no_second": "I can't see the drive for your second copy. Is it plugged in?",
    "no_with": "I can't find the backup this card goes with any more. Is its drive plugged in?",
    "cant_start": "I couldn't start the backup. Nothing was copied. Try again in a moment.",
    "died": "The backup stopped before it finished. Nothing is lost: press Try again and it picks up where it left off.",
    "quiet": ("Your memory card or your drive has stopped answering, so I stopped the backup. Nothing on your card was "
              "changed, and what was already copied is kept. Check the card and the drive, then press Try again."),
    "problem": "The backup stopped with a problem. Nothing on your card was changed. See the report for what it found.",
    "stopped": "The backup stopped before it started copying. Nothing was changed.",
    "already": "This card was already backed up, so there was nothing to copy.",
    "empty_card": "There is nothing on this card to back up. Nothing was copied, and nothing on it was changed.",
    "empty_folder": "There is nothing in this folder to back up. Nothing was copied, and nothing in it was changed.",
    "second_missed": "Your photos are backed up and checked. The second copy isn't made yet: {why}",
    "second_plain": "Your photos are backed up and checked. The second copy isn't finished: use Make a second copy on the report to carry on.",
    "aside_undated": "{n} with no date could not be sorted into a shoot. Copied and checked, and kept with the backup's records.",
    "aside_other": "{n} not a photo or a video clip ({kinds}) {was} copied and checked, and set aside with the backup's records, not in a shoot's folder. Nothing was deleted. Ask the Assistant where {it}.",
    "unsorted": ("Nothing here has a date the Assistant can read, so it could not be sorted into shoots. All {n} are copied "
                 "and checked, and kept together in one folder: {folder}."),
    "still_going": ("The backup was interrupted, and one of its steps is still at work by itself. Nothing is lost. "
                    "Give it a few minutes, then press Try again."),
    "other_card": ("The card in the reader isn't the one whose backup stopped. Put that card back in and press "
                   "Try again, or start a new backup for this one."),
    "quiet_chat": "Or say \"backup now\" to the Assistant: it carries this backup on, however long one file takes.",
    "waiting": "This card's backup is waiting on the Assistant. Say \"backup now\" to the Assistant and it will finish it.",
    "waiting_folder": "This folder's backup is waiting on the Assistant. Say \"backup now\" to the Assistant and it will finish it.",
    "problem_no_report": "The backup stopped with a problem. Nothing on your card was changed. Press Try again.",
    "unlisted": "Keep the card: not everything on it could be read.",
    "unlisted_folder": "Not everything in the folder could be read. The report names what was left out.",
    "already_unlisted": "This card was backed up before, as far as it could be read, so nothing was copied again.",
    "already_unlisted_folder": "This folder was backed up before, as far as it could be read, so nothing was copied again.",
    "aside_unknown": "{n} of a kind the Assistant can't show ({kinds}) {was} copied and checked, and set aside with the backup's records, not in a shoot's folder. Nothing was deleted. Ask the Assistant where {it}.",
}

WHOLE_BUT = "The backup itself is whole"
SETTLE_SAYS = ("busy", "drive_moved", "rename_cut", "busy_record", "cant_read_record", "cant_save_record", "cant_read_log")

SAYS = {
    "safe": "This card is already safe",
    "settled": "This backup is finished and settled",
    "damaged": "This card was backed up, but",
    "cant_tell": "I can't tell whether this card is already backed up",
    "join": "A rename or join of this backup has to finish first",
    "unlisted": "Keep the card: not everything on it could be read",
}


def now():
    return datetime.now().isoformat(timespec="seconds")


READ_TRIES = 12


def read():
    for i in range(READ_TRIES):
        try:
            got = json.loads(JOB.read_text(encoding="utf-8"))
            return got if isinstance(got, dict) else None
        except PermissionError:
            if i == READ_TRIES - 1:
                return None
            time.sleep(0.01 * (i + 1))
        except (OSError, ValueError):
            return None
    return None


def write(rec):
    backup_lock.write_whole(JOB, rec)


def no_path(line, private=None):
    line = " ".join(str(line or "").split())
    names = []
    for k, word in (("source", "your card"), ("dest", "your drive"), ("second", "your second drive"), ("session", "the backup")):
        v = (private or {}).get(k)
        if v:
            names.append((str(v), word))
    names.append((str(HOME), "the Assistant's own folder"))
    names.append((str(Path.home()), "your home folder"))
    for v, word in sorted(names, key=lambda x: -len(x[0])):
        line = line.replace(v, word)
    if re.search(r"(^|[\s\"'(:])(/[^\s/]+/|~/|[A-Za-z]:\\|\\\\)", line) or "_studio" in line or ".py" in line:
        return None
    return line[:400] or None


def place_words(dest):
    dest = Path(dest)
    try:
        real = dest.resolve()
    except OSError:
        real = dest
    try:
        import studio_file
        for d in studio_file.drives():
            root = Path(d["path"])
            try:
                rel = real.relative_to(root.resolve())
            except (ValueError, OSError):
                continue
            return d["name"], [p for p in rel.parts if p not in (".", "")]
    except Exception:
        pass
    name = this_computer.drive_words(dest)
    if name:
        parts = dest.parts
        tail = list(parts[3:]) if len(parts) > 2 and parts[1] == "Volumes" else [p for p in parts[1:] if p not in ("\\", "/")]
        return name, tail
    try:
        rel = real.relative_to(Path.home().resolve())
        return f"This {this_computer.COMPUTER}", list(rel.parts)
    except (ValueError, OSError):
        return f"This {this_computer.COMPUTER}", [dest.name] if dest.name else []


def card_words(source):
    source = Path(source)
    name = source.name or this_computer.drive_words(source) or str(source).rstrip("\\/")
    return name


def is_card(source):
    try:
        from backup import source_kind
        return source_kind(source) == "card"
    except Exception:
        try:
            return (Path(source) / "DCIM").is_dir()
        except OSError:
            return False


def outcome_of(line):
    s = " ".join(str(line or "").split())
    for lead in ("STOP:", "- "):
        if s.startswith(lead):
            s = s[len(lead):].strip()
    for k, start_ in SAYS.items():
        if s.startswith(start_):
            return k, s
    return None, None


_UNLISTED = {}


def unlisted_in(studio):
    try:
        f = Path(studio) / "manifest.json"
        st = f.stat()
        k = (str(f), st.st_mtime_ns, st.st_size)
        if k not in _UNLISTED:
            raw = f.read_bytes()
            m = json.loads(raw.decode("utf-8")) if b'"unlisted"' in raw or b'"not_here"' in raw else {}
            got = bool(m.get("unlisted") or m.get("not_here"))
            if len(_UNLISTED) > 2000:
                _UNLISTED.clear()
            _UNLISTED[k] = got
        return _UNLISTED[k]
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def damaged_in(studio):
    try:
        import settle
        return " ".join(settle.keep_card(studio)["line"].split())
    except (Exception, SystemExit):
        return ""


def gone_from(studio):
    try:
        import settle
        return bool(settle.keep_card(studio)["missing"])
    except (Exception, SystemExit):
        return False


def cant_read_now(studio):
    try:
        import settle
        return bool(settle.keep_card(studio).get("unread"))
    except (Exception, SystemExit):
        return False


def settle_said(tail):
    try:
        import settle
        known = {" ".join(settle.OUR_WORDS[k].split()) for k in SETTLE_SAYS if k in settle.OUR_WORDS}
    except (Exception, SystemExit):
        return None
    for ln in reversed(tail):
        line = " ".join(str(ln).split())
        if line in known:
            return line.replace("Say go", "Press Try again").replace("say go", "press Try again")
    return None


def ensure_naming():
    import studio_file
    sf = studio_file.load()
    if studio_file.cant_read():
        return False
    n = sf.setdefault("naming", {})
    if n.get("folder_pattern"):
        return False
    n.update(studio_file.OFFERED[0])
    n.pop("example", None)
    n.setdefault("file_names", studio_file.FILE_NAMES_DEFAULT)
    studio_file.save(sf)
    return True


def facts_of(p, road=None):
    from where import locate
    try:
        _, studio = locate(p["session"])
        if road is not None:
            road.append(("session",))
    except (SystemExit, KeyError, TypeError):
        try:
            import cards
            fp, held = cards.check(p["source"], prefer=p.get("dest"))
            _, studio = locate(held["studio"])
            if road is not None:
                road.append(("list", fp, held))
        except (Exception, SystemExit):
            return None, None, None, None, None

    def load(name):
        try:
            return json.loads((studio / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    name = (load("manifest.json") or {}).get("session")
    try:
        shoots = len(load("shoots.json")["shoots"])
    except (KeyError, TypeError):
        shoots = None
    aside = unsorted = None
    log = load("sort-log.json")
    try:
        if log is not None:
            undated = set(log.get("set_aside_undated") or [])
            other = [e["from"] for e in (log.get("set_aside") or [])
                     if e["from"] not in undated and not this_computer.housekeeping_file(Path(e["from"]).name)]
            unknown = unknown_in(other)
            other = [f for f in other if f not in set(unknown)]
            if undated or other or unknown:
                aside = {"undated": len(undated), "other": len(other),
                         "kinds": sorted({Path(f).suffix.lower().lstrip(".") or "no ending" for f in other})}
                if unknown:
                    aside.update(unknown=len(unknown), unknown_kinds=sorted({Path(f).suffix.lower().lstrip(".") for f in unknown}))
        elif not shoots:
            unsorted = len((load("manifest.json") or {}).get("files") or {}) or None
    except (KeyError, TypeError, AttributeError):
        pass
    return studio, name or Path(str(p.get("session") or "")).name, shoots, aside, unsorted


def unknown_in(files):
    try:
        import sort
        return list(sort.unknown_kinds(files))
    except (Exception, SystemExit):
        return []


CAMERA_FILES = {"ctg", "thm", "lrv", "bdm", "cpi", "mpl"}


def said_aside(rec, aside, unsorted, folder):
    lines = []
    if unsorted:
        rec["unsorted"] = unsorted
        lines.append(OUR_WORDS["unsorted"].format(n=f"{unsorted:,} file{'s' if unsorted != 1 else ''}", folder=folder))
    if aside:
        rec["set_aside"] = aside
        n = aside["undated"]
        if n:
            lines.append(OUR_WORDS["aside_undated"].format(n=f"{n:,} photo{'s' if n != 1 else ''} or video clip{'s' if n != 1 else ''}"))
        n = aside["other"]
        if n and not (rec.get("private", {}).get("is_card") and set(aside.get("kinds") or []) <= CAMERA_FILES):
            lines.append(OUR_WORDS["aside_other"].format(n=f"{n:,} file{'s that are' if n != 1 else ' that is'}", kinds=", ".join(aside.get("kinds") or []),
                                                         was="were" if n != 1 else "was", it="they are" if n != 1 else "it is"))
        n = aside.get("unknown") or 0
        if n:
            lines.append(OUR_WORDS["aside_unknown"].format(n=f"{n:,} file{'s' if n != 1 else ''}", kinds=", ".join(aside.get("unknown_kinds") or []),
                                                           was="were" if n != 1 else "was", it="they are" if n != 1 else "it is"))
    return lines


def files_in(studio, fallback=0):
    try:
        return len(json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8")).get("files") or {}) or fallback
    except (OSError, ValueError, AttributeError):
        return fallback


def kept_card(p):
    if isinstance(p.get("made_from"), dict) and p["made_from"].get("key"):
        return p["made_from"]
    if isinstance(p.get("card_key"), str) and p["card_key"]:
        return {"key": p["card_key"], "listing": None}
    return None


def in_place(root, studio):
    try:
        import second_copy
        if getattr(second_copy, "join_in_hand", None) and second_copy.join_in_hand(studio):
            return None
        got = second_copy.not_in_place(root, studio)
    except (Exception, SystemExit):
        return None
    if not got or not got[1]:
        return None
    return got[0] == 0


def this_jobs(p, studio, road):
    try:
        import cards
        mine = kept_card(p)
        if not mine or not road:
            return False
        if road[0][0] == "session":
            return cards.made_from(mine, studio) is True or (unlisted_in(studio) and from_this_source(p, mine, studio))
        _, fp, held = road[0]
        if not cards.same_card(mine, fp, studio=studio, root=p.get("source")):
            return False
        root = Path(held["root"])
        if not (backup_lock._same(root, p.get("dest")) or backup_lock._same(root.parent, p.get("dest"))):
            return False
        return in_place(root, studio) is True
    except (Exception, SystemExit):
        return False


def from_this_source(p, mine, studio):
    import cards
    from backup import inventory, not_this_card
    src = Path(str(p.get("source") or ""))
    if not p.get("source") or not src.is_dir() or not cards.answers(src, limit=CARD_LOOK_SECONDS):
        return False
    if not cards.same_card(mine, cards.fingerprint(src)):
        return False
    m = json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8"))
    files = inventory(src)[0]
    have = {this_computer.name_key(k) for k in list(m["files"]) + [str(x) for x in m.get("not_here") or []]}
    if any(this_computer.name_key(f.relative_to(src).as_posix()) not in have for f, _ in files):
        return False
    return not_this_card(dict(m, finished=None), src, files, str(p.get("name") or "")) is None


def left_alone(rec):
    p = rec.get("private") or {}
    info = backup_lock.running()
    if info is not None and (not info.get("source") or not p.get("source") or backup_lock._same(info.get("source"), p.get("source"))):
        return rec, False
    studio = bname = None
    road = []
    if p.get("session"):
        studio, bname, shoots, aside, unsorted = facts_of(p, road)
    whole = False
    if studio is not None and (studio / "settled.json").exists():
        for look in range(12):
            try:
                m = json.loads((studio / "manifest.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                time.sleep(0.1)
                continue
            try:
                files = m.get("files") or {}
                whole = (bool(m.get("finished")) and not m.get("problems") and not m.get("sample") and bool(files)
                         and all((v.get("dest") or {}).get("ok") for v in files.values()))
            except AttributeError:
                whole = False
            break
    if whole and not this_jobs(p, studio, road):
        whole = False
    kept = damaged_in(studio) if whole else ""
    if kept:
        rec.update(records=str(studio), backup=bname)
        if gone_from(studio):
            rec["gone"] = True
    if not whole or kept:
        rec.update({"state": "problem", "line": (kept and no_path(kept, p)) or OUR_WORDS["died"], "finished": now()})
        return rec, not (kept and cant_read_now(studio))
    second_ok = None
    if p.get("second"):
        try:
            import second_copy
            at = second_copy.running()
            if at and backup_lock._same(at.get("studio"), studio):
                rec.update(step="second", records=str(studio), backup=bname)
                return rec, False
            second_ok = second_copy.status(studio).get("state") == "done"
        except Exception:
            second_ok = False
    lines = said_aside(rec, aside, unsorted, bname)
    if second_ok is not None:
        rec["second_ok"] = second_ok
        if not second_ok:
            rec["second_line"] = OUR_WORDS["second_plain"]
            lines.append(rec["second_line"])
    if unlisted_in(studio):
        rec["unlisted"] = True
    n = files_in(studio, rec.get("total") or 0)
    rec.update(state="done", step="done", done=n, total=n, shoots=shoots, records=str(studio), backup=bname,
               line=" ".join(lines), finished=now())
    return rec, True


def blank(**kw):
    rec = {"state": "idle", "step": "copying", "done": 0, "total": 0, "card": None, "drive": None, "folders": [],
           "second": None, "shoots": None, "backup": None, "records": None, "line": "", "started": None, "finished": None}
    rec.update(kw)
    return rec


def alive():
    return backup_lock.job_running() is not None


def status():
    rec = read()
    if rec is None:
        return blank()
    if rec.get("state") == "running" and not alive():
        try:
            age = (datetime.now() - datetime.fromisoformat(rec.get("started") or "")).total_seconds()
        except ValueError:
            age = 1e9
        if (rec.get("private") or {}).get("pid") or age > STARTING_SECONDS:
            again = read() or rec
            if again.get("state") == "running" and not alive():
                try:
                    again, save = left_alone(again)
                except Exception:
                    again.update({"state": "problem", "line": OUR_WORDS["died"], "finished": now()})
                    save = True
                if save:
                    try:
                        write(again)
                    except OSError:
                        pass
            rec = again
    if rec.get("state") == "done" and rec.get("second") and rec.get("second_ok") is False:
        rec = second_made_since(rec)
    return rec


def second_made_since(rec):
    try:
        import second_copy
        from where import locate
        _, studio = locate(rec.get("records"))
        st = second_copy.status(studio)
    except (Exception, SystemExit):
        return rec
    if st.get("state") != "done":
        return rec
    rec = dict(rec)
    gone = rec.pop("second_line", None)
    if gone:
        rec["line"] = " ".join(str(rec.get("line") or "").replace(gone, " ").split())
    rec["second_ok"] = True
    if st.get("name"):
        rec["second"] = st["name"]
    try:
        write(rec)
    except OSError:
        pass
    return rec


def for_page(rec=None):
    rec = dict(rec if rec is not None else status())
    rec.pop("records", None)
    rec.pop("private", None)
    return rec


def unlisted_words(rec):
    return OUR_WORDS["unlisted_folder" if (rec.get("private") or {}).get("is_card") is False else "unlisted"]


def already_words(rec):
    if not rec.get("unlisted"):
        return OUR_WORDS["already"]
    return OUR_WORDS["already_unlisted_folder" if (rec.get("private") or {}).get("is_card") is False else "already_unlisted"]


def words(rec=None):
    rec = rec if rec is not None else status()
    st = rec.get("state")
    if st == "idle":
        return ["No backup has been started from the home page."]
    where = rec.get("drive") or "your drive"
    if rec.get("folders"):
        where = f"{' / '.join(rec['folders'])} on {where}"
    out = []
    if st == "running":
        step = rec.get("step")
        if step == "copying":
            out.append(f"A backup started from the home page is running: copying and checking ({rec.get('done', 0):,} of {rec.get('total', 0):,}), from {rec.get('card')} to {where}.")
        elif step == "sorting":
            out.append(f"A backup started from the home page is running: everything is copied and checked ({rec.get('total', 0):,} files), and it is sorting into shoots.")
        else:
            out.append(f"A backup started from the home page is running: the photos are backed up and checked, and the second copy is being made on {rec.get('second')}.")
    elif st == "done":
        if rec.get("already"):
            out.append(already_words(rec))
        else:
            n = rec.get("shoots")
            out.append(f"The backup started from the home page is done: {rec.get('total', 0):,} files from {rec.get('card')} copied to {where} and checked"
                       + (f", in {n} shoot{'s' if n != 1 else ''}" if n else "") + ".")
        if rec.get("unlisted"):
            out.append(unlisted_words(rec))
        if rec.get("second"):
            out.append(f"Second copy on {rec['second']}: " + ("made and checked." if rec.get("second_ok") else "not finished."))
        if rec.get("line"):
            out.append(rec["line"])
        kept = damaged_in(rec["records"]) if rec.get("records") else ""
        if kept:
            out.append(kept)
    else:
        out.append("The backup started from the home page stopped: " + (rec.get("line") or OUR_WORDS["died"]))
        args = carry_on_args(rec)
        if args:
            out.append("To carry it on from the chat, run night.py with exactly these arguments (JSON), then press "
                       "Try again on the home page so its card says Done: " + json.dumps(args, ensure_ascii=False))
    if rec.get("records"):
        if st == "problem" and Path(str(rec["records"])).is_dir() and not has_report(rec["records"]):
            out.append(f"Its records (no report was written): {rec['records']}")
        else:
            out.append(f"Its records (for the report): {rec['records']}")
    return out


def has_report(studio):
    try:
        from where import locate
        try:
            _, found = locate(studio)
        except SystemExit:
            found = Path(str(studio))
        return (Path(found) / "report.html").is_file()
    except (OSError, TypeError, ValueError):
        return False


def carry_on_args(rec):
    p = rec.get("private") if rec.get("state") == "problem" else None
    if not isinstance(p, dict) or not p.get("stopped_quiet"):
        return None
    if not all(isinstance(p.get(k), str) and p.get(k) for k in ("source", "dest", "name", "date")):
        return None
    args = ["--source", p["source"], "--dest", p["dest"], "--name", p["name"], "--date", p["date"], "--by-time", "--no-second"]
    if p.get("shoot_name"):
        args += ["--shoot-name", p["shoot_name"]]
    if p.get("with"):
        args += ["--with", p["with"]]
    if p.get("again"):
        args += ["--again"]
    if p.get("as_folder"):
        args += ["--as-folder"]
    return args


_WAITING = {}


def waiting_on_assistant(source):
    try:
        if not backup_lock.waiting():
            return False
        src = Path(str(source))
        try:
            stamp = os.stat(src / "DCIM").st_mtime_ns
        except OSError:
            stamp = 0
        memo = (str(src), stamp, tuple(sorted(str(n.get("at")) for n in backup_lock.waiting())))
        was = _WAITING.get(memo)
        if was and time.monotonic() - was[0] < 5:
            return was[1]
        answer = backup_lock.waiting_on(src) is not None
        _WAITING.clear()
        _WAITING[memo] = (time.monotonic(), answer)
        return answer
    except (Exception, SystemExit):
        return False


CARD_LOOK_SECONDS = 10
_ANOTHER = {}


def another_card(before):
    try:
        p = before.get("private") if before.get("state") == "problem" else None
        if not isinstance(p, dict) or not p.get("source") or p.get("is_card") is not True or p.get("as_folder"):
            return False
        src = Path(str(p["source"]))
        if not src.is_dir():
            return False
        try:
            stamp = os.stat(src / "DCIM").st_mtime_ns
        except OSError:
            stamp = 0
        memo = (str(src), stamp, before.get("started"))
        was = _ANOTHER.get(memo)
        if was and time.monotonic() - was[0] < 5:
            return was[1]
        import cards
        if not cards.answers(src, limit=CARD_LOOK_SECONDS):
            return False
        answer = _another_card(p, src, cards)
        _ANOTHER.clear()
        _ANOTHER[memo] = (time.monotonic(), answer)
        return answer
    except (Exception, SystemExit):
        return False


def _another_card(p, src, cards):
    import record_file
    from backup import inventory, not_this_card
    m = studio = None
    if p.get("session"):
        try:
            from where import locate
            _, studio = locate(p["session"])
            state, m = record_file.look(Path(studio) / "manifest.json", dict, 0.5)
            m = m if state == "ok" else None
        except (SystemExit, OSError, TypeError):
            m = None
    mine = kept_card(p)
    fresh = cards.fingerprint(src) if mine else None
    if mine and cards.same_card(mine, fresh, studio=studio if m is not None else None, root=src):
        return False
    if m is not None:
        try:
            copied = [k for k, e in (m.get("files") or {}).items()
                      if any((e.get(label) or {}).get("ok") for label in ("dest", "second"))]
        except AttributeError:
            copied = []
        if copied:
            return not_this_card(dict(m, finished=None), src, inventory(src)[0], str(p.get("name") or "")) is not None
    return bool(mine)


def disk_full():
    try:
        import studio_file
        return studio_file.own_disk_full()
    except Exception:
        return None


def start(source, dest, second=None, shoot_name=None, as_folder=False, with_records=None, second_asked=False):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        gate, got = backup_lock._try(START_LOCK, tries=20)
    except OSError:
        return {"ok": False, "why": disk_full() or OUR_WORDS["cant_start"]}
    if got is False:
        return {"ok": False, "why": OUR_WORDS["busy"]}
    try:
        before = status()
        if alive() or backup_lock.running() is not None or before.get("state") == "running":
            return {"ok": False, "why": OUR_WORDS["busy"]}
        full = disk_full()
        if full:
            return {"ok": False, "why": full}
        source, dest = Path(str(source)).expanduser(), Path(str(dest)).expanduser()
        if this_computer.WINDOWS:
            source, dest = this_computer.drive_root(source), this_computer.drive_root(dest)
        second = Path(str(second)).expanduser() if second else None
        try:
            if not source.is_dir():
                return {"ok": False, "why": OUR_WORDS["no_source"]}
            if not dest.is_dir():
                return {"ok": False, "why": OUR_WORDS["no_dest"]}
            if second is not None and not second.is_dir():
                return {"ok": False, "why": OUR_WORDS["no_second"]}
        except OSError:
            return {"ok": False, "why": OUR_WORDS["no_source"]}
        if waiting_on_assistant(source):
            return {"ok": False, "why": OUR_WORDS["waiting_folder" if as_folder else "waiting"]}
        with_ = None
        if with_records:
            try:
                with_ = Path(str(with_records)).expanduser()
                if not (with_ / "manifest.json").is_file():
                    return {"ok": False, "why": OUR_WORDS["no_with"]}
            except OSError:
                return {"ok": False, "why": OUR_WORDS["no_with"]}
        drive, folders = place_words(dest)
        private = {"pid": None, "source": str(source), "dest": str(dest), "second": str(second) if second else None,
                   "shoot_name": " ".join(str(shoot_name or "").split()) or None, "name": None, "date": None, "session": None,
                   "is_card": False if as_folder else is_card(source), "as_folder": bool(as_folder),
                   "with": str(with_) if with_ else None}
        if second is not None and second_asked:
            private["second_asked"] = True
        old = before.get("private") or {}
        if before.get("state") == "problem" and old.get("name") and old.get("date") \
                and backup_lock._same(old.get("source"), source) and backup_lock._same(old.get("dest"), dest) \
                and not another_card(before):
            private["resume"] = {"name": old["name"], "date": old["date"]}
        try:
            import next_card
            nxt = next_card.take() if private["is_card"] else None
            if nxt and not private.get("with"):
                private["with"] = nxt["with"]
        except Exception:
            pass
        if not private.get("with") and old.get("with") and private.get("resume"):
            private["with"] = old["with"]
        try:
            from where import drive_note
            private["dest_drive"] = drive_note(dest)
        except Exception:
            pass
        rec = blank(state="running", step="copying", card=card_words(source), drive=drive, folders=folders,
                    second=(place_words(second)[0] if second else None), started=now(), private=private)
        write(rec)
        try:
            logs = HOME / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            with open(logs / "backup-job.log", "ab") as log:
                this_computer.popen_detached([sys.executable, str(Path(__file__).resolve()), "run"],
                                             stdin=subprocess.DEVNULL, stdout=log, stderr=log, close_fds=True)
        except OSError:
            rec.update({"state": "problem", "line": OUR_WORDS["cant_start"], "finished": now()})
            write(rec)
            return {"ok": False, "why": OUR_WORDS["cant_start"]}
        return {"ok": True}
    finally:
        try:
            this_computer.unlock(gate)
            gate.close()
        except OSError:
            pass


class Job:
    whole_but = None

    def __init__(self, rec):
        self.rec = rec
        self.p = rec["private"]
        self.log_lines = []

    def save(self, **kw):
        self.rec.update(kw)
        write(self.rec)

    def problem(self, line):
        self.save(state="problem", line=line or OUR_WORDS["died"], finished=now())
        return 1

    def log(self, text):
        try:
            print(text, flush=True)
        except OSError:
            pass

    def partial(self):
        n = size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(self.p["session"]):
                dirnames[:] = [d for d in dirnames if d != "_studio"]
                for fn in filenames:
                    if fn.endswith(".studio-partial"):
                        try:
                            size += os.stat(os.path.join(dirpath, fn)).st_size
                            n += 1
                        except OSError:
                            pass
        except OSError:
            pass
        return n, size

    def night(self, budget=None):
        cmd = [sys.executable, "-u", str(HERE / "night.py"), "--source", self.p["source"], "--dest", self.p["dest"],
               "--name", self.p["name"], "--date", self.p["date"], "--by-time", "--no-second"]
        if self.p.get("shoot_name"):
            cmd += ["--shoot-name", self.p["shoot_name"]]
        if self.p.get("with"):
            cmd += ["--with", self.p["with"]]
        if self.p.get("again"):
            cmd += ["--again"]
        if self.p.get("as_folder"):
            cmd += ["--as-folder"]
        if budget is not None:
            cmd += ["--budget", str(budget)]
        env = dict(os.environ, STUDIO_BACKUP_JOB=str(os.getpid()), PYTHONUNBUFFERED="1", STUDIO_BACKUP_PROGRESS=str(PROGRESS))
        self.seen_progress = None
        self.seen_beat = self.beat_at = None
        try:
            PROGRESS.unlink()
        except OSError:
            pass
        try:
            proc = this_computer.popen_detached(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        except OSError as e:
            self.log(f"could not start night.py: {e}")
            return None, [], []
        lines = queue.Queue()

        def pump():
            try:
                for raw in iter(proc.stdout.readline, b""):
                    lines.put(raw.decode("utf-8", "replace").rstrip("\r\n"))
            except (OSError, ValueError):
                pass
            lines.put(None)
        threading.Thread(target=pump, daemon=True).start()
        why, tail, stopping, ended = [], [], False, False
        self.outcome = {}
        self.whole_but = None
        last, part, looked = time.monotonic(), None, 0.0
        quiet = _for_tests("QUIET")
        while not ended:
            try:
                ln = lines.get(timeout=1)
            except queue.Empty:
                ln = ""
            changed = False
            if self.rec["step"] == "copying" and self.progress():
                changed = True
                last = time.monotonic()
            if self.beat_at is not None and self.beat_at > last:
                last = self.beat_at
            while ln is not None and ln != "":
                last = time.monotonic()
                self.log(ln)
                tail = (tail + [ln])[-30:]
                kind, said = outcome_of(ln)
                if kind:
                    self.outcome[kind] = said
                if ln.startswith(WHOLE_BUT):
                    self.whole_but = ln
                m = re.match(r"\s+dest: (\d+)/(\d+) files", ln)
                if m:
                    if self.rec["step"] != "copying" or (int(m.group(1)), int(m.group(2))) != (self.rec["done"], self.rec["total"]):
                        self.rec.update(step="copying", done=int(m.group(1)), total=int(m.group(2)))
                        changed = True
                elif re.match(r"\s*1\. Already copied and verified", ln) or re.match(r"\s*([2-7])[ab]?\. ", ln):
                    if self.rec["step"] != "sorting":
                        self.rec.update(step="sorting", done=self.rec["total"] or self.rec["done"])
                        changed = True
                elif ln.startswith(SAYS["safe"]) or ln.startswith(SAYS["settled"]):
                    self.rec["already"] = True
                    changed = True
                elif ln.startswith("This card is already copied and verified"):
                    self.rec.update(step="sorting", done=self.rec["total"] or self.rec["done"])
                    changed = True
                if ln.startswith("STOP"):
                    stopping = True
                    rest = ln.split(":", 1)[1].strip() if ":" in ln and not ln.rstrip().endswith(":") else ""
                    if rest:
                        why.append(rest)
                elif stopping and ln.strip().startswith("- "):
                    why.append(ln.strip()[2:])
                try:
                    ln = lines.get_nowait()
                except queue.Empty:
                    ln = ""
            if ln is None:
                ended = True
            if changed:
                self.save()
            if not ended:
                limit = quiet or (QUIET_COPY_SECONDS if self.rec["step"] == "copying" else QUIET_SORT_SECONDS)
                idle = time.monotonic() - last
                if self.rec["step"] == "copying" and idle > min(10, limit / 2) and time.monotonic() - looked > min(10, limit / 4):
                    looked = time.monotonic()
                    now_part = self.partial()
                    if part is not None and now_part != part:
                        last = time.monotonic()
                    part = now_part
                if time.monotonic() - last > limit:
                    self.log(f"WATCHDOG: no progress for {limit} s; stopping the backup")
                    this_computer.stop_tree(proc.pid)
                    try:
                        proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        pass
                    return "quiet", why, tail
        try:
            code = proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            this_computer.stop_tree(proc.pid)
            code = None
        return code, why, tail

    def progress(self):
        try:
            st = PROGRESS.stat()
            if self.seen_progress == (st.st_mtime_ns, st.st_size):
                return False
            self.seen_progress = (st.st_mtime_ns, st.st_size)
            info = json.loads(PROGRESS.read_text(encoding="utf-8"))
            beat = info.get("beat") if isinstance(info, dict) else None
            if beat is not None and beat != self.seen_beat:
                self.seen_beat, self.beat_at = beat, time.monotonic()
            done, total, n, secs = int(info["done"]), int(info["total"]), int(info.get("n") or 0), float(info.get("secs") or 0)
        except (OSError, ValueError, KeyError, TypeError):
            return False
        moved = False
        if total and done >= (self.rec.get("done") or 0):
            moved = (done, total) != (self.rec.get("done"), self.rec.get("total"))
            self.rec.update(done=done, total=total)
        if n >= 3 and secs >= 4:
            left = max(0, int((total - done) * secs / n))
            if left != self.rec.get("left"):
                self.rec["left"] = left
                moved = True
        if n != self.rec.get("seq"):
            self.rec["seq"] = n
            moved = True
        if isinstance(info.get("last"), str) and info["last"] != self.p.get("last"):
            self.p["last"] = info["last"]
            moved = True
        return moved

    def day_folder_would_take(self, typed, date, today):
        try:
            import night
            import studio_file
            from sort import safe_folder
            naming = studio_file.load().get("naming") or {}
            if not naming.get("folder_pattern"):
                return False
            base = this_computer.safe_name(typed, limit=80, fallback="")
            shoot = safe_folder(studio_file.render(naming, typed, today))
            return night.same_name(shoot) in {night.same_name(f"{date} {base}"), night.same_name(safe_folder(f"{date} {base}"))}
        except (Exception, SystemExit) as e:
            self.log(f"could not compare the day folder's name with the shoot's: {e}")
            return False

    def finished_facts(self):
        return facts_of(self.p)

    def wait_for_a_step(self):
        last, part = time.monotonic(), None
        limit = _for_tests("QUIET") or QUIET_SORT_SECONDS
        while backup_lock.running() is not None:
            now_part = self.partial()
            if now_part != part:
                part, last = now_part, time.monotonic()
            if time.monotonic() - last > limit:
                return False
            time.sleep(1)
        return True

    def second_limit(self, studio):
        try:
            files = json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8"))["files"]
            biggest = max((int(e.get("size") or 0) for e in files.values()), default=0)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            biggest = 0
        return _for_tests("QUIET") or max(QUIET_SECOND_SECONDS, int(2 * biggest / 20_000_000))

    def second_copy(self, studio):
        cmd = [sys.executable, "-u", str(HERE / "second_copy.py"), str(studio), "--to", self.p["second"], "--json"]
        if self.p.get("second_asked") is True:
            cmd += ["--asked"]
        limit = self.second_limit(studio)
        try:
            proc = this_computer.popen_detached(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError:
            return False, None
        out = []

        def pump():
            try:
                for raw in iter(proc.stdout.readline, b""):
                    out.append(raw.decode("utf-8", "replace").rstrip("\r\n"))
            except (OSError, ValueError):
                pass
        threading.Thread(target=pump, daemon=True).start()
        last, seen = time.monotonic(), None
        while proc.poll() is None:
            time.sleep(2)
            try:
                rec = json.loads((Path(studio) / "second-copy.json").read_text(encoding="utf-8"))
                now_at = (rec.get("done"), rec.get("total"), rec.get("state"))
            except (OSError, ValueError):
                now_at = None
            if now_at != seen or len(out) != getattr(self, "_n_out", 0):
                seen, last, self._n_out = now_at, time.monotonic(), len(out)
                if now_at and isinstance(now_at[0], int) and isinstance(now_at[1], int):
                    self.save(done=now_at[0], total=now_at[1])
            if time.monotonic() - last > limit:
                self.log("WATCHDOG: the second copy has not moved; stopping it")
                this_computer.stop_tree(proc.pid)
                return False, None
        for ln in out:
            self.log(ln)
        said = None
        try:
            said = json.loads(out[-1]) if out else None
        except ValueError:
            said = None
        if proc.returncode == 0:
            return True, None
        return False, no_path((said or {}).get("words"), self.p) if isinstance(said, dict) else None

    def run(self):
        import cards
        src = self.p["source"]
        if not Path(src).is_dir():
            return self.problem(OUR_WORDS["no_card"] if self.p.get("is_card") else OUR_WORDS["no_folder"])
        if not cards.answers(src):
            return self.problem(no_path(cards.QUIET_CARD.replace("say go", "press Try again")) or OUR_WORDS["quiet"])
        try:
            _, held = cards.check(src, prefer=self.p["dest"])
            if held:
                root = Path(held["root"])
                here = backup_lock._same(root, self.p["dest"]) or backup_lock._same(root.parent, self.p["dest"])
                if not here:
                    self.p["again"] = True
                    self.log("this card's earlier backup is in another place; copying it to the place picked today")
        except (Exception, SystemExit) as e:
            self.log(f"could not look the card up in the ledger: {e}")
        import night
        today = datetime.now()
        date, base = today.strftime("%Y-%m-%d"), today.strftime("%A").lower() + (" card" if self.p.get("is_card") else " folder")
        typed = " ".join(str(self.p.get("shoot_name") or "").split())
        if typed and this_computer.safe_name(typed, limit=80, fallback="") and not self.day_folder_would_take(typed, date, today):
            base = this_computer.safe_name(typed, limit=80, fallback="")
        session = name = None
        res = self.p.get("resume")
        try:
            if res:
                s, st, cand, clash = night.folder_for(src, self.p["dest"], res["date"], res["name"], False)
                if not clash and st is None and (s / "_studio" / "manifest.json").exists():
                    session, name, date = s, cand, res["date"]
            if session is None:
                session, _, name, clash = night.folder_for(src, self.p["dest"], date, base, True)
                if clash:
                    return self.problem(no_path(clash, self.p) or OUR_WORDS["stopped"])
        except (OSError, SystemExit) as e:
            self.log(f"could not work out the backup's folder: {e}")
            return self.problem(OUR_WORDS["no_card"] if not Path(src).is_dir() else OUR_WORDS["cant_start"])
        self.p.update(name=name, date=date, session=str(session))
        try:
            ensure_naming()
        except Exception as e:
            self.log(f"could not write the default naming: {e}")
        try:
            from backup import inventory
            total = len(inventory(Path(src))[0])
        except OSError:
            total = None
        if total == 0:
            self.rec["nothing"] = True
            return self.problem(OUR_WORDS["empty_card"] if self.p.get("is_card") else OUR_WORDS["empty_folder"])
        total = total or 0
        try:
            fp = cards.fingerprint(src)
        except (Exception, SystemExit):
            fp = None
        self.p["made_from"] = cards.kept(fp) if fp else None
        if self.p.get("is_card"):
            self.p["card_key"] = cards.key(fp) if fp else None
        self.save(total=total, backup=session.name)

        code, why, tail = None, [], []
        for attempt in range(RERUNS + 1):
            code, why, tail = self.night(budget=_for_tests("BUDGET") if attempt == 0 else None)
            if code in (0, 1, 2, "quiet"):
                break
            self.log(f"night.py ended with {code}; " + ("running it again, same name" if attempt < RERUNS else "not running it again"))
            if attempt < RERUNS and backup_lock.running() is not None:
                self.log("one of its steps is still at work; waiting for it before running again")
                if not self.wait_for_a_step():
                    code = "held"
                    break
        studio, bname, shoots, aside, unsorted = self.finished_facts()
        if studio is not None:
            self.rec.update(records=str(studio), backup=bname)
        if code == "quiet":
            self.p["stopped_quiet"] = True
            return self.problem(OUR_WORDS["quiet"] + " " + OUR_WORDS["quiet_chat"])
        if code == "held":
            return self.problem(OUR_WORDS["still_going"])
        whole_but = None
        if code == 1 and self.whole_but and studio is not None:
            code, whole_but = 0, no_path(self.whole_but, self.p)
        told = getattr(self, "outcome", {}) if code in (0, 2) else {}
        for kind in ("damaged", "cant_tell", "join"):
            if kind in told:
                if kind == "damaged":
                    self.rec["damaged"] = True
                return self.problem(no_path(told[kind], self.p) or OUR_WORDS["stopped"])
        if code == 2:
            said = [w for w in (no_path(x, self.p) for x in why) if w]
            return self.problem(" ".join(said)[:600] if said else OUR_WORDS["died" if self.rec.get("done") else "stopped"])
        if code == 1:
            told_why = (damaged_in(studio) if studio is not None else "") or settle_said(tail)
            if studio is not None and gone_from(studio):
                self.rec["gone"] = True
            if told_why:
                return self.problem(no_path(told_why, self.p) or OUR_WORDS["problem"])
            last = next((w for w in (no_path(x, self.p) for x in reversed(tail) if "Close it and say go" in x) if w), None)
            return self.problem(last.replace("say go", "press Try again") if last
                                else OUR_WORDS["problem"] if studio is not None and has_report(studio) else OUR_WORDS["problem_no_report"])
        if code != 0:
            return self.problem((settle_said(tail) if code == 3 else None) or OUR_WORDS["died"])
        if studio is None:
            return self.problem(OUR_WORDS["died"])
        lines = []
        if "unlisted" in told or unlisted_in(studio):
            self.rec["unlisted"] = True
        if self.rec.get("already"):
            lines.append(already_words(self.rec))
        lines += said_aside(self.rec, aside, unsorted, bname)
        if whole_but:
            lines.append(whole_but)
        self.save(step="sorting", shoots=shoots, done=self.rec["total"] or self.rec["done"], line=" ".join(lines))
        if self.p.get("second"):
            self.save(step="second", done=0)
            ok, said = self.second_copy(studio)
            self.rec["second_ok"] = bool(ok)
            if not ok:
                self.rec["second_line"] = OUR_WORDS["second_missed"].format(why=said) if said else OUR_WORDS["second_plain"]
                lines.append(self.rec["second_line"])
        n = files_in(studio, self.rec["total"] or self.rec["done"])
        self.save(state="done", step="done", done=n, total=n, line=" ".join(lines), finished=now())
        return 0


def run_job():
    this_computer.utf8_output()
    time.sleep(_for_tests("LATE") or 0)
    f, got = backup_lock._try(backup_lock.JOB_LOCK)
    if got is False:
        return 0
    rec = read()
    if not rec or rec.get("state") != "running" or not isinstance(rec.get("private"), dict):
        return 0
    rec["private"]["pid"] = os.getpid()
    write(rec)
    this_computer.awake_while()
    job = Job(rec)
    try:
        time.sleep(_for_tests("PAUSE") or 0)
        return job.run()
    except BaseException as e:
        try:
            job.log(f"the job broke: {e.__class__.__name__}: {e}")
            job.problem(OUR_WORDS["died"])
        except Exception:
            pass
        return 1


def main():
    ap = argparse.ArgumentParser(description="A backup started from a page: one detached job that runs night.py --by-time.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--source", required=True, help="the memory card, or a folder to back up instead")
    s.add_argument("--dest", required=True, help="the exact folder backups go in (used as given)")
    s.add_argument("--second", default=None, help="a drive or folder for a second copy, made after the backup")
    s.add_argument("--shoot-name", default=None, help="the shoot's name; used only when the card holds exactly one shoot")
    s.add_argument("--as-folder", action="store_true", help="it was picked as a folder, whatever is inside it: never called a memory card")
    st = sub.add_parser("status")
    st.add_argument("--words", action="store_true", help="a few plain lines instead of JSON")
    st.add_argument("--page", action="store_true", help="the record as a page may have it: no paths")
    sub.add_parser("run")
    a = ap.parse_args()
    this_computer.utf8_output()
    if a.cmd == "start":
        got = start(a.source, a.dest, a.second, a.shoot_name, as_folder=a.as_folder)
        print(json.dumps(got, ensure_ascii=False), flush=True)
        return 0 if got.get("ok") else 2
    if a.cmd == "status":
        rec = status()
        if a.words:
            print("\n".join(words(rec)), flush=True)
        else:
            print(json.dumps(for_page(rec) if a.page else rec, ensure_ascii=False), flush=True)
        return 0
    return run_job()


if __name__ == "__main__":
    sys.exit(main())
