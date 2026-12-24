#!/usr/bin/env python3
"""
The vault points to files, it never copies them (Nicole's v35, section 4: "that's the way Lightroom is").

Adding a photo or a video to the vault writes ONE line in the vault's own record and nothing else:

    <vault>/.kit/vault-points.json   {"points": {"<id>": {
        "id", "what": "photo" | "video", "name": the file's name,
        "place": where it is (kept on this computer's side only: no page is ever sent it),
        "size", "mtime", "head": a hash of its first megabyte   (how the file is known again),
        "drive": {"name", "shown", "id", "rel"} | null          (how its drive is known again; null: this computer's own disk),
        "added": when,
        "copying": the name a full copy is being made under      (written BEFORE the first byte is copied),
        "copying_sha": the hash the copy must have                (so a file of their own under that name is told apart),
        "copied": the name of the full copy in the vault's own Photos (or Footage) folder, "sha256": its hash,
        "shared": true when that copy is a photo of the vault's own that already held the same bytes (it keeps its own number),
        "vname": a video's name on the vault's reel page,
        "other": {"size", "mtime_ns", "head"}: the file that was found at that place when it was about to be used and
                 was NOT the one that was added, though its size and its time to the second said it was (N23); while
                 that file is there the item reads "changed" with nothing read, and adding it again points at it as
                 it is now}}}
    vault-points.prev.json           the version before, kept at every write

A pointed photo is a row of the vault's numbered list like any other (vault.py relist), with "pt": its id; its
number is kept under "pt:<id>" and never moves. Its 520 tile and its search words are the vault's own, made
while the file can be reached (arrange.py's previews, photo_words.py), so it can still be seen and found with its
drive unplugged; since version 14 (Dec 2) its 1600 copy is made only when it is first opened big (arrange.up_front).

The full file is copied ONLY when it is used (a reel made, slides or stories saved: `use`), or when they press
Keep a copy (`keep`): a checked copy (posts.copy_checked: hashed while written, never over a file, read back),
into the vault's own Photos or Footage folder. Once copied the line says so and the copy is what is used.
Photos the vault COPIED in earlier versions are not touched by any of this: they stay the vault's own photos.

A pointed file is never used silently when it is not the file that was added: where() says which of
    "copied"   a full copy is kept in the vault
    "here"     it is where it was, the same size and time (or only its time moved and its first megabyte is the
               one written down: a drive that keeps times its own way shifts every time and changes no byte)
    "away"     its drive is not plugged in         (hers: "This one's on Big Kahuna. Plug it in to use it.")
    "cloud"    only a placeholder is on this computer (iCloud); the computer is asked to fetch it
    "changed"  a file is there under that name, but it is not the one that was added
    "gone"     nothing is there under that name
and `use` checks the first megabyte again before a byte is copied; `for_use` is that same check for a door that
uses the file where it is (a library photo linked into a single post: library_page.resolve).

A hidden ".<name>.icloud" file (the stand-in an older Mac keeps in place of a photo that is only in iCloud) is a
photo that is NOT ON THIS COMPUTER: it is never pointed at, and never counted as nothing: point() names it in
"not_here" and its words say so.

    vault.point(paths)               (this file's point(); what the + New post kit box calls with a list of files)
    python3 vault.py add "<folder>"  points at every finished photo and video in a folder
    python3 vault.py point <files>   points at these files
    python3 vault.py keep --photo N | --video "<name>"     Keep a copy, now
    python3 vault.py points          every pointed item and where it is right now (names only)

NOT read, by design: the Photos app's library and a phone.
"""
import hashlib
import json
import os
import stat
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import posts  # noqa: E402
import this_computer  # noqa: E402

POINTS = "vault-points.json"
PREV = "vault-points.prev.json"
LOCK = "vault-points.lock"
CLOUD = "vault-cloud.json"          # {id: when the computer was asked to fetch it}: the vault's own note
HEAD = 1 << 20                      # the first megabyte: what a file is known again by
PT = "pt:"                          # a pointed photo's key in the vault's numbers: "pt:<id>"
POINTED_AS = "Added to my vault"    # a pointed video on the vault's reel page: "Added to my vault/<its name>" (her group's name)
PHOTO = frozenset(posts.PHOTO)
VIDEO = frozenset("." + e for e in this_computer.VIDEO_PICKS)       # the videos the reel pages play
POINT_VIDEOS = True                 # a folder's videos are pointed at too (theirs to confirm: v29 left videos where they were)
SAVE_EVERY = 500                    # the record is saved after this many new lines (and at the end)
NAMES_MOST = 500
CLOUD_AGAIN = 120.0                 # seconds before the computer is asked a second time for the same file
STATES = ("copied", "here", "away", "cloud", "changed", "gone")
USABLE = ("copied", "here")

# Nicole's, whole (UPDATE-v35.md, section 4).
WORDS = {
    "away": "This one's on {drive}. Plug it in to use it.",
    "cloud_getting": "Getting it from iCloud · {n}%",
    "cloud_many": "Getting {n} clips from iCloud",
    "cloud_offline": "This one's in iCloud. Connect to the internet to use it.",
    "keep": "Keep a copy",
}

# Ours, every one a draft for Dustin and Nicole. (v36 section 13, the Dec 2 review: My vault is Your library now,
# and these lines reach the library page, so they say "your library".)
OUR_WORDS = {
    "away_noname": "This one's on a drive that isn't plugged in. Plug it in to use it.",
    "cloud_getting_plain": "Getting it from iCloud…",                       # the computer gave no percent
    "cloud_many_photos": "Getting {n} photos from iCloud",
    "cloud_many_mixed": "Getting {n} photos and clips from iCloud",
    "cloud_pc": "This one's in the cloud, not on this PC yet. Open it once in File Explorer so it downloads, then use it.",
    "changed": "This one has changed since you added it to your library, so it isn't being used. Add it to your library again to use it as it is now.",
    "gone": "This one isn't where it was when you added it to your library. If you moved it, add it again from where it is now.",
    "on_drive": "On {drive}",                                               # the small label on a preview whose drive is away
    "in_cloud": "In iCloud",
    "kept": "✓ A copy is kept in your library now. The original wasn't moved.",
    "kept_already": "A copy is already kept in your library.",
    "keep_say": "A full copy in your library, so you still have it if the original goes.",
    "keep_cant": "A copy couldn't be made just now: {why}. Nothing was changed.",
    # T2 (v26 drive safety): the original is locked on the computer, and so its copy could not be finished
    "keep_locked": ("This one is locked on your {computer}, so a copy of it couldn't be made. "
                    "Unlock it (in {files}, Get Info, untick Locked) and try again. Nothing was changed."),
    "keep_locked_pc": ("This one is marked read-only on your {computer}, so a copy of it couldn't be made. "
                       "Untick Read-only (in {files}, Properties) and try again. Nothing was changed."),
    "mismatch": "The copy didn't match the original, so it isn't being used. The original wasn't touched. Tell the Assistant.",
    "no_name": "There are too many files with that name in your library already. Tell the Assistant.",
    "busy": "Your library is being changed right now. Try again in a moment.",
    "not_pointed": "That one is already a file of your library's own. Nothing to copy.",
    "no_item": "That isn't in your library.",
    "added": "Added {what} to your library. {they} where {are}: nothing was copied or moved.",
    "already_some": " {n} {were} already in your library.",
    "already_all": "{those} already in your library. Nothing was changed.",
    "left": " {n} file{s} left out: not finished photos or videos.",
    "unread": " {n} file{s} could not be read and {were} left out.",
    "cloud_note": " {n} {are} in iCloud: {they} down when you use {them}.",
    # D13 (v26 drive safety): an older Mac's hidden stand-in for a photo that is only in iCloud. Said, never skipped in silence
    "not_here": (" {n} more {are} only in iCloud, not on this {computer} yet, so {they} added. "
                 "Open that folder in {files}, download {them}, then add {them} again."),
    "not_here_only": ("Nothing was added: {what} there {are} only in iCloud, not on this {computer} yet. "
                      "Open that folder in {files}, download {them}, then add {them} again."),
    "none": "No finished photos or videos there. Nothing was added.",
    # D1 (v26 drive safety): a folder inside the one they added would not open (its permissions, a drive going)
    "shut": " {n} folder{s} in there couldn't be opened, so nothing in {it} was added. Once {it} can be opened, add this folder again.",
    "shut_only": "That folder, or a folder in it, couldn't be opened, so nothing was added. Check that it opens, then add it again.",
    "working": "Adding {n} of {of}…",
    "starting": "Looking at what is in there…",
    "stopped": "Adding stopped before it finished. Nothing is lost and nothing was moved; add the same folder again to finish.",
    "cant_read_points": ("I can't read your library's record of the files it points to right now, so nothing was changed. "
                         "Try again in a moment. If it keeps happening, tell the Assistant."),
    "damaged_points": ("Your library's record of the files it points to is damaged, and there is no earlier copy of it to fall "
                       "back on, so nothing was changed: none of those photos was dropped from your library. The damaged "
                       "file is left where it is. Tell the Assistant."),
    # a photo the library's list names and its record of places no longer knows: the last ones added, when that record was
    # damaged or missing and the version before it is the one being used (the review of Dec 24)
    "lost_one": "I've lost track of where this one is. It wasn't deleted or moved. Add it to your library again from the folder it's in.",
    "lost_label": "Add it again",
    # the record is gone and nothing earlier is beside it, while the library's list still names what it pointed at (Dec 24)
    "lost_points": ("Your library's record of the files it points to is missing, and there is no earlier copy of it, so nothing "
                    "was changed: your photos are where they were, and the library still lists them. Tell the Assistant."),
}


