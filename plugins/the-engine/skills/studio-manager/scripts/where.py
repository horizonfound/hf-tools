#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import json
import os
from pathlib import Path
import this_computer
this_computer.utf8_output()

RECORDS = ".studio"


def place_key(path):
    s = str(path)
    if this_computer.WINDOWS:
        return os.path.normcase(os.path.normpath(s))
    return s


def same_place(a, b):
    if not a or not b:
        return False
    return place_key(a) == place_key(b)


_WAS = {}


def _session_was(records):
    for marker in ("settled.json", "settle-log.json"):
        f = Path(records) / marker
        try:
            st = f.stat()
        except OSError:
            continue
        key = (str(f), st.st_mtime_ns, st.st_size)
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
    return str(path).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def _same_day_name(was, p):
    a, b = this_computer.name_key(_day_name(was)), this_computer.name_key(Path(p).name)
    if this_computer.WINDOWS:
        a, b = a.casefold(), b.casefold()
    return a == b


def _written(records):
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
    p = Path(arg).expanduser()
    try:
        p = p.resolve()
    except OSError:
        pass
    if (p / "_studio" / "manifest.json").exists():
        return p, p / "_studio"
    if (p / "manifest.json").exists():
        if p.name == "_studio":
            return p.parent, p
        if p.parent.name == RECORDS:
            return p.parent.parent, p
        return p.parent, p
    recs = p.parent / RECORDS
    found = _could_answer(recs, p)
    if len(found) == 1:
        return p.parent, found[0]
    if found:
        agree = [r for r in found if (_session_was(r) and _same_day_name(_session_was(r), p))]
        return p.parent, max(agree or found[:1], key=_written)
    raise SystemExit(f"STOP: no Studio records found for {p}")


def drive_note(path):
    try:
        return this_computer.drive_of(path)
    except Exception:
        return None


def today(path, drive=None):
    if not path:
        return None
    p = Path(path)
    try:
        if p.exists():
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
