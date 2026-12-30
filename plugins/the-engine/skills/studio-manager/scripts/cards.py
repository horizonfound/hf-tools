#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import hashlib
import json
import os
import plistlib
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
import record_file
import this_computer
from where import same_place
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LEDGER = HOME / "cards.json"
PREV = HOME / "cards.prev.json"
LOCK = HOME / "cards.lock"
SKIP_DIRS = {".fseventsd", ".Spotlight-V100", ".Trashes", ".TemporaryItems", "System Volume Information", "$RECYCLE.BIN", "_studio"}


def volume_uuid(path):
    if this_computer.WINDOWS:
        return this_computer.volume_id(path)
    try:
        out = subprocess.run(["diskutil", "info", "-plist", str(path)], capture_output=True, timeout=10).stdout
        return plistlib.loads(out).get("VolumeUUID")
    except Exception:
        return this_computer.volume_id(path)


def files_on(root, unlisted=None):
    files = []

    def could_not(e):
        if unlisted is not None:
            unlisted.append(str(getattr(e, "filename", None) or root))
    for dirpath, dirnames, filenames in os.walk(root, onerror=could_not):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.startswith("."):
                continue
            p = Path(dirpath) / fn
            try:
                files.append((p.relative_to(root).as_posix(), p.stat().st_size))
            except OSError:
                try:
                    if os.path.islink(p) and os.lstat(p):
                        continue
                except OSError:
                    pass
                could_not(OSError(0, "", str(p)))
    files.sort()
    return files