def _vault():
    import vault
    return vault


def _kit():
    import kit as kit_mod
    return kit_mod


def _nfc(s):
    return unicodedata.normalize("NFC", str(s))


def _fold(s):
    return _nfc(s).casefold()


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def head_hash(path):
    """A hash of the file's first megabyte (the whole file when it is smaller)."""
    with open(path, "rb") as f:
        return hashlib.sha256(f.read(HEAD)).hexdigest()


def what_of(name):
    ext = Path(str(name)).suffix.lower()
    return "photo" if ext in PHOTO else "video" if ext in VIDEO else None


def stub_for(name):
    """D13 (v26 drive safety). The name of the photo or video a hidden iCloud stand-in stands for (".IMG_9005.JPG.icloud"
    is "IMG_9005.JPG"), when it is a kind the library takes; else None. By the name alone: nothing is opened."""
    n = str(name)
    if len(n) <= 8 or not n.startswith(".") or not n.lower().endswith(".icloud"):
        return None
    real = n[1:-7]
    kind = what_of(real)
    if real.startswith(".") or kind is None or (kind == "video" and not POINT_VIDEOS):
        return None
    return real


def new_id(name, size, head, mtime):
    """A pointed file's id: its name, its size and its first megabyte (its time when the bytes can't be read: a
    cloud placeholder). The same file added twice is the same id."""
    mark = head if head else f"t{int(mtime)}"
    return hashlib.sha1(f"{_fold(name)}|{int(size)}|{mark}".encode("utf-8")).hexdigest()[:12]


# ---------- the record ----------

_CACHE = {}                         # the points file -> ((time, size), {id: point})


def _clean(d):
    pts = d.get("points") if isinstance(d, dict) else None
    out = {}
    for k, p in (pts or {}).items() if isinstance(pts, dict) else ():
        if (isinstance(k, str) and isinstance(p, dict) and p.get("what") in ("photo", "video") and isinstance(p.get("name"), str)
                and p["name"] and isinstance(p.get("place"), str) and p["place"] and type(p.get("size")) is int):
            out[k] = dict(p, id=k)
    return out


def load(vault_kit):
    """Every pointed item, for a READER (a page, a count): {id: point}. A file that can't be read reads as empty;
    anything that WRITES asks _for_write, which never takes "can't read" for "empty"."""
    f = Path(vault_kit) / ".kit" / POINTS
    try:
        st = f.stat()
    except FileNotFoundError:
        # gone, and the Assistant never takes it away: the version before, when there is one ("lost" is not "empty")
        return _clean(_read_json(f.with_name(PREV)))
    except OSError:
        return {}
    key = (st.st_mtime_ns, st.st_size)
    hit = _CACHE.get(str(f))
    if hit and hit[0] == key:
        return hit[1]
    try:
        pts = _clean(json.loads(f.read_text(encoding="utf-8")))
    except OSError:
        return {}
    except ValueError:
        # damaged: the version before is read (the next write keeps the damaged file aside and starts from it too)
        return _clean(_read_json(f.with_name(PREV)))
    if len(_CACHE) > 20:
        _CACHE.clear()
    _CACHE[str(f)] = (key, pts)
    return pts


def why_unreadable(vault_kit):
    """The plain words when the record is there and a list made now would drop every pointed photo, else None:
    it can't be read right now (a drive hiccup, a refusal), or it is damaged and there is no version before to
    fall back on ("can't read it" is never "it is empty"). No record at all is fine when nothing says there was
    one: no version before, and no pointed photo on the library's own numbered list (else it is LOST). A damaged or
    missing one with a version before reads as that version (load, _for_write)."""
    hid = Path(vault_kit) / ".kit"
    lost = False
    try:
        raw = (hid / POINTS).read_bytes()
    except FileNotFoundError:
        lost, raw = True, b""
    except OSError:
        return OUR_WORDS["cant_read_points"]
    if not lost and _record(raw) is not None:
        return None
    try:
        before = (hid / PREV).read_bytes()
    except FileNotFoundError:
        if lost:
            return OUR_WORDS["lost_points"] if _listed(hid) else None
        return OUR_WORDS["damaged_points"]
    except OSError:
        return OUR_WORDS["cant_read_points"]
    return None if _record(before) is not None else OUR_WORDS["damaged_points"]


def lost_ids(vault_kit, rows, pts=None):
    """The ids of pointed photos these rows of the library's list name and the record no longer has: its last save was
    lost and the one before is being used. Nothing in the Assistant takes a line out of that record, so such a photo
    is LOST, never taken out: it stays on the list and says so (lost_at). An empty set while the record can't be read
    at all (why_unreadable has its own words)."""
    pts = load(vault_kit) if pts is None else pts
    out = {x["pt"] for x in rows if isinstance(x, dict) and isinstance(x.get("pt"), str) and x["pt"] and x["pt"] not in pts}
    return out if out and readable(vault_kit) else set()


def lost_at():
    """What a page is told about such a photo, as at() says it."""
    return {"s": "gone", "w": OUR_WORDS["lost_one"], "l": OUR_WORDS["lost_label"]}


def _listed(hid):
    """Does the library's own numbered list still name a photo it points at?"""
    rows = _read_json(Path(hid) / "sheet.json").get("photos")
    return any(isinstance(x, dict) and isinstance(x.get("pt"), str) and x["pt"] for x in rows) if isinstance(rows, list) else False


def readable(vault_kit):
    """True when a list made now would not drop a pointed photo (why_unreadable says why not)."""
    return why_unreadable(vault_kit) is None


def _record(raw):
    """The record in these bytes (a dict), or None when they are not one."""
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, AttributeError):
        return None
    return d if isinstance(d, dict) else None


