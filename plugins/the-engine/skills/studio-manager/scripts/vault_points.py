#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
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
import posts
import this_computer

POINTS = "vault-points.json"
PREV = "vault-points.prev.json"
LOCK = "vault-points.lock"
CLOUD = "vault-cloud.json"
HEAD = 1 << 20
PT = "pt:"
POINTED_AS = "Added to my vault"
PHOTO = frozenset(posts.PHOTO)
VIDEO = frozenset("." + e for e in this_computer.VIDEO_PICKS)
POINT_VIDEOS = True
SAVE_EVERY = 500
NAMES_MOST = 500
CLOUD_AGAIN = 120.0
STATES = ("copied", "here", "away", "cloud", "changed", "gone")
USABLE = ("copied", "here")

WORDS = {
    "away": "This one's on {drive}. Plug it in to use it.",
    "cloud_getting": "Getting it from iCloud · {n}%",
    "cloud_many": "Getting {n} clips from iCloud",
    "cloud_offline": "This one's in iCloud. Connect to the internet to use it.",
    "keep": "Keep a copy",
}

OUR_WORDS = {
    "away_noname": "This one's on a drive that isn't plugged in. Plug it in to use it.",
    "cloud_getting_plain": "Getting it from iCloud…",
    "cloud_many_photos": "Getting {n} photos from iCloud",
    "cloud_many_mixed": "Getting {n} photos and clips from iCloud",
    "cloud_pc": "This one's in the cloud, not on this PC yet. Open it once in File Explorer so it downloads, then use it.",
    "changed": "This one has changed since you added it to your library, so it isn't being used. Add it to your library again to use it as it is now.",
    "gone": "This one isn't where it was when you added it to your library. If you moved it, add it again from where it is now.",
    "on_drive": "On {drive}",
    "in_cloud": "In iCloud",
    "kept": "✓ A copy is kept in your library now. The original wasn't moved.",
    "kept_already": "A copy is already kept in your library.",
    "keep_say": "A full copy in your library, so you still have it if the original goes.",
    "keep_cant": "A copy couldn't be made just now: {why}. Nothing was changed.",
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
    "not_here": (" {n} more {are} only in iCloud, not on this {computer} yet, so {they} added. "
                 "Open that folder in {files}, download {them}, then add {them} again."),
    "not_here_only": ("Nothing was added: {what} there {are} only in iCloud, not on this {computer} yet. "
                      "Open that folder in {files}, download {them}, then add {them} again."),
    "none": "No finished photos or videos there. Nothing was added.",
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
    "lost_one": "I've lost track of where this one is. It wasn't deleted or moved. Add it to your library again from the folder it's in.",
    "lost_label": "Add it again",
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
    with open(path, "rb") as f:
        return hashlib.sha256(f.read(HEAD)).hexdigest()


def what_of(name):
    ext = Path(str(name)).suffix.lower()
    return "photo" if ext in PHOTO else "video" if ext in VIDEO else None


def stub_for(name):
    n = str(name)
    if len(n) <= 8 or not n.startswith(".") or not n.lower().endswith(".icloud"):
        return None
    real = n[1:-7]
    kind = what_of(real)
    if real.startswith(".") or kind is None or (kind == "video" and not POINT_VIDEOS):
        return None
    return real


def new_id(name, size, head, mtime):
    mark = head if head else f"t{int(mtime)}"
    return hashlib.sha1(f"{_fold(name)}|{int(size)}|{mark}".encode("utf-8")).hexdigest()[:12]


_CACHE = {}


def _clean(d):
    pts = d.get("points") if isinstance(d, dict) else None
    out = {}
    for k, p in (pts or {}).items() if isinstance(pts, dict) else ():
        if (isinstance(k, str) and isinstance(p, dict) and p.get("what") in ("photo", "video") and isinstance(p.get("name"), str)
                and p["name"] and isinstance(p.get("place"), str) and p["place"] and type(p.get("size")) is int):
            out[k] = dict(p, id=k)
    return out


def load(vault_kit):
    f = Path(vault_kit) / ".kit" / POINTS
    try:
        st = f.stat()
    except FileNotFoundError:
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
        return _clean(_read_json(f.with_name(PREV)))
    if len(_CACHE) > 20:
        _CACHE.clear()
    _CACHE[str(f)] = (key, pts)
    return pts


def why_unreadable(vault_kit):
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
    pts = load(vault_kit) if pts is None else pts
    out = {x["pt"] for x in rows if isinstance(x, dict) and isinstance(x.get("pt"), str) and x["pt"] and x["pt"] not in pts}
    return out if out and readable(vault_kit) else set()


def lost_at():
    return {"s": "gone", "w": OUR_WORDS["lost_one"], "l": OUR_WORDS["lost_label"]}


def _listed(hid):
    rows = _read_json(Path(hid) / "sheet.json").get("photos")
    return any(isinstance(x, dict) and isinstance(x.get("pt"), str) and x["pt"] for x in rows) if isinstance(rows, list) else False


def readable(vault_kit):
    return why_unreadable(vault_kit) is None


def _record(raw):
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
    V = _vault()
    hid = Path(vault_kit) / ".kit"
    f = hid / POINTS
    try:
        raw = f.read_bytes()
    except FileNotFoundError:
        why = why_unreadable(vault_kit)
        if why:
            raise V.Trouble(why)
        return {k: dict(v) for k, v in _clean(_read_json(hid / PREV)).items()}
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
        for i in range(1, 100):
            if this_computer.rename_new(tmp, hid / f"vault-points.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json"):
                break
        else:
            tmp.unlink()
    except OSError:
        pass
    return {k: dict(v) for k, v in _clean(_record(before_raw)).items()}


def _save(vault_kit, pts):
    V = _vault()
    hid = Path(vault_kit) / ".kit"
    f = hid / POINTS
    if _TIMES:
        _times_now(pts)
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

    def __init__(self, vault_kit, wait=30.0):
        self.cm = _kit()._held(Path(vault_kit) / ".kit" / LOCK, wait)

    def __enter__(self):
        if self.cm.__enter__() is False:
            self.cm.__exit__(None, None, None)
            raise _vault().Trouble(OUR_WORDS["busy"])
        return self

    def __exit__(self, *a):
        return self.cm.__exit__(*a)


_ROOTS = {}
ROOTS_FOR = 2.0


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
    _ROOTS.clear()


def copy_dir(vault_kit, pt):
    return Path(vault_kit) / ("Photos" if pt["what"] == "photo" else "Footage")


def _note_copy(pt, path):
    try:
        st = Path(path).stat()
        pt["copied_size"], pt["copied_mtime"] = st.st_size, int(st.st_mtime)
    except OSError:
        pt.pop("copied_size", None)
        pt.pop("copied_mtime", None)


def copy_of(vault_kit, pt, verify=False):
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
        return None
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
    for k in ("copied", "copied_at", "copied_size", "copied_mtime", "sha256", "shared"):
        pt.pop(k, None)


def place_now(pt):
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
    c = copy_of(vault_kit, pt)
    if c is not None:
        return {"state": "copied", "path": c, "drive": ""}
    w = _where_now(pt)
    if w["state"] == "gone" and isinstance(pt.get("drive"), dict):
        _ROOTS.pop((pt["drive"].get("id"), pt["drive"].get("name")), None)
        w = _where_now(pt)
    return w


_SAME = {}
_TIMES = {}
_COPY_TIMES = {}
SAME_MOST = 50000


def _head_is(p, st, head):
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
    if not _head_is(p, st, pt.get("head")):
        return False
    if pt.get("what") == "photo" and isinstance(pt.get("id"), str):
        if len(_TIMES) > SAME_MOST:
            _TIMES.clear()
        _TIMES[pt["id"]] = (str(p), st.st_size, st.st_mtime_ns, pt["head"])
    return True


def _times_now(pts):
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
        return {"state": "changed", "path": None, "drive": ""}
    if _is_other(pt, st):
        return {"state": "changed", "path": None, "drive": ""}
    return {"state": "here", "path": p, "drive": ""}


def _is_other(pt, st):
    o = pt.get("other")
    return isinstance(o, dict) and o.get("size") == st.st_size and o.get("mtime_ns") == st.st_mtime_ns


def _other_seen(path, head):
    st = Path(path).stat()
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "head": head}