def fingerprint(root):
    root = Path(root)
    unlisted = []
    files = files_on(root, unlisted)
    if not files:
        return None
    sample = [files[0], files[len(files) // 2], files[-1]] + files[1:4]
    h = hashlib.sha256()
    for rel, size in sample:
        h.update(rel.encode())
        h.update(str(size).encode())
        try:
            with open(root / rel, "rb") as f:
                h.update(f.read(1024 * 1024))
        except OSError:
            pass
    every = hashlib.sha256()
    for rel, size in files:
        every.update(rel.encode("utf-8", "surrogateescape"))
        every.update(b"\0")
        every.update(str(size).encode())
        every.update(b"\n")
    listing = every.hexdigest()[:24]
    if len(_NAMES) > 3:
        _NAMES.clear()
    _NAMES[listing] = [rel for rel, _ in files]
    out = {
        "uuid": volume_uuid(root),
        "name": root.name,
        "count": len(files),
        "bytes": sum(s for _, s in files),
        "first": files[0][0],
        "last": files[-1][0],
        "sample": h.hexdigest()[:24],
        "listing": listing,
    }
    if unlisted:
        out["partial"] = True
    return out


_NAMES = {}


def key(fp):
    return f"{fp['count']}:{fp['bytes']}:{fp['sample']}"


def kept(fp):
    return {"key": key(fp), "listing": fp.get("listing")} if fp else None


def _names_in(studio, names):
    try:
        state, m = record_file.look(Path(studio) / "manifest.json", dict, 0.5)
        have = m.get("files") if state == "ok" else None
        if not isinstance(have, dict) or not have:
            return None
        have = {this_computer.name_key(k) for k in have}
        return all(this_computer.name_key(n) in have for n in names if not n.endswith(".studio-partial"))
    except (OSError, ValueError, TypeError):
        return None


def same_card(stored, fresh, studio=None, root=None):
    try:
        if not stored or not isinstance(fresh, dict):
            return False
        if isinstance(stored, dict):
            was = stored.get("key") or key(stored)
            listing = stored.get("listing")
        else:
            was, listing = str(stored), None
        if was != key(fresh):
            return False
        if listing and fresh.get("listing"):
            return listing == fresh["listing"]
        if studio is not None:
            names = _NAMES.get(fresh.get("listing"))
            if names is None and root is not None:
                names = [rel for rel, _ in files_on(Path(root))]
            if names is not None and _names_in(studio, names) is False:
                return False
        return True
    except (KeyError, TypeError, ValueError, OSError):
        return False


class _NotRead(dict):
    pass


_BAD = {"version": None}


def _shaped(ledger):
    return isinstance(ledger, dict) and isinstance(ledger.get("cards"), dict)


def _version():
    try:
        st = os.stat(LEDGER)
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def _read(wait=1.0):
    before = _version()
    if before is not None and before == _BAD["version"]:
        wait = 0.0
    state, ledger = record_file.look(LEDGER, dict, wait)
    if state == "ok" and not _shaped(ledger):
        state = "damaged"
    if state in ("damaged", "busy"):
        after = _version()
        _BAD["version"] = after if after == before else None
    else:
        _BAD["version"] = None
    if state == "ok":
        return ledger, "ok"
    pstate, prev = record_file.look(PREV, dict, 0.3 if wait else 0.0)
    good = pstate == "ok" and _shaped(prev)
    if state == "missing":
        return (prev, "prev") if good else ({"cards": {}}, "none")
    if state == "damaged" and good:
        return prev, "prev"
    return _NotRead(prev if good else {"cards": {}}), "unreadable"


def load():
    return _read()[0]


def state():
    return _read()[1]


def _update(change, afresh=True):
    HOME.mkdir(parents=True, exist_ok=True)

    def step(ledger):
        if not _shaped(ledger):
            pstate, prev = record_file.look(PREV, dict, 0.3)
            if pstate == "ok" and _shaped(prev):
                ledger = prev
            elif not afresh:
                return record_file.SAME
            else:
                ledger = {"cards": {}}
        got = change(ledger)
        if got is record_file.SAME:
            return got
        return ledger if got is None else got

    for attempt in (1, 2):
        try:
            return record_file.update(LEDGER, step, lock=LOCK, prev=PREV, indent=1)[0]
        except record_file.Busy:
            raise
        except record_file.Unreadable:
            if not afresh or attempt == 2:
                raise
        with record_file.held(LOCK) as got:
            if got is False:
                raise record_file.Busy(LEDGER, "its lock was held")
            if record_file.look(LEDGER, dict)[0] != "damaged":
                continue
            ledger = step({})
            if ledger is record_file.SAME:
                return None
            if not isinstance(ledger, dict):
                raise TypeError("the card list is a dict")
            record_file.write_whole(LEDGER, ledger, prev=PREV, indent=1)
            return ledger
    return None


def save(ledger):
    if isinstance(ledger, _NotRead):
        raise record_file.Unreadable(LEDGER, "it could not be read, so nothing is saved over it")
    _update(lambda _was: ledger)


def _note(folder):
    from where import drive_note
    got = drive_note(folder)
    return got if isinstance(got, dict) and got.get("id") else None


def folder_today(s):
    folder, note = s.get("folder"), s.get("drive")
    if not folder or not isinstance(note, dict) or not note.get("id"):
        return folder
    try:
        here = this_computer.drive_id(folder)
        if here and str(here) == str(note["id"]):
            return folder
        root = this_computer.drive_there(note, strict=True)
        if root:
            return str(Path(root).joinpath(*[x for x in str(note.get("rel") or "").split("/") if x]))
        return None if here else folder
    except Exception:
        return folder


def _sessions(ledger):
    for entry in ledger["cards"].values():
        for s in (entry.get("sessions") or []) if isinstance(entry, dict) else []:
            if isinstance(s, dict) and isinstance(s.get("folder"), str):
                yield s


def _known_as(folder):
    return {s["folder"] for s in _sessions(_read()[0]) if s.get("drive") and same_place(folder_today(s) or "", str(folder))}


def repoint(was, now):
    moved = [0]
    also, note = set(), None

    def change(ledger):
        moved[0] = 0
        for s in _sessions(ledger):
            if (same_place(s["folder"], str(was)) or s["folder"] in also) and s["folder"] != str(now):
                s["folder"] = str(now)
                if note:
                    s["drive"] = note
                else:
                    s.pop("drive", None)
                moved[0] += 1
        return None if moved[0] else record_file.SAME
    try:
        also, note = _known_as(was), _note(now)
        _update(change, afresh=False)
    except Exception:
        return 0
    return moved[0]


def check(root, prefer=None):
    fp = fingerprint(root)
    if not fp:
        return None, None
    if fp.get("partial"):
        return fp, None
    ledger, how = _read()
    if how == "unreadable":
        return fp, None
    entry = ledger["cards"].get(key(fp))
    if not entry or not isinstance(entry, dict):
        return fp, None
    from where import locate
    live = []
    for s in entry.get("sessions", []):
        at = folder_today(s)
        if at is None:
            continue
        try:
            root, studio = locate(at)
        except SystemExit:
            continue
        if not same_card({"key": key(fp), "listing": s.get("listing")}, fp, studio=studio):
            continue
        live.append(dict(s, root=str(root), studio=str(studio)))
    if prefer and live:
        here = [s for s in live if same_place(s["root"], _resolved(prefer)) or same_place(Path(s["root"]).parent, _resolved(prefer))]
        if here:
            return fp, here[-1]
    return fp, (live[-1] if live else None)


def _resolved(path):
    try:
        return str(Path(path).expanduser().resolve())
    except OSError:
        return str(path)


def made_from(stored, studio):
    try:
        ledger, how = _read()
        if how == "unreadable":
            return None
        was = (stored.get("key") if isinstance(stored, dict) else stored) or ""
        listing = stored.get("listing") if isinstance(stored, dict) else None
        entry = ledger["cards"].get(str(was))
        if not was or not isinstance(entry, dict):
            return False
        from where import locate
        want = _resolved(studio)
        for s in entry.get("sessions") or []:
            try:
                _, there = locate(folder_today(s))
            except (SystemExit, KeyError, TypeError):
                continue
            if _resolved(there) != want and not same_place(_resolved(there), want):
                continue
            if listing and s.get("listing") and s["listing"] != listing:
                continue
            return True
        return False
    except Exception:
        return None


def register(root, session):
    fp = fingerprint(root)
    if not fp:
        sys.exit("STOP: nothing on that card to fingerprint.")
    if fp.get("partial"):
        return fp
    folder = str(Path(session).resolve())
    note, also, others = _note(folder), _known_as(folder), {}
    for s in _sessions(_read()[0]):
        if not s.get("drive") and s["folder"] not in others and os.path.isdir(s["folder"]):
            others[s["folder"]] = _note(s["folder"])

    def change(ledger):
        for s in _sessions(ledger):
            if s["folder"] in also and not same_place(s["folder"], folder):
                s["folder"], s["drive"] = folder, note
                if not note:
                    s.pop("drive")
            elif not s.get("drive") and others.get(s["folder"]):
                s["drive"] = others[s["folder"]]
        entry = ledger["cards"].setdefault(key(fp), {"fingerprint": fp, "sessions": []})
        entry["fingerprint"] = fp
        if not any(same_place(s["folder"], folder) for s in entry["sessions"]):
            row = {"folder": folder, "when": datetime.now().isoformat(timespec="seconds"), "listing": fp.get("listing")}
            if note:
                row["drive"] = note
            entry["sessions"].append(row)
    try:
        _update(change)
    except record_file.Unreadable:
        pass
    return fp


ANSWER_SECONDS = 30
QUIET_CARD = ("Your memory card has stopped answering. Nothing was copied and nothing on it was changed. "
              "Take the card out, put it back in, and say go.")


def probe(root, files=3, each=64 * 1024):
    read = 0
    for p, _ in files_on(root)[:files]:
        with open(Path(root) / p, "rb") as fh:
            fh.read(each)
        read += 1
    return read


def answers(root, limit=None, cmd=None):
    if limit is None:
        try:
            limit = float(os.environ.get("ASSISTANT_CARD_ANSWER_SECONDS") or ANSWER_SECONDS)
        except ValueError:
            limit = ANSWER_SECONDS
    cmd = cmd or [sys.executable, str(Path(__file__).resolve()), "probe", str(root)]
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return True
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if p.poll() is not None:
            return True
        time.sleep(0.1)
    try:
        p.kill()
    except OSError:
        pass
    return False


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("probe")
    pr.add_argument("card")
    f = sub.add_parser("fingerprint")
    f.add_argument("card")
    c = sub.add_parser("check")
    c.add_argument("card")
    r = sub.add_parser("register")
    r.add_argument("card")
    r.add_argument("session")
    a = ap.parse_args()
    if a.cmd == "probe":
        try:
            print(f"read the front of {probe(a.card)} files")
        except OSError as e:
            sys.exit(f"could not read the card ({e.__class__.__name__})")
        return
    if a.cmd == "fingerprint":
        print(json.dumps(fingerprint(a.card), indent=1))
    elif a.cmd == "check":
        fp, held = check(a.card)
        if not fp:
            print("empty")
        elif held:
            print(f"already safe in {held['folder']} (backed up {held['when'][:16].replace('T', ' ')})")
        else:
            print("new")
    else:
        try:
            fp = register(a.card, a.session)
        except OSError:
            sys.exit("STOP: I couldn't save my list of memory cards just now, so this card is not on it. Nothing else was changed.")
        if fp.get("partial"):
            sys.exit("STOP: part of that card can't be read, so it is not put in the card list.")
        try:
            from where import locate
            listed = made_from(kept(fp), locate(a.session)[1]) is not False
        except SystemExit:
            listed = True
        if not listed:
            sys.exit("STOP: my list of memory cards is in use right now, so this card is not on it yet. Try again in a moment.")
        print(f"registered: {fp['count']} files, {fp['bytes'] / 1e9:.1f} GB -> {a.session}")


if __name__ == "__main__":
    main()