def _read_json(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _for_write(vault_kit):
    """The points for whoever is about to WRITE them, under the lock. There and not readable this moment: Trouble,
    nothing is written ("can't read it" is never "it is empty", or every pointed photo would drop off the list).
    Damaged: the version before is used, and the damaged file is kept beside it under a dated name. Damaged with
    no version before that reads as a record: Trouble too, and the damaged file is left as it is (a first add of
    hundreds of files is one save, so there may be no version before; "empty" would lose every one of them)."""
    V = _vault()
    hid = Path(vault_kit) / ".kit"
    f = hid / POINTS
    try:
        raw = f.read_bytes()
    except FileNotFoundError:
        why = why_unreadable(vault_kit)         # gone with no version before, and the list still names what it held
        if why:
            raise V.Trouble(why)
        return {k: dict(v) for k, v in _clean(_read_json(hid / PREV)).items()}      # {} when there never was one
    except OSError:
        raise V.Trouble(OUR_WORDS["cant_read_points"])
    d = _record(raw)
    if d is not None:
        return {k: dict(v) for k, v in _clean(d).items()}
    try:
        before_raw = (hid / PREV).read_bytes()
    except FileNotFoundError:
        raise V.Trouble(OUR_WORDS["damaged_points"])
    except OSError:
        raise V.Trouble(OUR_WORDS["cant_read_points"])
    if _record(before_raw) is None:
        raise V.Trouble(OUR_WORDS["damaged_points"])
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    try:
        tmp = hid / f".vault-points.damaged-{stamp}.tmp"
        tmp.write_bytes(raw)
        for i in range(1, 100):                 # never over one already kept
            if this_computer.rename_new(tmp, hid / f"vault-points.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json"):
                break
        else:
            tmp.unlink()                        # our own scratch copy
    except OSError:
        pass
    return {k: dict(v) for k, v in _clean(_record(before_raw)).items()}


def _save(vault_kit, pts):
    """Whole or not at all; the version before kept beside it (only one that reads as a record)."""
    V = _vault()
    hid = Path(vault_kit) / ".kit"
    f = hid / POINTS
    if _TIMES:
        _times_now(pts)                         # T50: a photo whose time moved and whose bytes did not
    if _COPY_TIMES:
        _copy_times_now(vault_kit, pts)
    try:
        was = f.read_bytes()
        if isinstance(json.loads(was.decode("utf-8")), dict):
            tmp = hid / f".{PREV}.{os.getpid()}.tmp"
            tmp.write_bytes(was)
            this_computer.replace(tmp, hid / PREV)
    except (OSError, ValueError, UnicodeDecodeError):
        pass
    V._write_whole(f, {"points": {k: {a: b for a, b in p.items() if a != "id"} for k, p in sorted(pts.items())}})
    _CACHE.pop(str(f), None)


class _Held:
    """The vault's points lock, with plain words when another run holds it."""

    def __init__(self, vault_kit, wait=30.0):
        self.cm = _kit()._held(Path(vault_kit) / ".kit" / LOCK, wait)

    def __enter__(self):
        if self.cm.__enter__() is False:
            self.cm.__exit__(None, None, None)
            raise _vault().Trouble(OUR_WORDS["busy"])
        return self

    def __exit__(self, *a):
        return self.cm.__exit__(*a)


# ---------- where a pointed file is right now ----------

_ROOTS = {}                         # (a drive's id, its name) -> (when asked, where it is plugged in or None)
ROOTS_FOR = 2.0                     # seconds a "which drives are plugged in" answer is kept


def _root(drive):
    key = (drive.get("id"), drive.get("name"))
    hit = _ROOTS.get(key)
    now = time.time()
    if hit and now - hit[0] < ROOTS_FOR:
        return hit[1]
    got = this_computer.drive_there(drive)
    if len(_ROOTS) > 200:
        _ROOTS.clear()
    _ROOTS[key] = (now, got)
    return got


def forget_drives():
    """For a test (and a long job): ask again which drives are plugged in."""
    _ROOTS.clear()


def copy_dir(vault_kit, pt):
    return Path(vault_kit) / ("Photos" if pt["what"] == "photo" else "Footage")


def _note_copy(pt, path):
    """What the copy looks like on disk (its size and its time), written into the record beside its name, so a
    file saved over under that name is known for what it is (review of v12: a `shared` copy is a photo of the
    vault's OWN, theirs to re-export over, and the pointed photo read whatever was under the name)."""
    try:
        st = Path(path).stat()
        pt["copied_size"], pt["copied_mtime"] = st.st_size, int(st.st_mtime)
    except OSError:
        pt.pop("copied_size", None)
        pt.pop("copied_mtime", None)


def copy_of(vault_kit, pt, verify=False):
    """The full copy kept in the vault, when the record says there is one and it is there AND it is still the copy
    that was made: the same size as the original it copied (a copy is the original byte for byte) and, when the
    record kept them, the size and time the copy had when it was made. `verify` reads the file and compares its
    hash with the one recorded (a press: `use` asks for it; a page's listing reads none on an ordinary day). A file under that
    name whose time alone moved (T50: the Assistant folder on a FAT32 drive when the clocks change) is asked for its
    first megabyte, as an original is, or for the whole of it with `verify`. A file under that
    name that is not the copy any more (saved over, replaced) is nobody's copy: None, and nothing is touched; the
    pointed photo is then read from its original where it is, or said to be away. An older record (no copied_size)
    is held to the original's size alone."""
    name = pt.get("copied")
    if not isinstance(name, str) or not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    p = copy_dir(vault_kit, pt) / name
    try:
        if not p.is_file() or p.is_symlink():
            return None
        st = p.stat()
    except OSError:
        return None
    want_size = pt.get("copied_size") if isinstance(pt.get("copied_size"), int) else pt.get("size")
    if isinstance(want_size, int) and st.st_size != want_size:
        return None
    hashed = verify and isinstance(pt.get("sha256"), str) and bool(pt["sha256"])
    moved = isinstance(pt.get("copied_mtime"), int) and int(st.st_mtime) != pt["copied_mtime"]
    if moved and not hashed and not _head_is(p, st, pt.get("head")):
        return None                             # T50: only its time moved when its first megabyte is still the one written down
    if hashed:
        try:
            if _vault()._sha(p) != pt["sha256"]:
                return None
        except OSError:
            return None
    if moved and isinstance(pt.get("id"), str):
        if len(_COPY_TIMES) > SAME_MOST:
            _COPY_TIMES.clear()
        _COPY_TIMES[pt["id"]] = (str(p), st.st_size, st.st_mtime_ns, pt["copied_mtime"])
    return p


def _drop_copy(pt):
    """The record forgets a copy that is no longer the copy (the file under its name stays where it is, untouched:
    it is theirs now, or always was). The pointed photo is read from its original again."""
    for k in ("copied", "copied_at", "copied_size", "copied_mtime", "sha256", "shared"):
        pt.pop(k, None)


def place_now(pt):
    """(where the file should be right now, None) or (None, the drive's name) when its drive is not plugged in.
    A drive that came back under another letter or name is followed by its own number."""
    drive = pt.get("drive") if isinstance(pt.get("drive"), dict) else None
    if drive is None:
        return Path(pt["place"]), None
    root = _root(drive)
    if root is None:
        return None, str(drive.get("shown") or drive.get("name") or "")
    rel = drive.get("rel")
    if isinstance(rel, str) and rel and ".." not in rel.split("/"):
        return Path(root).joinpath(*rel.split("/")), None
    return Path(pt["place"]), None


def where(vault_kit, pt):
    """{"state": one of STATES, "path": the file to read (the copy, or the original where it is) or None,
    "drive": the drive's name when it is away}. Reads the file's first megabyte only when its time moved and its
    size did not (T50, _same_head); otherwise never a byte."""
    c = copy_of(vault_kit, pt)
    if c is not None:
        return {"state": "copied", "path": c, "drive": ""}
    w = _where_now(pt)
    if w["state"] == "gone" and isinstance(pt.get("drive"), dict):
        # "which drives are plugged in" is remembered for a moment: a drive pulled a second ago is asked about
        # again before its file is called gone
        _ROOTS.pop((pt["drive"].get("id"), pt["drive"].get("name")), None)
        w = _where_now(pt)
    return w


# T50 (v26 drive safety). A drive that keeps times its own way (FAT32 stores the clock's time with no zone, so
# every file's time moves an hour when the clocks change) shifts a file's time and changes no byte. A file of the
# recorded size whose time is not the recorded one is asked one more thing before it is called changed: is its
# first megabyte the one written down when it was added? The second check post kits that point already have
# (kit_points._same_head). A point with no first megabyte written down (it was only in iCloud when it was added)
# can't be asked, and reads "changed" as before.
_SAME = {}                          # (place, size, time in ns, first megabyte) -> is its first megabyte still that one
_TIMES = {}                         # a pointed PHOTO's id -> that key: only its time moved; the record's time follows at the next save
_COPY_TIMES = {}                    # a pointed item's id -> (its kept copy's place, size, time in ns, the time on record): the same for the copy
SAME_MOST = 50000                   # a big library whose every time moved at once: remembered, so a page's next listing reads nothing again


def _head_is(p, st, head):
    """Is `head` this file's first megabyte? One megabyte read, once per file and time in this run. Can't be read,
    or nothing to compare with: no."""
    if not isinstance(head, str) or not head:
        return False
    key = (str(p), st.st_size, st.st_mtime_ns, head)
    if key not in _SAME:
        if len(_SAME) > SAME_MOST:
            _SAME.clear()
        try:
            _SAME[key] = head_hash(p) == head
        except OSError:
            return False
    return _SAME[key]


def _same_head(p, st, pt):
    """A file of the recorded size whose time is not the recorded one: is it still the file that was added (its
    first megabyte is the recorded one)?"""
    if not _head_is(p, st, pt.get("head")):
        return False
    if pt.get("what") == "photo" and isinstance(pt.get("id"), str):
        if len(_TIMES) > SAME_MOST:
            _TIMES.clear()
        _TIMES[pt["id"]] = (str(p), st.st_size, st.st_mtime_ns, pt["head"])
    return True


def _times_now(pts):
    """Just before a save: a pointed PHOTO whose time moved and whose bytes did not (_same_head said so in this
    run) gets the time it has today written down, so the megabyte is not read again next time. Only when the file
    is still at that place with that size and that time at this moment, and the line still holds that first
    megabyte; anything else is left exactly as it is. A VIDEO's recorded time is never brought up to date: its key
    on the reel page is made from it (video_key), and a reel's clips name their video by that key."""
    for i, (place, size, ns, head) in list(_TIMES.items()):
        pt = pts.get(i)
        if pt is None or pt.get("what") != "photo" or pt.get("head") != head or pt.get("size") != size:
            continue
        try:
            p, _away = place_now(pt)
            if p is None or str(p) != place:
                continue
            st = p.stat()
        except OSError:
            continue
        if st.st_size == size and st.st_mtime_ns == ns:
            pt["mtime"] = int(st.st_mtime)
        _TIMES.pop(i, None)


def _copy_times_now(vault_kit, pts):
    """The same for a kept copy's own time (no key is made from it, so a video's follows too)."""
    for i, (place, size, ns, was) in list(_COPY_TIMES.items()):
        pt = pts.get(i)
        if pt is None or not pt.get("copied") or pt.get("copied_mtime") != was:
            continue
        p = copy_dir(vault_kit, pt) / pt["copied"]
        try:
            st = p.stat()
        except OSError:
            continue
        if str(p) == place and st.st_size == size and st.st_mtime_ns == ns:
            pt["copied_mtime"] = int(st.st_mtime)
        _COPY_TIMES.pop(i, None)


def _where_now(pt):
    p, away = place_now(pt)
    if p is None:
        return {"state": "away", "path": None, "drive": away}
    try:
        if this_computer.cloud_only(p):
            return {"state": "cloud", "path": None, "drive": "", "at": p}
        st = p.stat()
        if p.is_symlink() or not p.is_file():
            return {"state": "gone", "path": None, "drive": ""}
    except OSError:
        return {"state": "gone", "path": None, "drive": ""}
    if st.st_size != pt["size"]:
        return {"state": "changed", "path": None, "drive": ""}
    if int(st.st_mtime) != pt.get("mtime") and not _same_head(p, st, pt):
        return {"state": "changed", "path": None, "drive": ""}     # guard: a file saved again is never used silently
    if _is_other(pt, st):
        return {"state": "changed", "path": None, "drive": ""}     # N23: seen to be another file when it was about to be used
    return {"state": "here", "path": p, "drive": ""}


def _is_other(pt, st):
    """N23. Is the file with these facts the one a door already found to be ANOTHER file than the one added (its
    first megabyte was not the recorded one, though its size and its time to the second were)? From the record's
    own note; nothing is read."""
    o = pt.get("other")
    return isinstance(o, dict) and o.get("size") == st.st_size and o.get("mtime_ns") == st.st_mtime_ns


def _other_seen(path, head):
    """What to write down about the file at `path` whose first megabyte is `head` and not the recorded one."""
    st = Path(path).stat()
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "head": head}