def _note_other(vault_kit, pid, seen):
    try:
        with _Held(vault_kit, wait=0.5):
            pts = _for_write(vault_kit)
            pt = pts.get(pid)
            if pt is None or pt.get("copied") or pt.get("other") == seen:
                return
            pt["other"] = seen
            _save(vault_kit, pts)
    except (Exception, SystemExit):
        pass


def for_use(vault_kit, pt):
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
        _note_other(vault_kit, pt["id"], seen)
    return {"state": "changed", "path": None, "drive": ""}


def file_of(vault_kit, pt):
    return where(vault_kit, pt)["path"]


def _cloud_notes(vault_kit):
    d = _read_json(Path(vault_kit) / ".kit" / CLOUD)
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, (int, float))}


def _ask_cloud(vault_kit, pt, at):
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
    if w["state"] == "away" and w["drive"]:
        return OUR_WORDS["on_drive"].format(drive=w["drive"])
    if w["state"] == "cloud":
        return OUR_WORDS["in_cloud"]
    return ""


def getting(vault_kit):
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


def photos(vault_kit):
    return sorted((p for p in load(vault_kit).values() if p["what"] == "photo"), key=lambda p: (str(p.get("added") or ""), p["id"]))


def copy_names(vault_kit, what):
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
    V = _vault()
    return {n: k[len(PT):] for k, n in V._state(vault_kit)["numbers"].items() if k.startswith(PT)}


