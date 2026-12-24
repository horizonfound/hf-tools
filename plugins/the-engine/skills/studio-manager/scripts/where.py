#!/usr/bin/env python3
"""Where a night's photos and records are, before and after it settles.

During the night everything lives in one folder on their drive:
    <their place>/2026-10-24 saturday card/<shoot folders>   and  .../_studio/  (the records)

When the night settles (settle.py), the shoot folders move up into <their place>
and the records move to a hidden folder there, so the day folder disappears:
    <their place>/<shoot folders>
    <their place>/.studio/2026-10-24 saturday card/          (the records)

Every path the records hold (index, groups, shoots, logs) is relative to the
folder the shoots sit in, and that is the same before and after: the shoots
are one level up, and so is the root. So every script asks locate() for
(root, studio) and works the same either way.

    root, studio = locate("<the night's folder, its records folder, or the old day folder>")
"""
import json
import os
from pathlib import Path
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

RECORDS = ".studio"  # the hidden folder in their place that keeps every settled night's records


def place_key(path):
    """A folder path as text, spelled one way, for comparing two paths that were written down at different
    times. On a PC "e:\\photos" and "E:\\Photos" are the same folder (Windows ignores capital letters and takes
    either slash), so the text is evened out there. On a Mac the text is kept exactly as it is, as before."""
    s = str(path)
    if this_computer.WINDOWS:   # unproven on a real PC
        return os.path.normcase(os.path.normpath(s))
    return s


def same_place(a, b):
    """True when two recorded paths name the same folder (see place_key). None or "" never matches."""
    if not a or not b:
        return False
    return place_key(a) == place_key(b)


_WAS = {}


def _session_was(records):
    """The day folder a set of records was made in, as written inside the records (settled.json, else the settle
    log), or None."""
    for marker in ("settled.json", "settle-log.json"):
        f = Path(records) / marker
        try:
            st = f.stat()
        except OSError:
            continue
        key = (str(f), st.st_mtime_ns, st.st_size)       # read once per version of the file, however often it is asked
        if key not in _WAS:
            try:
                was = json.loads(f.read_text(encoding="utf-8")).get("session_was")
            except (ValueError, OSError, AttributeError):
                was = None
            if len(_WAS) > 2000:
                _WAS.clear()
            _WAS[key] = str(was) if was else None
        if _WAS[key]:
            return _WAS[key]
    return None


def _day_name(path):
    """The last part of a recorded path, whichever slash it was written with."""
    return str(path).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def _same_day_name(was, p):
    """Does a recorded day folder carry the same name as this one? By the NAME only, never by the drive's mount
    path or letter, so the same drive under another name still agrees. Accents are compared joined; on a PC
    capitals do not matter (as place_key has it)."""
    a, b = this_computer.name_key(_day_name(was)), this_computer.name_key(Path(p).name)
    if this_computer.WINDOWS:   # unproven on a real PC
        a, b = a.casefold(), b.casefold()
    return a == b


def _written(records):
    """When a set of records was finished, for telling the newest of several: the time written in its own marker
    (settled.json's "when", else the manifest's "finished"), else the marker file's own time. A number."""
    from datetime import datetime
    records = Path(records)
    for name, key in (("settled.json", "when"), ("manifest.json", "finished")):
        f = records / name
        try:
            when = json.loads(f.read_text(encoding="utf-8")).get(key)
            if when:
                return datetime.fromisoformat(str(when)[:19]).timestamp()
        except (ValueError, OSError, AttributeError, TypeError):
            pass
    for name in ("settled.json", "settle-log.json", "manifest.json"):
        try:
            return (records / name).stat().st_mtime
        except OSError:
            pass
    return 0.0


def _could_answer(recs, p):
    """Every set of records in <their place>/.studio that could answer for the old day folder p: the one that
    carries its name, and any whose own marker says it was made in a day folder of that name (settled under a
    different name: two backups with the same day name)."""
    found = []
    named = recs / p.name
    if (named / "manifest.json").exists():
        found.append(named)
    if recs.is_dir():
        for r in sorted(recs.iterdir()):
            try:
                if found and r.samefile(found[0]):
                    continue
            except OSError:
                pass
            was = _session_was(r)
            if was and (same_place(was, p) or _same_day_name(was, p)):
                found.append(r)
    return found


def locate(arg):
    """(root, studio): the folder the photo paths are relative to, and the records folder."""
    p = Path(arg).expanduser()
    try:
        p = p.resolve()
    except OSError:
        pass
    # a night that has not settled: <day folder>/_studio
    if (p / "_studio" / "manifest.json").exists():
        return p, p / "_studio"
    # a records folder itself: <day folder>/_studio, or <their place>/.studio/<night>
    if (p / "manifest.json").exists():
        if p.name == "_studio":
            return p.parent, p
        if p.parent.name == RECORDS:
            return p.parent.parent, p
        return p.parent, p
    # the old day folder of a night that has settled: its records are in <their place>/.studio/
    recs = p.parent / RECORDS
    found = _could_answer(recs, p)
    if len(found) == 1:
        return p.parent, found[0]          # one set of records: the answer it always was
    if found:
        # Two or more could answer (two backups shared a day-folder name): choose by what is written INSIDE the
        # records, never by the drive's path. Those whose own marker names this day folder; among several, the
        # newest. (Dec 23: before, the first by name won, so a second card's finishing steps ran on the first
        # card's records.)
        agree = [r for r in found if (_session_was(r) and _same_day_name(_session_was(r), p))]
        return p.parent, max(agree or found[:1], key=_written)
    raise SystemExit(f"STOP: no Studio records found for {p}")


def drive_note(path):
    """A note of which drive a folder is on ({"name", "shown", "id", "rel"}; None on the computer's own disk),
    for a list that remembers where a backup is, so it is found again when the drive comes back under another
    name. (this_computer.drive_of.)"""
    try:
        return this_computer.drive_of(path)
    except Exception:  # noqa: BLE001
        return None


def today(path, drive=None):
    """Where that folder is today (a Path), or None: the path itself when it is there; else, when `drive` is a
    note (drive_note) and that drive is plugged in somewhere else, the same place on it when it is there. A note
    that carries the drive's own ID is only ever matched by that ID: when the path is there but the drive it is
    on today has a different ID that can be read, the path is NOT the answer. (An ID that can't be read today is
    "can't tell": the path stands, as before.)"""
    if not path:
        return None
    p = Path(path)
    try:
        if p.exists():
            # The path being there is not enough when the note knows the drive by its own ID and the drive at
            # that path today says it is another one (a second "Untitled"): then this is not that folder.
            want = drive.get("id") if isinstance(drive, dict) else None
            here = this_computer.drive_id(p) if want else None
            if not (want and here and str(here) != str(want)):
                return p
    except OSError:
        pass
    if isinstance(drive, dict):
        root = this_computer.drive_there(drive, strict=True)
        if root:
            rel = str(drive.get("rel") or "")
            q = Path(root).joinpath(*[x for x in rel.split("/") if x])
            try:
                if q.exists():
                    return q
            except OSError:
                pass
    return None


def settled(studio):
    return (Path(studio) / "settled.json").exists()