def _note_other(vault_kit, pid, seen):
    """N23. Write that note into the record (under the lock, whole, the version before kept), so that from now on
    every page says "changed" for it without reading a byte, and adding it to the library again points at it as it
    is now: the way out the line gives. A record that is busy or can't be read: the note is missed, nothing else;
    the door that asked has refused the file either way."""
    try:
        with _Held(vault_kit, wait=0.5):        # a moment only: a press with several of these never waits on a long add
            pts = _for_write(vault_kit)
            pt = pts.get(pid)
            if pt is None or pt.get("copied") or pt.get("other") == seen:
                return
            pt["other"] = seen
            _save(vault_kit, pts)
    except (Exception, SystemExit):  # noqa: BLE001  (vault.Trouble, a drive that refuses)
        pass


def for_use(vault_kit, pt):
    """N23 (v26 drive safety). where(), asked at the moment the full-size file is about to be USED where it is (a
    library photo linked or copied into a single post). A file that reads "here" by its size and its whole-second
    time is also asked for its first megabyte: one saved again at the same size within the same second is another
    file, and reads "changed" like any saved-again photo; that is written into the record ("other"), so the pages
    say so from then on and adding it again mends it. One megabyte read, every time (a press is never answered
    from memory). A point with no first megabyte written down (it was only in iCloud when it was added) can't be
    asked, and a file that can't be read at this instant is left to the reader that opens it: both as where() says.
    A page that only looks calls where(), which reads nothing on an ordinary day."""
    w = where(vault_kit, pt)
    head = pt.get("head")
    if w["state"] != "here" or not isinstance(head, str) or not head:
        return w
    try:
        now = head_hash(w["path"])
        if now == head:
            return w
        seen = _other_seen(w["path"], now)
    except OSError:
        return w
    if isinstance(pt.get("id"), str):
        _note_other(vault_kit, pt["id"], seen)                  # written down: the pages say so too, and add-again mends it
    return {"state": "changed", "path": None, "drive": ""}     # guard: a file saved again is never used silently


def file_of(vault_kit, pt):
    """The file a reader may open for this item right now, or None (away, in the cloud, changed, gone)."""
    return where(vault_kit, pt)["path"]


def _cloud_notes(vault_kit):
    d = _read_json(Path(vault_kit) / ".kit" / CLOUD)
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, (int, float))}


def _ask_cloud(vault_kit, pt, at):
    """Ask the computer to fetch a cloud-only file (at most every CLOUD_AGAIN seconds for one file). True when
    it was asked now or a little while ago."""
    notes = _cloud_notes(vault_kit)
    now = time.time()
    if now - notes.get(pt["id"], 0) < CLOUD_AGAIN:
        return True
    if not this_computer.cloud_fetch(at):
        return False
    notes = {k: v for k, v in notes.items() if now - v < 86400}
    notes[pt["id"]] = now
    try:
        _vault()._write_whole(Path(vault_kit) / ".kit" / CLOUD, notes)
    except OSError:
        pass
    return True


def line(vault_kit, pt, w=None, ask=False):
    """The plain words for an item that can't be used right now ("" when it can). `ask`: a cloud-only file is
    asked for (they picked it)."""
    w = w or where(vault_kit, pt)
    s = w["state"]
    if s in USABLE:
        return ""
    if s == "away":
        return WORDS["away"].format(drive=w["drive"]) if w["drive"] else OUR_WORDS["away_noname"]
    if s == "cloud":
        if this_computer.WINDOWS:
            return OUR_WORDS["cloud_pc"]
        if this_computer.online() is False:
            return WORDS["cloud_offline"]
        asked = _ask_cloud(vault_kit, pt, w.get("at")) if ask else pt["id"] in _cloud_notes(vault_kit)
        if ask and not asked:
            return WORDS["cloud_offline"]
        n = this_computer.cloud_percent(w.get("at"))
        return WORDS["cloud_getting"].format(n=n) if n is not None else OUR_WORDS["cloud_getting_plain"]
    return OUR_WORDS[s]


def label(w):
    """The small label on a preview that can't be used right now: the drive's name, or In iCloud. "" otherwise."""
    if w["state"] == "away" and w["drive"]:
        return OUR_WORDS["on_drive"].format(drive=w["drive"])
    if w["state"] == "cloud":
        return OUR_WORDS["in_cloud"]
    return ""


def getting(vault_kit):
    """Her line while several come down: "Getting 3 clips from iCloud" ("" when none is being fetched)."""
    notes = _cloud_notes(vault_kit)
    if not notes:
        return ""
    pts = load(vault_kit)
    photos = clips = 0
    for i in notes:
        pt = pts.get(i)
        if pt is not None and where(vault_kit, pt)["state"] == "cloud":
            photos += pt["what"] == "photo"
            clips += pt["what"] == "video"
    if photos + clips < 2:
        return ""
    if not photos:
        return WORDS["cloud_many"].format(n=clips)
    return (OUR_WORDS["cloud_many_photos"] if not clips else OUR_WORDS["cloud_many_mixed"]).format(n=photos + clips)


# ---------- what the vault's list and pages ask ----------

def photos(vault_kit):
    """The pointed photos, oldest first: [point]."""
    return sorted((p for p in load(vault_kit).values() if p["what"] == "photo"), key=lambda p: (str(p.get("added") or ""), p["id"]))


def copy_names(vault_kit, what):
    """The names in the vault's own Photos (or Footage) folder that are a pointed item's full copy, MADE by the
    vault, folded: those files are the pointed item's, never a second photo of the vault's own. Never a file of the
    vault's own that happened to hold the same bytes already (`shared`: it keeps its own number), and a copy being
    made (`copying`) only when the file under that name is the one being made (its hash is the one written down
    before the first byte): a file of their own put there under the same name is theirs."""
    out = set()
    folder = Path(vault_kit) / ("Photos" if what == "photo" else "Footage")
    V = _vault()
    for p in load(vault_kit).values():
        if p["what"] != what:
            continue
        if isinstance(p.get("copied"), str) and p["copied"] and not p.get("shared"):
            out.add(_fold(p["copied"]))
        name, want = p.get("copying"), p.get("copying_sha")
        if isinstance(name, str) and name and isinstance(want, str) and want:
            try:
                f = folder / name
                if f.is_file() and not f.is_symlink() and V._sha(f) == want:
                    out.add(_fold(name))
            except OSError:
                pass
    return out


