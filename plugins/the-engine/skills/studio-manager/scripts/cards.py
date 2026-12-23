#!/usr/bin/env python3
"""The card ledger: recognize a card the Studio has already backed up, before
a byte is copied, so "backup now" twice is harmless. ~/.studio/cards.json
maps a card's fingerprint to the session(s) that hold its photos.

A fingerprint is what the card itself tells us, read in a second or two:
the volume's UUID (when the Mac reports one), the number of files, their
total size, the first and last file names, and the first megabyte of a
handful of files hashed. Add or remove one photo and it is a different card
as far as the ledger is concerned, which is what we want: a card reused
with new photos on it must be backed up again. (Since v26, beside that key:
one hash over every file's path and size, so two photos swapped for two of
the very same size are a different card too. same_card() compares.)

The list is saved whole, under one lock, and the version before is kept as
cards.prev.json. A list that can't be read is never taken for an empty one
(load, state, check).

    python3 cards.py fingerprint /Volumes/EOS_DIGITAL
    python3 cards.py check /Volumes/EOS_DIGITAL          prints the session that holds it, or "new"
    python3 cards.py register /Volumes/EOS_DIGITAL "<session folder>"
"""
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
import record_file  # noqa: E402  (one way to save a record whole, and one way to read one back)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
from where import same_place  # noqa: E402  (two recorded paths, the same folder? case-blind on a PC)
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LEDGER = HOME / "cards.json"
PREV = HOME / "cards.prev.json"     # the card list as it was before the last save (T21, v26 drive safety)
LOCK = HOME / "cards.lock"          # held for the instant the list is read, changed and saved, by every program
SKIP_DIRS = {".fseventsd", ".Spotlight-V100", ".Trashes", ".TemporaryItems", "System Volume Information", "$RECYCLE.BIN", "_studio"}


def volume_uuid(path):
    if this_computer.WINDOWS:
        return this_computer.volume_id(path)  # a PC's own number for the card (unproven on a real PC)
    try:
        out = subprocess.run(["diskutil", "info", "-plist", str(path)], capture_output=True, timeout=10).stdout  # pc-ok: a PC returned above
        return plistlib.loads(out).get("VolumeUUID")
    except Exception:  # noqa: BLE001  (not a Mac, not a volume, diskutil missing)
        return this_computer.volume_id(path)  # None anywhere but a PC