def at(vault_kit, pt):
    w = where(vault_kit, pt)
    if w["state"] in USABLE:
        return None
    return {"s": w["state"], "w": line(vault_kit, pt, w), "l": label(w)}


def video_key(pt):
    return hashlib.sha1(f"{POINTED_AS}/{pt.get('vname') or pt['name']}|{pt['size']}|{int(pt.get('mtime') or 0)}".encode("utf-8")).hexdigest()[:12]


def videos(vault_kit):
    out = []
    for p in sorted((p for p in load(vault_kit).values() if p["what"] == "video"), key=lambda p: _fold(p.get("vname") or p["name"])):
        w = where(vault_kit, p)
        out.append({"pt": p["id"], "name": POINTED_AS + "/" + (p.get("vname") or p["name"]), "key": video_key(p),
                    "path": w["path"] if w["path"] is not None else Path(p["place"]), "size": p["size"],
                    "state": w["state"], "words": line(vault_kit, p, w), "label": label(w)})
    return out


def _pointed_places(vault_kit):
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
    V = _vault()
    if V._inside(p, vault_kit):
        return "own"
    for d in member_dirs:
        if V._inside(p, d):
            return "shoot"
    if pointed and _fold(os.path.normcase(os.path.abspath(str(p)))) in pointed:
        return "shoot"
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
    V = _vault()
    if vault_kit is None:
        vault_kit, _made = V.ensure()
    vault_kit = Path(vault_kit)
    if not V.is_vault(vault_kit):
        raise V.Trouble("That folder isn't the vault. Nothing was changed.")
    res = {"ok": False, "added": 0, "there": 0, "photos": 0, "videos": 0, "cloud": 0, "left": dict(left or {}), "unread": [], "ids": [],
           "not_here": [], "shut": list(shut or [])}
    paths = [Path(str(p)).expanduser() for p in paths]
    content = vault_kit.parent
    try:
        home = posts.home()
    except (Exception, SystemExit):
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
        own_sizes = V._own_by_size(vault_kit)
        shoots, shoot_seen, own_seen = None, {}, {}
        fresh = 0
        if progress:
            progress(0, len(paths))
        for i, p in enumerate(paths, 1):
            what = what_of(p.name)
            try:
                real = stub_for(p.name)
                if real is not None and not p.is_symlink() and p.is_file():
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
                    res["there"] += 1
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
                        if what == "photo":
                            old["mtime"] = mtime
                            fresh += 1
                        if old.pop("other", None) is not None:
                            fresh += 1
                        res["there"] += 1
                        res["ids"].append(old["id"])
                        continue
                    old.update(size=size, mtime=mtime, head=head, added=old.get("added") or now_iso(), again=now_iso())
                    old.pop("other", None)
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
                        res["there"] += 1
                        continue
                    if size in own_sizes and V._own_same(vault_kit, own_sizes, size, want, own_seen) is not None:
                        res["there"] += 1
                        continue
                pid = new_id(p.name, size, head, mtime)
                had = pts.get(pid)
                if had is not None:
                    w = where(vault_kit, had)
                    if w["state"] in ("gone", "away", "changed") and not had.get("copied"):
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
                res["unread"].append(p.name)
            finally:
                if progress and (i % 20 == 0 or i == len(paths)):
                    progress(i, len(paths))
        if fresh:
            _save(vault_kit, pts)
    res["ok"] = not res["unread"]
    res["words"] = point_words(res)
    if res["added"]:
        try:
            V.relist(vault_kit, quick=True)
        except V.Trouble:
            pass
        _warm(vault_kit, [pts[i] for i in res["ids"] if i in pts and pts[i]["what"] == "video"])
        try:
            import arrange
            arrange.start_previews(vault_kit)
        except (Exception, SystemExit):
            pass
    return res