def number_ids(vault_kit):
    """{a pointed photo's vault number: its id}."""
    V = _vault()
    return {n: k[len(PT):] for k, n in V._state(vault_kit)["numbers"].items() if k.startswith(PT)}


def at(vault_kit, pt):
    """What a page is told about a pointed item: None when it can be used, else {"s": state, "w": the line,
    "l": the small label}. No path, no file name."""
    w = where(vault_kit, pt)
    if w["state"] in USABLE:
        return None
    return {"s": w["state"], "w": line(vault_kit, pt, w), "l": label(w)}


def video_key(pt):
    """A pointed video's key on the vault's reel page: reel_page.member_key's recipe from what the record holds,
    so it is the same key with the drive unplugged, and before and after a full copy is kept."""
    return hashlib.sha1(f"{POINTED_AS}/{pt.get('vname') or pt['name']}|{pt['size']}|{int(pt.get('mtime') or 0)}".encode("utf-8")).hexdigest()[:12]


def videos(vault_kit):
    """The pointed videos as the vault's reel page lists them: [{"pt": id, "name": "Added to my vault/<name>",
    "key", "path": where it would be read (may not be there), "size", "state", "words"}]."""
    out = []
    for p in sorted((p for p in load(vault_kit).values() if p["what"] == "video"), key=lambda p: _fold(p.get("vname") or p["name"])):
        w = where(vault_kit, p)
        out.append({"pt": p["id"], "name": POINTED_AS + "/" + (p.get("vname") or p["name"]), "key": video_key(p),
                    "path": w["path"] if w["path"] is not None else Path(p["place"]), "size": p["size"],
                    "state": w["state"], "words": line(vault_kit, p, w), "label": label(w)})
    return out


# ---------- pointing ----------

def _pointed_places(vault_kit):
    """ours (kit points): the files the post kits that point already have in the vault, by place: {folded path: the real
    spelling}. A photo, or a video of a kit's footage (the vault lists those; a talking video it does not). Each place
    is where the file would be right now (a drive back under another letter is followed); nothing is opened."""
    V = _vault()
    out = {}
    for m in V.members(vault_kit):
        if not V.points_at(m["path"]):
            continue
        import kit_points
        for pt in kit_points.load(m["path"]).values():
            if pt["what"] == "video" and "footage" not in kit_points._roles(pt):
                continue
            try:
                now, _away = place_now(pt)
            except (OSError, ValueError, TypeError, KeyError):
                now = None
            for q in {pt["place"], str(now) if now is not None else pt["place"]}:
                out[_fold(os.path.normcase(os.path.abspath(q)))] = q
    return out


def _refuse_place(vault_kit, p, member_dirs, content, home, pointed=()):
    """Why a file is not pointed at: "own" (the vault's own folder), "shoot" (a post kit's own: already in, from
    its shoot), "inside" (anything else of the Assistant's), or None."""
    V = _vault()
    if V._inside(p, vault_kit):
        return "own"
    for d in member_dirs:
        if V._inside(p, d):
            return "shoot"
    if pointed and _fold(os.path.normcase(os.path.abspath(str(p)))) in pointed:
        return "shoot"                              # ours (kit points): a post kit points at this very file: in, from its shoot
    if content is not None and V._inside(p, content):
        return "inside"
    if home is not None and V._inside(p, home) and not V._inside(p, Path(home) / posts.DROP_NAME):
        return "inside"
    return None


def _free_vname(name, taken):
    p = Path(name)
    for i in range(1, NAMES_MOST + 1):
        cand = name if i == 1 else f"{p.stem} ({i}){p.suffix}"
        if _fold(cand) not in taken:
            return cand
    return None


def point(paths, vault_kit=None, progress=None, left=None, shut=None):
    """Add files to the vault by POINTING at them where they are: nothing is copied, nothing is moved, the files
    are only read (their first megabyte, to know them again). `paths`: any number of files, from anywhere. Makes
    the vault if there is none. Safe to run twice (the second adds nothing); a run cut off loses nothing (only
    the vault's own record is written, whole).

    Returns {"ok", "added", "there", "photos", "videos", "cloud", "left": {kind: n}, "unread": [names],
             "not_here": [the names of photos and videos that are only in iCloud: a hidden ".<name>.icloud" stand-in
                          is all this computer has of them (D13); never pointed at, never counted as nothing],
             "ids": [the ids of everything named that is now in the vault], "words"}.
    Raises vault.Trouble (plain words) when the vault's record can't be read right now."""
    V = _vault()
    if vault_kit is None:
        vault_kit, _made = V.ensure()
    vault_kit = Path(vault_kit)
    if not V.is_vault(vault_kit):
        raise V.Trouble("That folder isn't the vault. Nothing was changed.")
    res = {"ok": False, "added": 0, "there": 0, "photos": 0, "videos": 0, "cloud": 0, "left": dict(left or {}), "unread": [], "ids": [],
           "not_here": [], "shut": list(shut or [])}        # shut (D1): folders point_folder could not open, named by it
    paths = [Path(str(p)).expanduser() for p in paths]
    content = vault_kit.parent
    try:
        home = posts.home()
    except (Exception, SystemExit):  # noqa: BLE001
        home = None
    member_dirs = []
    for m in V.members(vault_kit):
        member_dirs.append(m["path"])
        ph = V._member_photos(m["path"])
        if ph is not None:
            member_dirs.append(ph)
    pointed = _pointed_places(vault_kit)
    with _Held(vault_kit):
        pts = _for_write(vault_kit)
        by_place = {}
        for p in pts.values():
            by_place.setdefault(str(p["place"]), p)
        vnames = {_fold(p.get("vname") or p["name"]) for p in pts.values() if p["what"] == "video"}
        own_sizes = V._own_by_size(vault_kit)   # the vault's own photos by size: an earlier copy is found by its bytes, whatever its name
        shoots, shoot_seen, own_seen = None, {}, {}
        fresh = 0
        if progress:
            progress(0, len(paths))
        for i, p in enumerate(paths, 1):
            what = what_of(p.name)
            try:
                real = stub_for(p.name)
                if real is not None and not p.is_symlink() and p.is_file():
                    # D13 (v26 drive safety): an older Mac's hidden stand-in for a photo or video that is only in
                    # iCloud. With the file itself beside it, the stand-in is a leftover and counts as it always
                    # did. A file the library already points at there is in already (it reads "in iCloud" on its
                    # tile). Anything else is a photo that is not on this computer: named, never pointed at.
                    at = Path(os.path.abspath(str(p.with_name(real))))
                    if not os.path.lexists(str(at)):
                        old = next((x for k, x in by_place.items() if this_computer.same_place(k, str(at))), None)
                        if old is not None:
                            res["there"] += 1
                            res["ids"].append(old["id"])
                        else:
                            res["not_here"].append(_nfc(real))
                        continue
                if p.name.startswith(".") or what is None or (what == "video" and not POINT_VIDEOS):
                    res["left"]["other file"] = res["left"].get("other file", 0) + 1
                    continue
                if p.is_symlink():
                    res["left"]["link"] = res["left"].get("link", 0) + 1
                    continue
                p = Path(os.path.abspath(str(p)))
                cloud = this_computer.cloud_only(p)
                st = p.stat()
                if not cloud and not p.is_file():
                    raise OSError("not a file")
                why = _refuse_place(vault_kit, p, member_dirs, content, home, pointed)
                if why in ("own", "shoot"):
                    res["there"] += 1               # the vault's own, or a shoot's own photo: in the vault already
                    continue
                if why:
                    res["left"]["file of the Assistant's own"] = res["left"].get("file of the Assistant's own", 0) + 1
                    continue
                size, mtime = st.st_size, int(st.st_mtime)
                old = next((x for k, x in by_place.items() if this_computer.same_place(k, str(p))), None)
                if old is not None and old["size"] == size and old.get("mtime") == mtime and not _is_other(old, st):
                    res["there"] += 1
                    res["ids"].append(old["id"])
                    continue
                head = None if cloud else head_hash(p)
                if old is not None and not old.get("copied") and not old.get("copying"):
                    if head and old.get("head") == head and old["size"] == size:
                        # T50 (v26 drive safety): the same place, the same size, the same first megabyte: the file
                        # that was added, and only its time moved. In the library already; nothing is "added". A
                        # photo's recorded time follows; a video's stays (its key is made from it: video_key)
                        if what == "photo":
                            old["mtime"] = mtime
                            fresh += 1
                        if old.pop("other", None) is not None:
                            fresh += 1              # N23: the file that was added is back at its place
                        res["there"] += 1
                        res["ids"].append(old["id"])
                        continue
                    # the same place, a file that changed since: adding it again points at it as it is now
                    old.update(size=size, mtime=mtime, head=head, added=old.get("added") or now_iso(), again=now_iso())
                    old.pop("other", None)          # N23: pointed at as it is now
                    res["added"] += 1
                    res[what + "s"] += 1
                    res["cloud"] += 1 if cloud else 0
                    res["ids"].append(old["id"])
                    fresh += 1
                    continue
                if what == "photo" and not cloud:
                    if shoots is None:
                        shoots = V._shoot_index(vault_kit)
                    key = (_fold(p.name), size)
                    want = None
                    if key in shoots or size in own_sizes:
                        want = V._sha(p)
                    if key in shoots and V._in_a_shoot(shoots, p.name, size, want, shoot_seen) is not None:
                        res["there"] += 1       # the very same photo is in the vault already, from its shoot's post kit
                        continue
                    if size in own_sizes and V._own_same(vault_kit, own_sizes, size, want, own_seen) is not None:
                        # a photo the vault COPIED in an earlier version: it stays as it is. Found by its BYTES under
                        # whatever name it has now (its own, "IMG_0001 (2).jpg", one they gave it), never by the name
                        # alone (review of v12: the walk from the plain name missed a copy whose plain-named twin was gone)
                        res["there"] += 1
                        continue
                pid = new_id(p.name, size, head, mtime)
                had = pts.get(pid)
                if had is not None:
                    w = where(vault_kit, had)
                    if w["state"] in ("gone", "away", "changed") and not had.get("copied"):
                        # the same file, found again somewhere else (it was moved): the line follows it
                        had.update(place=str(p), mtime=mtime, drive=this_computer.drive_of(p), again=now_iso())
                        by_place[str(p)] = had
                        fresh += 1
                    res["there"] += 1
                    res["ids"].append(pid)
                    continue
                pt = {"id": pid, "what": what, "name": _nfc(p.name), "place": str(p), "size": size, "mtime": mtime, "head": head,
                      "drive": this_computer.drive_of(p), "added": now_iso()}
                if what == "video":
                    vname = _free_vname(pt["name"], vnames)
                    if vname is None:
                        res["unread"].append(p.name)
                        continue
                    pt["vname"] = vname
                    vnames.add(_fold(vname))
                pts[pid] = pt
                by_place[str(p)] = pt
                res["added"] += 1
                res[what + "s"] += 1
                res["cloud"] += 1 if cloud else 0
                res["ids"].append(pid)
                fresh += 1
                if fresh % SAVE_EVERY == 0:
                    _save(vault_kit, pts)
            except OSError:
                res["unread"].append(p.name)        # one file that can't be read is named and left; the rest go on
            finally:
                if progress and (i % 20 == 0 or i == len(paths)):
                    progress(i, len(paths))
        if fresh:
            _save(vault_kit, pts)
    res["ok"] = not res["unread"]
    res["words"] = point_words(res)
    if res["added"]:
        try:
            V.relist(vault_kit, quick=True)         # the new photos get their numbers (the list is the vault's own)
        except V.Trouble:
            pass                                    # the next look at the vault lists them
        _warm(vault_kit, [pts[i] for i in res["ids"] if i in pts and pts[i]["what"] == "video"])
        try:
            import arrange
            arrange.start_previews(vault_kit)       # the 520 tiles, the vault's own, made while the files can be reached
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    return res