def files_on(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.startswith("."):
                continue
            p = Path(dirpath) / fn
            try:
                files.append((p.relative_to(root).as_posix(), p.stat().st_size))
            except OSError:
                pass
    files.sort()
    return files


def fingerprint(root):
    root = Path(root)
    files = files_on(root)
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
    # D9 (v26 drive safety): one hash over EVERY file's path and size, kept BESIDE the key (key() below is
    # unchanged, so every card already in the list is still found). The key alone looks inside six files only:
    # on a card whose photos are all one size, two deleted and two new ones gave the very same key.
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
    return {
        "uuid": volume_uuid(root),
        "name": root.name,
        "count": len(files),
        "bytes": sum(s for _, s in files),
        "first": files[0][0],
        "last": files[-1][0],
        "sample": h.hexdigest()[:24],
        "listing": listing,
    }


_NAMES = {}     # a fresh fingerprint's listing -> the names it was made from (this process only: same_card's names check)


def key(fp):
    return f"{fp['count']}:{fp['bytes']}:{fp['sample']}"


def kept(fp):
    """What to keep of a fingerprint so the card can be told again later (same_card): its key and, beside it,
    its listing. For a record of the Assistant's own that remembers one card (a page-started job's)."""
    return {"key": key(fp), "listing": fp.get("listing")} if fp else None


def _names_in(studio, names):
    """Are all these names (a card's files, as files_on spells them) in that backup's own list of files?
    True, False (at least one is not), or None when it can't be told (the list can't be read, or holds nothing)."""
    try:
        state, m = record_file.look(Path(studio) / "manifest.json", dict, 0.5)
        have = m.get("files") if state == "ok" else None
        if not isinstance(have, dict) or not have:
            return None
        have = {this_computer.name_key(k) for k in have}
        return all(this_computer.name_key(n) in have for n in names)
    except (OSError, ValueError, TypeError):
        return None


def same_card(stored, fresh, studio=None, root=None):
    """Is the card whose fingerprint is `fresh` (cards.fingerprint, just made) the card that was remembered as
    `stored`? `stored` is what was kept at the time: a key as text ("count:bytes:sample", all that version 25 and
    earlier kept), or {"key", "listing"} (kept()), or a whole fingerprint. The comparison is made in the STORED
    side's own form (D9, v26 drive safety), so nothing saved before this is ever read as another card:
      - the keys must agree, as they always had to;
      - when both sides have a listing (every file's path and size), the listings must agree too;
      - when the stored side has none, and `studio` (that backup's records) is given, the names on the card are
        compared with the names in that backup's own list of files: a name the backup does not have means "not
        this backup". A list that can't be read is "can't tell", and the answer is then the old one.
    `root` (the card) is only needed for the names when `fresh` was not made in this process. Never raises."""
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


# ---- reading and saving the list (T21, v26 drive safety) ----
# The list is saved whole, under one lock, with the version before kept as cards.prev.json. A list that is there
# and can't be read is never taken for an empty one: it is read from the version before when that is good, and
# otherwise load() says so through state() and hands back an empty list that save() refuses to save over it.

class _NotRead(dict):
    """What load() hands back when the list is there and could not be read: it has the list's shape, so a
    caller that only looks carries on, and save() refuses it, so it is never saved over the real list."""


_BAD = {"version": None}    # the cards.json (size, time) that last read as damaged or in use: waited for once


def _shaped(ledger):
    return isinstance(ledger, dict) and isinstance(ledger.get("cards"), dict)


def _version():
    try:
        st = os.stat(LEDGER)
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def _read(wait=1.0):
    """(the card list, how it was read); no side effect, never raises. how:
      "ok"          read.
      "none"        no list yet, and no version before.
      "prev"        the list is damaged (cut short, not a card list), or missing while its version before is
                    there (a save that was cut off): read from the version before. The next save puts it right.
      "unreadable"  the list is there and can't be read (damaged with no good version before, or in use at this
                    moment): what comes back holds no cards and may not be saved.
    A list that is empty, cut short or in use is looked at again for about a second before it is called that,
    once per version of the file (as studio_file._read does), so a page that asks often does not wait each time."""
    before = _version()
    if before is not None and before == _BAD["version"]:
        wait = 0.0
    state, ledger = record_file.look(LEDGER, dict, wait)
    if state == "ok" and not _shaped(ledger):
        state = "damaged"       # whole JSON that is not a card list ({} with no "cards"): never "no cards at all"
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
    """The card list, {"cards": {...}}. Never raises, and always has that shape. A damaged list is read from
    the version before (cards.prev.json) and is never taken for an empty one; ask state() how the read went
    before treating "no cards" as "this card was never backed up"."""
    return _read()[0]


def state():
    """How the card list reads right now: "ok", "none" (no list yet), "prev" (read from the version before) or
    "unreadable" (it is there and can't be read: not known, look on the drive; never "known")."""
    return _read()[1]


def _update(change, afresh=True):
    """Read the list, change it, save it, as ONE step under the list's lock, keeping the version before
    (record_file.update). change(ledger) changes the list in place, or hands back a new one, or hands back
    record_file.SAME to save nothing. A damaged list is changed from its version before. Raises
    record_file.Unreadable (an OSError) when the list is in use, or its lock stays held, so nothing was saved.
    afresh: what to do when the list is damaged and there is no good version before. True (a card being put in
    the list, a whole list being saved): the damaged file's bytes are kept beside it as cards.damaged-<date>.json
    and a new list is started, since a list that could never be saved again would be a dead end (Eject my card
    would refuse every card for good). False (a change that only makes sense on rows that are there): nothing is
    saved and Unreadable is raised."""
    HOME.mkdir(parents=True, exist_ok=True)

    def step(ledger):
        if not _shaped(ledger):                     # no list yet, or whole JSON that is not a card list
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
                continue                            # put right by another program meanwhile: the usual way again
            ledger = step({})
            if ledger is record_file.SAME:
                return None
            if not isinstance(ledger, dict):
                raise TypeError("the card list is a dict")
            # prev=PREV: the damaged file is never moved away; its bytes are kept under a .damaged-... name, and
            # the one swap puts the new list in its place (record_file.write_whole)
            record_file.write_whole(LEDGER, ledger, prev=PREV, indent=1)
            return ledger
    return None


def save(ledger):
    """Save a whole list (as load() handed it over, changed), under the list's lock, keeping the version before.
    The bytes are what they always were for the same list. Refuses (record_file.Unreadable, an OSError) a list
    that load() handed back for a file it could not read: that one holds no cards, and saving it would empty
    the real list. To move a backup's rows, use repoint(), which reads, changes and saves in one step."""
    if isinstance(ledger, _NotRead):
        raise record_file.Unreadable(LEDGER, "it could not be read, so nothing is saved over it")
    _update(lambda _was: ledger)


def repoint(was, now):
    """A backup's records moved (the settle put them away): every row of the list that points at `was` now
    points at `now`. Read, change and save in one step under the list's lock, the version before kept. Needs no
    card in the reader. Never raises; returns how many rows moved (0 when none did, or when the list could not
    be read or saved: it is then left exactly as it was)."""
    moved = [0]

    def change(ledger):
        moved[0] = 0
        for entry in ledger["cards"].values():
            for s in (entry.get("sessions") or []) if isinstance(entry, dict) else []:
                if isinstance(s, dict) and same_place(s.get("folder") or "", str(was)) and s.get("folder") != str(now):
                    s["folder"] = str(now)
                    moved[0] += 1
        return None if moved[0] else record_file.SAME
    try:
        _update(change, afresh=False)
    except Exception:  # noqa: BLE001  (the list is a convenience; the photos are already where they belong)
        return 0
    return moved[0]


def check(root, prefer=None):
    """The session that already holds this card's photos and is still on disk, or None. With `prefer` (the
    folder backups are going in today), a backup of this card in THAT place comes first; else the newest.
    When the list can't be read the answer is (fingerprint, None) and state() says "unreadable": not known,
    never "known" (T21). A row counts only when it is this very card (same_card: D9)."""
    fp = fingerprint(root)
    if not fp:
        return None, None
    ledger, how = _read()
    if how == "unreadable":
        return fp, None
    entry = ledger["cards"].get(key(fp))
    if not entry or not isinstance(entry, dict):
        return fp, None
    from where import locate
    live = []
    for s in entry.get("sessions", []):
        try:
            root, studio = locate(s["folder"])  # still on disk, before or after the night settled
        except SystemExit:
            continue
        # D9: this row's own listing (rows saved by version 25 or earlier have none: then the names on the card
        # are compared with the names in that backup's list of files)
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
    """Does the card list say that the backup whose records are in `studio` was made from the card remembered as
    `stored` (a key as text, or kept())? True or False; None when the list can't be read (not known). No card
    needs to be in the reader: this compares what was kept with what the list kept (the keys must agree, and
    the listings too when both sides have one). Never raises. (D18, v26 drive safety)"""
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
                _, there = locate(s["folder"])
            except (SystemExit, KeyError, TypeError):
                continue
            if _resolved(there) != want and not same_place(_resolved(there), want):
                continue
            if listing and s.get("listing") and s["listing"] != listing:
                continue
            return True
        return False
    except Exception:  # noqa: BLE001  (anything odd in the list: not known)
        return None


def register(root, session):
    fp = fingerprint(root)
    if not fp:
        sys.exit("STOP: nothing on that card to fingerprint.")
    folder = str(Path(session).resolve())

    def change(ledger):
        entry = ledger["cards"].setdefault(key(fp), {"fingerprint": fp, "sessions": []})
        entry["fingerprint"] = fp
        if not any(same_place(s["folder"], folder) for s in entry["sessions"]):
            # D9: the listing goes in the row itself, beside the key: two cards may share a key
            entry["sessions"].append({"folder": folder, "when": datetime.now().isoformat(timespec="seconds"),
                                      "listing": fp.get("listing")})
    try:
        _update(change)      # read, change, save in one step under the list's lock; the version before is kept
    except record_file.Unreadable:
        pass                 # in use at this moment, on a PC: the card is not in the list yet; nothing else is lost
    return fp


# A card that has stopped answering (Dustin's first real backup, Nov 11: the card went quiet, the check sat in the
# middle of a read for about 15 minutes and said nothing; taking the card out and putting it back fixed it). A read
# from such a card cannot be given up from inside the program doing it, so the first touch of the card is made by a
# small program of its own: if it has not answered in ANSWER_SECONDS, it is left behind and the backup stops with
# plain words, before anything else reads the card.
ANSWER_SECONDS = 30
QUIET_CARD = ("Your memory card has stopped answering. Nothing was copied and nothing on it was changed. "
              "Take the card out, put it back in, and say go.")


def probe(root, files=3, each=64 * 1024):
    """Touch the card the way a backup first does: list it, and read the front of a few files. Returns how many
    files it read. Any error is the caller's to hear (the check says it in its own words)."""
    read = 0
    for p, _ in files_on(root)[:files]:
        with open(Path(root) / p, "rb") as fh:
            fh.read(each)
        read += 1
    return read


def answers(root, limit=None, cmd=None):
    """True when the card answers a small read within `limit` seconds (ANSWER_SECONDS). False when it does not:
    the reading program is told to stop and is not waited for (one stuck on a quiet card cannot be stopped until
    the card answers or comes out). A card that answers with an error counts as answering: the check that follows
    says what is wrong. `cmd` is for the tests (a program that never finishes)."""
    if limit is None:
        try:   # a shorter wait for the tests only
            limit = float(os.environ.get("ASSISTANT_CARD_ANSWER_SECONDS") or ANSWER_SECONDS)
        except ValueError:
            limit = ANSWER_SECONDS
    cmd = cmd or [sys.executable, str(Path(__file__).resolve()), "probe", str(root)]
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return True   # could not even start the small program: let the check itself read the card, as before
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
        fp = register(a.card, a.session)
        print(f"registered: {fp['count']} files, {fp['bytes'] / 1e9:.1f} GB -> {a.session}")


if __name__ == "__main__":
    main()