def _warm(vault_kit, vids):
    if not vids:
        return
    try:
        import reel_page
        for pt in vids[:200]:
            w = where(vault_kit, pt)
            if w["state"] == "here":
                reel_page._facts(vault_kit, w["path"], video_key(pt))
    except (Exception, SystemExit):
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
    if shut and (res["added"] or res["there"] or res.get("not_here")):
        tail += w["shut"].format(n=shut, s=_s(shut), it="it" if shut == 1 else "them")
    names = list(res.get("not_here") or [])
    away, one = len(names), len(names) == 1
    facts = {"n": away, "are": "is" if one else "are", "them": "it" if one else "them",
             "computer": this_computer.COMPUTER, "files": this_computer.FILES_APP}
    if not res["added"] and not res["there"] and away:
        aph = sum(1 for x in names if what_of(x) == "photo")
        what = " and ".join(t for t in (f"{aph:,} photo{_s(aph)}" if aph else "", f"{away - aph:,} video{_s(away - aph)}" if away - aph else "") if t)
        return w["not_here_only"].format(what="the " + what, **facts) + tail
    if away:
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
    out = []
    try:
        for root, dirs, files in os.walk(str(top)):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and Path(d).suffix.lower() not in posts.LIBRARY_SUFFIX)
            out += [Path(root) / f for f in sorted(files) if stub_for(f) is not None and stub_for(f) not in files]
    except OSError:
        pass
    return out


def point_folder(vault_kit, folder, progress=None):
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
    shut = []
    for rel in posts.walk(src, shut):
        if what_of(rel) is None or (what_of(rel) == "video" and not POINT_VIDEOS):
            k = posts.kind(rel)
            lab = {"raw": "RAW file", "video": "video", "working": posts.WORKING.get(Path(rel).suffix.lower(), "working file")}.get(k, "other file")
            left[lab] = left.get(lab, 0) + 1
            continue
        paths.append(src / rel)
    paths += _stubs(src)
    res = point(paths, vault_kit, progress, left=left, shut=shut)
    res["refused"] = None
    return res


class Locked(OSError):
    pass


def drop_locked_half_copy(part, src):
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
            return False
        if not this_computer.clear_lock_mark(part):
            return False
        os.unlink(part)
        return True
    except (OSError, TypeError, ValueError, AttributeError):
        return False