def _warm(vault_kit, vids):
    """A pointed video's facts (its length and size, from its header) are read once now, while it can be reached,
    and kept by the vault, so it can still be listed with its drive unplugged."""
    if not vids:
        return
    try:
        import reel_page
        for pt in vids[:200]:
            w = where(vault_kit, pt)
            if w["state"] == "here":
                reel_page._facts(vault_kit, w["path"], video_key(pt))
    except (Exception, SystemExit):  # noqa: BLE001  (a courtesy: the reel page reads them itself when it can)
        pass


def _s(n):
    return "" if n == 1 else "s"


def point_words(res):
    w = OUR_WORDS
    ph, vi = res["photos"], res["videos"]
    left = sum(res["left"].values())
    tail = ""
    if left:
        tail += w["left"].format(n=left, s=_s(left))
    if res["unread"]:
        n = len(res["unread"])
        tail += w["unread"].format(n=n, s=_s(n), were="was" if n == 1 else "were")
    shut = len(res.get("shut") or [])
    if shut and (res["added"] or res["there"] or res.get("not_here")):     # D1: with nothing at all to say but this, it is the line itself
        tail += w["shut"].format(n=shut, s=_s(shut), it="it" if shut == 1 else "them")
    names = list(res.get("not_here") or [])
    away, one = len(names), len(names) == 1
    facts = {"n": away, "are": "is" if one else "are", "them": "it" if one else "them",
             "computer": this_computer.COMPUTER, "files": this_computer.FILES_APP}
    if not res["added"] and not res["there"] and away:
        # D13: never "No finished photos or videos there": there are, in iCloud
        aph = sum(1 for x in names if what_of(x) == "photo")
        what = " and ".join(t for t in (f"{aph:,} photo{_s(aph)}" if aph else "", f"{away - aph:,} video{_s(away - aph)}" if away - aph else "") if t)
        return w["not_here_only"].format(what="the " + what, **facts) + tail
    if away:                                        # D13: said after everything else, and never left out
        tail += w["not_here"].format(they="it wasn't" if one else "they weren't", **facts)
    if not res["added"]:
        if res["there"]:
            return w["already_all"].format(those="That one is" if res["there"] == 1 else "Those are") + tail
        return (w["shut_only"] if shut else w["none"]) + tail
    parts = []
    if ph:
        parts.append(f"{ph:,} photo{_s(ph)}")
    if vi:
        parts.append(f"{vi:,} video{_s(vi)}")
    one = res["added"] == 1
    out = w["added"].format(what=" and ".join(parts), they="It stays" if one else "They stay", are="it is" if one else "they are")
    if res["there"]:
        out += w["already_some"].format(n=res["there"], were="was" if res["there"] == 1 else "were")
    if res["cloud"]:
        c = res["cloud"]
        out += w["cloud_note"].format(n=c, are="is" if c == 1 else "are", they="it comes" if c == 1 else "they come", them="it" if c == 1 else "them")
    return out + tail


def _stubs(top):
    """D13 (v26 drive safety). The hidden iCloud stand-ins under a folder for photos and videos the library takes,
    by name only (the same folders posts.walk goes into: no hidden ones, no libraries). On an ordinary day: none."""
    out = []
    try:
        for root, dirs, files in os.walk(str(top)):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and Path(d).suffix.lower() not in posts.LIBRARY_SUFFIX)
            # (with the file itself beside it a stand-in is a leftover: passed over, as every hidden file is)
            out += [Path(root) / f for f in sorted(files) if stub_for(f) is not None and stub_for(f) not in files]
    except OSError:
        pass
    return out


def point_folder(vault_kit, folder, progress=None):
    """+ Add a shoot: point at every finished photo (and video) in a folder. The same refusals as before (the
    vault's own folders, a post kit's own photos, anything else of the Assistant's). Returns point()'s answer,
    with "refused": a key of vault.ADD_WORDS when the folder can't be added."""
    V = _vault()
    vault_kit = Path(vault_kit)
    try:
        src = Path(folder).expanduser()
        src = src.resolve() if src.is_dir() else src
    except OSError:
        src = Path(folder)
    why = V.add_refusal(vault_kit, src)
    if why:
        return {"ok": False, "refused": why, "added": 0, "there": 0, "photos": 0, "videos": 0, "cloud": 0, "left": {}, "unread": [],
                "not_here": [], "shut": [], "ids": [], "words": V.ADD_WORDS[why]}
    paths, left = [], {}
    shut = []                                       # D1 (v26 drive safety): folders that would not open: said, never "nothing there"
    for rel in posts.walk(src, shut):
        if what_of(rel) is None or (what_of(rel) == "video" and not POINT_VIDEOS):
            k = posts.kind(rel)
            lab = {"raw": "RAW file", "video": "video", "working": posts.WORKING.get(Path(rel).suffix.lower(), "working file")}.get(k, "other file")
            left[lab] = left.get(lab, 0) + 1
            continue
        paths.append(src / rel)
    paths += _stubs(src)                            # D13: posts.walk passes over hidden files; an iCloud stand-in is not nothing
    res = point(paths, vault_kit, progress, left=left, shut=shut)
    res["refused"] = None
    return res


# ---------- the full copy: when it is used, or Keep a copy ----------

class Locked(OSError):
    """T2: a checked copy stopped because the original is locked on the computer; its half-copy was taken away."""


def drop_locked_half_copy(part, src):
    """T2 (v26 drive safety). A file that is LOCKED on the computer (the camera's Protect mark, or Locked in Finder)
    was copied with its lock, so the finished half-copy (posts.copy_checked's "<name>.studio-partial") could be
    neither given its real name nor taken away again: it stayed in the folder, locked, and stopped every later try,
    also once the original was unlocked. This takes that one half-copy away, whichever run left it (this one, one
    that was cut off, an earlier version): the lock mark off OUR OWN copy, then our own copy removed. Only when it
    is provably a copy of this very file: it has the half-copy's name, it is a plain file with no second name, it
    carries the lock mark, and it is the original byte for byte (both are read in full: only ever done when such a
    file is there). The original is only read. True when it was taken away; False when nothing was removed."""
    try:
        part = Path(part)
        if not part.name.endswith(".studio-partial"):
            return False
        st = os.lstat(part)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size != os.stat(src).st_size:
            return False
        if not this_computer.locked_mark(part):
            return False
        sha = _vault()._sha
        if sha(part) != sha(Path(src)):
            return False                        # guard: not this file's copy: left where it is
        if not this_computer.clear_lock_mark(part):
            return False
        os.unlink(part)                         # our own half-made copy: the same bytes are in the original
        return True
    except (OSError, TypeError, ValueError, AttributeError):
        return False


def _copy_checked(src, dst, aside):
    """posts.copy_checked, and T2: a locked half-copy of this file left by an earlier try is taken away first, and
    when the copy stops and has left its own, that one is taken away and the stop is passed on as Locked. Every
    other answer and every other stop: as it came."""
    part = Path(dst).with_name(Path(dst).name + ".studio-partial")
    if os.path.lexists(str(part)):
        drop_locked_half_copy(part, src)
    try:
        return posts.copy_checked(src, dst, aside=aside)
    except OSError as ex:
        if drop_locked_half_copy(part, src):
            raise Locked(ex.errno, ex.strerror or "locked") from ex
        raise


def _stuck(vault_kit, pt, n, state, words):
    return {"id": pt["id"], "n": n, "what": pt["what"], "state": state, "words": words}


def use(vault_kit, numbers=(), ids=()):
    """The pointed items among these (photos by their vault NUMBER, anything by its id) are about to be used in
    a reel, a carousel or stories: each gets its full copy in the vault's own Photos (or Footage) folder now, if
    it has none. A checked copy (posts.copy_checked), never over a file, the name written down BEFORE the first
    byte; an item already copied is left alone, so twice copies nothing and a run cut off is finished by the next.
    The original is only read, and only when it is still the file that was added (its size and its first megabyte;
    its time too, unless only the time moved: T50): anything else is said, never used.

    A file of the vault's own that already holds the very same bytes (they dragged the same photo into the vault's
    Photos folder too) IS the copy: nothing is written over or beside it, the record says `shared`, and that photo
    keeps its own number on the list (it is never hidden as "the pointed one's copy").

    Returns {"ok": every one of them can be used now, "copied": [ids copied just now], "shared": [ids whose copy
             is a photo of the vault's own that was there already],
             "stuck": [{"id", "n", "what", "state", "words"}], "words": the first stuck item's line or ""}.
    Numbers and ids that are not pointed items are none of this function's business (they are skipped)."""
    V = _vault()
    vault_kit = Path(vault_kit)
    forget_drives()                             # a press: which drives are plugged in is asked afresh, never remembered
    res = {"ok": True, "copied": [], "shared": [], "stuck": [], "words": ""}
    nums = number_ids(vault_kit)
    want, n_of = [], {}
    for n in numbers:
        i = nums.get(n)
        if i is not None and i not in want:
            want.append(i)
            n_of[i] = n
    for i in ids:
        if isinstance(i, str) and i not in want:
            want.append(i)
    if want:
        why_not = why_unreadable(vault_kit)     # the record can't be read, or is damaged with nothing before it: never "nothing is pointed at"
        if why_not:
            res["stuck"] = [{"id": i, "n": n_of.get(i), "what": "", "state": "trouble", "words": why_not} for i in want]
            res["ok"], res["words"] = False, why_not
            return res
    pts = load(vault_kit)
    for i in [i for i in want if i in n_of and i not in pts]:       # on the list and lost from the record: said, never skipped
        res["stuck"].append({"id": i, "n": n_of[i], "what": "photo", "state": "gone", "words": OUR_WORDS["lost_one"]})
        res["ok"], res["words"] = False, OUR_WORDS["lost_one"]
    want = [i for i in want if i in pts]
    if not want:
        return res
    if all(copy_of(vault_kit, pts[i], verify=True) is not None for i in want):
        return res                              # every one has its copy, each still the copy byte for byte: nothing to write, nothing to lock
    hid = vault_kit / ".kit"
    stop_at = os.environ.get("STUDIO_VAULT_USE_STOP_FOR_TESTS")     # only a test sets it: "after-copy" is a run cut off there
    with _Held(vault_kit):
        pts = _for_write(vault_kit)
        for i in want:
            pt = pts.get(i)
            if pt is None:
                continue
            if pt.get("copied") and copy_of(vault_kit, pt, verify=True) is None:
                # the file under the copy's name is not the copy any more (saved over, replaced: a `shared` copy is a
                # photo of their own): the record forgets it, the file stays untouched, and the pointed photo is read
                # from its original again, copied afresh under a free name when it is here. Never used as it is.
                _drop_copy(pt)
                _save(vault_kit, pts)
            w = where(vault_kit, pt)
            if w["state"] == "copied":
                continue
            if w["state"] != "here":
                res["stuck"].append(_stuck(vault_kit, pt, n_of.get(i), w["state"], line(vault_kit, pt, w, ask=True)))
                continue
            src = w["path"]
            try:
                head = head_hash(src)
                if pt.get("head") and head != pt["head"]:
                    seen = _other_seen(src, head)               # N23: written down, so add-again mends it and the pages say so
                    if pt.get("other") != seen:
                        pt["other"] = seen
                        try:
                            _save(vault_kit, pts)
                        except OSError:
                            pass                                # a full drive: only the note is missed; the file is refused either way
                    res["stuck"].append(_stuck(vault_kit, pt, n_of.get(i), "changed", OUR_WORDS["changed"]))
                    continue
                folder = copy_dir(vault_kit, pt)
                folder.mkdir(exist_ok=True)
                want_sha = V._sha(src)
                name = pt.get("copying") if isinstance(pt.get("copying"), str) and pt.get("copying") else None
                state = "new"
                if name is None:
                    spot = V._place_for(folder, pt["name"], want_sha, V._taken(folder), {})
                    if spot is None:
                        res["stuck"].append(_stuck(vault_kit, pt, n_of.get(i), "no_name", OUR_WORDS["no_name"]))
                        continue
                    name, state = spot
                shared = state == "there"       # a file of the vault's own holds these very bytes already: it is the copy
                if state == "new":
                    pt["copying"], pt["copying_sha"] = name, want_sha
                    _save(vault_kit, pts)       # written down first: not a byte is copied before the name is on disk
                    got = _copy_checked(src, folder / name, hid / V.ADD_ASIDE)
                    tries = 0
                    while got is None and (folder / name).exists() and tries < 5:
                        # the name holds another picture (taken meanwhile, or by a run cut off): the next free name
                        tries += 1
                        spot = V._place_for(folder, pt["name"], want_sha, V._taken(folder), {})
                        if spot is None:
                            break
                        name = spot[0]
                        if spot[1] == "there":
                            got, shared = want_sha, True
                            break
                        pt["copying"], pt["copying_sha"] = name, want_sha
                        _save(vault_kit, pts)
                        got = _copy_checked(src, folder / name, hid / V.ADD_ASIDE)
                    if stop_at == "after-copy":
                        os._exit(9)             # the test's cut: the copy is made, the record does not say so yet
                    if got is None:
                        pt.pop("copying", None)
                        pt.pop("copying_sha", None)
                        _save(vault_kit, pts)
                        res["stuck"].append(_stuck(vault_kit, pt, n_of.get(i), "mismatch", OUR_WORDS["mismatch"]))
                        continue
                    want_sha = got
                pt.pop("copying", None)
                pt.pop("copying_sha", None)
                pt.update(copied=name, sha256=want_sha, copied_at=now_iso())
                _note_copy(pt, folder / name)   # the copy's own size and time: a file saved over under its name is known
                if shared:
                    pt["shared"] = True         # a photo of the vault's own, there before: it keeps its own number (copy_names)
                else:
                    pt.pop("shared", None)
                if not pt.get("head"):
                    pt["head"] = head           # a file that was only in iCloud when it was added: known by its bytes from now on
                _save(vault_kit, pts)
                res["shared" if shared else "copied"].append(i)
            except OSError as ex:
                _save(vault_kit, pts)
                if isinstance(ex, Locked):      # T2: said for what it is, with its way out; no half-copy is left
                    words = OUR_WORDS["keep_locked_pc" if this_computer.WINDOWS else "keep_locked"].format(
                        computer=this_computer.COMPUTER, files=this_computer.FILES_APP)
                else:
                    words = OUR_WORDS["keep_cant"].format(why=posts.could_not(ex))
                res["stuck"].append(_stuck(vault_kit, pt, n_of.get(i), "trouble", words))
    res["ok"] = not res["stuck"]
    res["words"] = res["stuck"][0]["words"] if res["stuck"] else ""
    return res