def _copy_checked(src, dst, aside):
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
    V = _vault()
    vault_kit = Path(vault_kit)
    forget_drives()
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
        why_not = why_unreadable(vault_kit)
        if why_not:
            res["stuck"] = [{"id": i, "n": n_of.get(i), "what": "", "state": "trouble", "words": why_not} for i in want]
            res["ok"], res["words"] = False, why_not
            return res
    pts = load(vault_kit)
    for i in [i for i in want if i in n_of and i not in pts]:
        res["stuck"].append({"id": i, "n": n_of[i], "what": "photo", "state": "gone", "words": OUR_WORDS["lost_one"]})
        res["ok"], res["words"] = False, OUR_WORDS["lost_one"]
    want = [i for i in want if i in pts]
    if not want:
        return res
    if all(copy_of(vault_kit, pts[i], verify=True) is not None for i in want):
        return res
    hid = vault_kit / ".kit"
    stop_at = os.environ.get("STUDIO_VAULT_USE_STOP_FOR_TESTS")
    with _Held(vault_kit):
        pts = _for_write(vault_kit)
        for i in want:
            pt = pts.get(i)
            if pt is None:
                continue
            if pt.get("copied") and copy_of(vault_kit, pt, verify=True) is None:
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
                    seen = _other_seen(src, head)
                    if pt.get("other") != seen:
                        pt["other"] = seen
                        try:
                            _save(vault_kit, pts)
                        except OSError:
                            pass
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
                shared = state == "there"
                if state == "new":
                    pt["copying"], pt["copying_sha"] = name, want_sha
                    _save(vault_kit, pts)
                    got = _copy_checked(src, folder / name, hid / V.ADD_ASIDE)
                    tries = 0
                    while got is None and (folder / name).exists() and tries < 5:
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
                        os._exit(9)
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
                _note_copy(pt, folder / name)
                if shared:
                    pt["shared"] = True
                else:
                    pt.pop("shared", None)
                if not pt.get("head"):
                    pt["head"] = head
                _save(vault_kit, pts)
                res["shared" if shared else "copied"].append(i)
            except OSError as ex:
                _save(vault_kit, pts)
                if isinstance(ex, Locked):
                    words = OUR_WORDS["keep_locked_pc" if this_computer.WINDOWS else "keep_locked"].format(
                        computer=this_computer.COMPUTER, files=this_computer.FILES_APP)
                else:
                    words = OUR_WORDS["keep_cant"].format(why=posts.could_not(ex))
                res["stuck"].append(_stuck(vault_kit, pt, n_of.get(i), "trouble", words))
    res["ok"] = not res["stuck"]
    res["words"] = res["stuck"][0]["words"] if res["stuck"] else ""
    return res


def keep(vault_kit, number=None, pid=None):
    V = _vault()
    if pid is None:
        pid = number_ids(vault_kit).get(number)
    pt = load(vault_kit).get(pid) if pid else None
    if pt is None:
        row = next((x for x in V._rows(Path(vault_kit) / ".kit" / "sheet.json") if x["n"] == number), None) if number is not None else None
        on_list = row is not None
        got = V.member_point(vault_kit, row) if on_list else None
        if got is not None:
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
    want = _fold(str(name).split("/", 1)[1] if str(name).startswith(POINTED_AS + "/") else name)
    return next((p for p in load(vault_kit).values() if p["what"] == "video" and _fold(p.get("vname") or p["name"]) == want), None)


def say_points(vault_kit, say):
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
    if not isinstance(body, dict) or set(body) != {"n"} or type(body["n"]) is not int or not 1 <= body["n"] <= 9999999:
        return 400, None
    pt = load(vault_kit).get(number_ids(vault_kit).get(body["n"]) or "")
    if pt is None:
        V = _vault()
        row = next((x for x in V._rows(Path(vault_kit) / ".kit" / "sheet.json") if x["n"] == body["n"]), None)
        forget_drives()
        got = V.member_at(vault_kit, row, ask=True) if row is not None else None
        return 200, {"ok": False, "state": got["s"], "words": got["w"]} if got else {"ok": True, "words": ""}
    forget_drives()
    w = where(vault_kit, pt)
    if w["state"] in USABLE:
        return 200, {"ok": True, "words": ""}
    words = line(vault_kit, pt, w, ask=True)
    many = getting(vault_kit) if w["state"] == "cloud" and words != WORDS["cloud_offline"] else ""
    return 200, {"ok": False, "state": w["state"], "words": many or words}


def keep_from_page(vault_kit, body):
    if not isinstance(body, dict) or set(body) != {"n"} or type(body["n"]) is not int or not 1 <= body["n"] <= 9999999:
        return 400, None
    try:
        got = keep(vault_kit, number=body["n"])
    except _vault().Trouble as t:
        got = {"ok": False, "kept": False, "words": str(t)}
    return 200, got