def keep(vault_kit, number=None, pid=None):
    """Keep a copy: this one item's full copy, now (the same checked copy `use` makes). {"ok", "words", "kept":
    True when a copy is kept after this}. A photo of the vault's own, or of a shoot, is not a pointed item."""
    V = _vault()
    if pid is None:
        pid = number_ids(vault_kit).get(number)
    pt = load(vault_kit).get(pid) if pid else None
    if pt is None:
        row = next((x for x in V._rows(Path(vault_kit) / ".kit" / "sheet.json") if x["n"] == number), None) if number is not None else None
        on_list = row is not None
        got = V.member_point(vault_kit, row) if on_list else None
        if got is not None:                     # ours (kit points): from a post kit that points: never called a file of the library's own
            import kit_points
            return {"ok": False, "kept": False, "words": V.POINT_WORDS["keep_member"].format(shoot=kit_points.shoot_name(got[0]))}
        return {"ok": False, "kept": False, "words": OUR_WORDS["not_pointed" if on_list else "no_item"]}
    if copy_of(vault_kit, pt) is not None:
        return {"ok": True, "kept": True, "words": OUR_WORDS["kept_already"]}
    got = use(vault_kit, ids=[pid])
    if got["ok"]:
        return {"ok": True, "kept": True, "words": OUR_WORDS["kept"]}
    return {"ok": False, "kept": False, "words": got["words"]}


def video_by_name(vault_kit, name):
    """A pointed video by its name on the reel page ("Added to my vault/<name>", or the bare name), or None."""
    want = _fold(str(name).split("/", 1)[1] if str(name).startswith(POINTED_AS + "/") else name)
    return next((p for p in load(vault_kit).values() if p["what"] == "video" and _fold(p.get("vname") or p["name"]) == want), None)


def say_points(vault_kit, say):
    """`vault.py points`: every pointed item and where it is right now. Names only."""
    pts = load(vault_kit)
    nums = {i: n for n, i in number_ids(vault_kit).items()}
    say(f"The vault points to {len(pts):,} file{_s(len(pts))} where {'it is' if len(pts) == 1 else 'they are'}.")
    for p in sorted(pts.values(), key=lambda p: (p["what"], nums.get(p["id"], 0), _fold(p["name"]))):
        w = where(vault_kit, p)
        who = f"photo {nums[p['id']]}" if p["id"] in nums else ("video" if p["what"] == "video" else "photo (not on the list yet)")
        drive = (p.get("drive") or {}).get("shown") or "this computer"
        state = {"copied": "a copy is kept in the vault", "here": "where it was", "away": f"its drive is not plugged in ({w['drive']})",
                 "cloud": "in iCloud, not on this computer", "changed": "changed since it was added", "gone": "not where it was"}[w["state"]]
        say(f"  {who} | {p.get('vname') or p['name']} | on {drive} | {state}")
    return 0


# ---------- on a page: a preview that can't be used right now ----------
#
# One small script for every page that lets a vault photo be picked (the vault's reel page, both designers' trays):
# a tile whose photo can't be used right now is dimmed, wears the drive's name, and a press on it says the line
# right over its row instead of picking it (and asks the computer to fetch it when it is only in iCloud).
#   var A = vaultAway({root: <the element the tiles live in>, tile: '<selector>', at: function(n){ return {s, w, l} | null; },
#                      load: <read the states again>});
#   A.mark()   after the tiles are drawn or the states are read
AWAY_CSS = r"""
.vaway{position:relative}
.vaway img{opacity:.45}
.vaway[data-at]::after{content:attr(data-at);position:absolute;left:3px;right:3px;bottom:3px;font:600 10px/1.25 var(--sans,sans-serif);color:#fff;background:rgba(20,22,30,.74);border-radius:5px;padding:2px 4px;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;pointer-events:none}
.vaway-say{margin:.2rem .8rem .5rem;font:600 13px/1.4 var(--sans,sans-serif);color:var(--coral-2,var(--accent-d,#B9542F))}
.vaway-say:empty{display:none}
"""

AWAY_JS = r"""
function vaultAway(opts){
  var msg = document.createElement('p'); msg.className = 'vaway-say'; msg.setAttribute('role', 'status');
  function tileOf(e){
    var t = e.target && e.target.closest ? e.target.closest(opts.tile) : null;
    return t && opts.root.contains(t) && opts.at(+t.dataset.n) ? t : null;
  }
  function say(t, words){
    msg.textContent = words || '';
    var grid = t.parentNode;
    if (grid && grid.parentNode && msg.nextSibling !== grid) grid.parentNode.insertBefore(msg, grid);
  }
  function pressed(t){
    var a = opts.at(+t.dataset.n); say(t, a.w);
    fetch('/vault-ask', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({n: +t.dataset.n})})
      .then(function(r){ return r.json(); }).then(function(j){
        if (j && j.words) say(t, j.words); else if (j && j.ok) msg.textContent = '';
        if (opts.load) setTimeout(opts.load, j && j.ok ? 0 : 4000);
      }).catch(function(){});
  }
  ['pointerdown', 'mousedown', 'touchstart', 'dragstart'].forEach(function(ev){
    opts.root.addEventListener(ev, function(e){ if (tileOf(e)) { e.stopPropagation(); if (ev === 'dragstart') e.preventDefault(); } }, true);
  });
  opts.root.addEventListener('click', function(e){ var t = tileOf(e); if (!t) return; e.stopPropagation(); e.preventDefault(); pressed(t); }, true);
  opts.root.addEventListener('keydown', function(e){
    if (e.key !== 'Enter' && e.key !== ' ') return;
    var t = tileOf(e); if (!t) return; e.stopPropagation(); e.preventDefault(); pressed(t);
  }, true);
  return {
    mark: function(){
      Array.prototype.forEach.call(opts.root.querySelectorAll(opts.tile), function(t){
        var a = opts.at(+t.dataset.n);
        t.classList.toggle('vaway', !!a);
        if (a && a.l) t.dataset.at = a.l; else delete t.dataset.at;
        if (a) t.setAttribute('aria-disabled', 'true'); else t.removeAttribute('aria-disabled');
      });
    },
    said: function(){ return msg.textContent; }
  };
}
"""


def ask_from_page(vault_kit, body):
    """POST /vault-ask {n}: they pressed a vault photo that may not be usable right now. {"ok": it can be used,
    "words": the plain line when it can't}. A photo that is only in iCloud is asked for here. (status, answer)."""
    if not isinstance(body, dict) or set(body) != {"n"} or type(body["n"]) is not int or not 1 <= body["n"] <= 9999999:
        return 400, None
    pt = load(vault_kit).get(number_ids(vault_kit).get(body["n"]) or "")
    if pt is None:
        V = _vault()                            # ours (kit points): a photo of a post kit that points can be away too
        row = next((x for x in V._rows(Path(vault_kit) / ".kit" / "sheet.json") if x["n"] == body["n"]), None)
        forget_drives()
        got = V.member_at(vault_kit, row, ask=True) if row is not None else None
        return 200, {"ok": False, "state": got["s"], "words": got["w"]} if got else {"ok": True, "words": ""}
    forget_drives()                             # a press: asked afresh
    w = where(vault_kit, pt)
    if w["state"] in USABLE:
        return 200, {"ok": True, "words": ""}
    words = line(vault_kit, pt, w, ask=True)
    many = getting(vault_kit) if w["state"] == "cloud" and words != WORDS["cloud_offline"] else ""
    return 200, {"ok": False, "state": w["state"], "words": many or words}


def keep_from_page(vault_kit, body):
    """POST /vault-keep {n}: Keep a copy of one pointed photo. (status, answer) with {"ok", "kept", "words"}."""
    if not isinstance(body, dict) or set(body) != {"n"} or type(body["n"]) is not int or not 1 <= body["n"] <= 9999999:
        return 400, None
    try:
        got = keep(vault_kit, number=body["n"])
    except _vault().Trouble as t:
        got = {"ok": False, "kept": False, "words": str(t)}
    return 200, got
