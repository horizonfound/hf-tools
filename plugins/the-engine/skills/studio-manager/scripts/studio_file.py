#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
import this_computer
import record_file
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
JSON = HOME / "studio.json"
MD = HOME / "studio-file.md"
PREV = HOME / "studio.prev.json"

CANT_READ = "I can't read your settings right now, so I haven't changed anything. Tell the Assistant."
CARD_WORDS = "That is a memory card. Photos belong on a drive that never gets formatted."
FOUND_WORDS = ("I found an Assistant folder on one of your drives from before. Say hi to the Assistant and it will "
               "pick it up.")
OUR_WORDS = {
    "not_saved": "I couldn't save that just now, so your settings are as they were. Try again in a moment.",
    "trouble": "Something on this computer got in the way just now. Tell the Assistant.",
    "home_lost": ("The Assistant folder on file is {was}, and it isn't there. If they say this one is it (a drive that was "
                  "renamed), on their yes:  posts.py setup --home \"{home}\"   Nothing is moved or copied."),
    "card_like": "{name} has a camera folder ({folder}) at its top, so I'm treating it as a memory card. "
                 "If it is your photo drive, say so.",
    "other_session": "The drive called {name} that is plugged in today is not the one your photos go on. Plug that "
                     "one in. If this is your new drive, pick it again in the box, or tell the Assistant.",
    "other_second": "The drive called {name} that is plugged in today is not the one your second copies go on. Plug "
                    "that one in. If this is your new drive, pick it again, or tell the Assistant.",
    "followed": "{name} is plugged in under another name today, so photos go to it where it is now.",
    "found_named": "I found an Assistant folder on {drive} from before. Say hi to the Assistant and it will pick it up.",
    "mine_no_id": "I can't tell that drive apart from others by its own ID, so I can't remember it as yours.",
    "mine_not_needed": "That drive has no camera folder at its top, so it is already treated as a drive. Nothing to remember.",
    "mine_not_there": "That drive is not plugged in right now.",
    "mine_own_disk": "That is this computer's own disk, which is never taken for a memory card.",
    "adopt_drive_on_file": "A place for your photos is already on file, so I left it as it is.",
    "adopt_home_on_file": "An Assistant folder is already on file, so I left it as it is.",
    "adopt_not_home": "That is not an Assistant folder I can see.",
    "adopt_not_place": "That is not a folder I can see.",
}

ASSISTANT_NAMES = ("The Assistant", "The Studio")
CONTENT_NAMES = ("Your Content", "Your content", "Content")
RECORDS_NAME = ".studio"


class Unreadable(record_file.Unreadable):
    words = CANT_READ

    def __init__(self, path=None, why=""):
        super().__init__(path or JSON, why)


class NotSaved(OSError):
    pass


class _NotRead(dict):
    pass

OFFERED = [
    {"label": "Smith Family_10-18-26", "folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y"},
    {"label": "2026-10-18 Smith Family", "folder_pattern": "{date} {shoot}", "date_format": "%Y-%m-%d"},
]
OFFERED_BEFORE = [
    ("{date} {shoot}", "%Y-%m-%d"),
    ("{shoot}, {date}", "%b %-d %Y"),
]
NAMING_SINCE = 9
FILE_NAMES_DEFAULT = "original"
FILES_SINCE = 12

DATE_FORMS = [
    (r"(?<![A-Za-z0-9])(\d{4})-(\d{2})-(\d{2})(?![A-Za-z0-9])", "%Y-%m-%d"),
    (r"(?<![A-Za-z0-9])(\d{4})_(\d{2})_(\d{2})(?![A-Za-z0-9])", "%Y_%m_%d"),
    (r"(?<![A-Za-z0-9])(\d{4})\.(\d{2})\.(\d{2})(?![A-Za-z0-9])", "%Y.%m.%d"),
    (r"(?<![A-Za-z0-9])(\d{4})(\d{2})(\d{2})(?![A-Za-z0-9])", "%Y%m%d"),
    (r"(?<![A-Za-z0-9])(\d{1,2})-(\d{1,2})-(\d{4})(?![A-Za-z0-9])", "%m-%d-%Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})\.(\d{1,2})\.(\d{4})(?![A-Za-z0-9])", "%m.%d.%Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})_(\d{1,2})_(\d{4})(?![A-Za-z0-9])", "%m_%d_%Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})-(\d{1,2})-(\d{2})(?![A-Za-z0-9])", "%m-%d-%y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})\.(\d{1,2})\.(\d{2})(?![A-Za-z0-9])", "%m.%d.%y"),
    (r"(?<![A-Za-z0-9])(\d{2})(\d{2})(\d{2})(?![A-Za-z0-9])", "%m%d%y"),
    (r"(?<![A-Za-z0-9])(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})(?![A-Za-z0-9])", "%B %-d, %Y"),
    (r"(?<![A-Za-z0-9])(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}) (\d{4})(?![A-Za-z0-9])", "%B %-d %Y"),
    (r"(?<![A-Za-z0-9])(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.? (\d{1,2}), (\d{4})(?![A-Za-z0-9])", "%b %-d, %Y"),
    (r"(?<![A-Za-z0-9])(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.? (\d{1,2}) (\d{4})(?![A-Za-z0-9])", "%b %-d %Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})(?![A-Za-z0-9])", "%-d %b %Y"),
    (r"(?<![A-Za-z0-9])(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})(?![A-Za-z0-9])", "%B %Y"),
    (r"(?<![A-Za-z0-9])(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})(?![A-Za-z0-9])", "%b %Y"),
    (r"(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])", "%Y"),
]


def newer_naming(sf):
    n = sf.get("naming")
    if not isinstance(n, dict) or not n.get("folder_pattern") or n.get("since"):
        return False
    if (n.get("folder_pattern"), n.get("date_format")) in OFFERED_BEFORE:
        n.update(OFFERED[0])
        n.pop("example", None)
        sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                           "Folders for new backups are now named like Smith Family_10-18-26. "
                                           "Folders already on your drive keep their names."})
    n["since"] = NAMING_SINCE
    return True


def camera_names(naming=None):
    if naming is None:
        naming = load().get("naming") or {}
    return (naming or {}).get("file_names", FILE_NAMES_DEFAULT) == "original"


def newer_file_names(sf):
    n = sf.get("naming")
    if not isinstance(n, dict) or n.get("files_since"):
        return False
    if n.get("file_names") == "shoot" and not n.get("file_names_chosen"):
        n["file_names"] = FILE_NAMES_DEFAULT
        sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                           "Photos from new backups keep the camera's own names. "
                                           "Photos already on your drive keep the names they have."})
    n["files_since"] = FILES_SINCE
    return True


_STATE = {"how": None}
_BAD = {"version": None}


def _version():
    try:
        st = os.stat(JSON)
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def _read(wait=1.0):
    before = _version()
    if before is not None and before == _BAD["version"]:
        wait = 0.0
    state, sf = record_file.look(JSON, dict, wait)
    if state in ("damaged", "busy"):
        after = _version()
        _BAD["version"] = after if after == before else None
    else:
        _BAD["version"] = None
    if state == "ok":
        return sf, "ok"
    pstate, prev = record_file.look(PREV, dict, 0.3 if wait else 0.0)
    if state == "missing":
        return (prev, "prev") if pstate == "ok" else ({}, "none")
    if pstate == "ok":
        return prev, ("prev" if state == "damaged" else "busy")
    return {}, ("unreadable" if state == "damaged" else "busy")


def load():
    sf, how = _read()
    _STATE["how"] = how
    if how in ("busy", "unreadable"):
        sf = _NotRead(sf)
    if sf and (newer_naming(sf) | newer_file_names(sf)) and how in ("ok", "prev"):
        try:
            save(sf)
        except OSError:
            pass
    return sf


def peek():
    sf, how = _read()
    _STATE["how"] = how
    if how in ("busy", "unreadable"):
        sf = _NotRead(sf)
    if sf:
        newer_naming(sf)
        newer_file_names(sf)
    return sf


def state():
    if _STATE["how"] is None:
        _STATE["how"] = _read(0.3)[1]
    return _STATE["how"]


def cant_read():
    return state() in ("busy", "unreadable")


def save(sf, afresh=False):
    if isinstance(sf, _NotRead):
        raise Unreadable()
    if cant_read() and not (afresh and state() == "unreadable"):
        raise Unreadable()
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        sf["updated"] = datetime.now().isoformat(timespec="seconds")
        if isinstance(sf.get("naming"), dict) and sf["naming"].get("folder_pattern"):
            sf["naming"].setdefault("since", NAMING_SINCE)
        if isinstance(sf.get("naming"), dict) and sf["naming"].get("file_names"):
            sf["naming"].setdefault("files_since", FILES_SINCE)
        record_file.write_whole(JSON, sf, prev=PREV, indent=1, ensure_ascii=False)
    except record_file.Unreadable:
        raise
    except OSError as e:
        raise NotSaved(*e.args) from e
    _STATE["how"] = "ok"
    _BAD["version"] = None
    try:
        record_file.write_text_whole(MD, as_markdown(sf))
    except OSError:
        pass


def own_disk_full():
    return this_computer.own_disk_full(HOME)


def _say_label(d, key):
    return bool(this_computer.WINDOWS and d.get(f"{key}_label"))


CLIENT_NOTES = False


def as_markdown(sf):
    d, n = sf.get("drives", {}), sf.get("naming", {})
    import brand
    who = brand.name()
    lines = ["# Studio File", "", f"What {who} knows about you. Asked once; change any line by telling {who}.", ""]
    if sf.get("name"):
        lines += [f"- You call your helper **{sf['name']}**.", ""]
    lines += [
             "## Drives", "",
             f"- Sessions go on: `{d.get('session', '(not set)')}`" + (f" ({d['session_label']})" if _say_label(d, "session") else ""),
             (f"- Second copy: `{d.get('second')}`" + (f" ({d['second_label']})" if _say_label(d, "second") else ""))
             if d.get("second") and second_remembered() else SECOND_EACH_TIME_MD, "",
             "## Naming", ""]
    if n.get("folder_pattern"):
        lines += [f"- Shoot folders look like: **{render(n, 'Smith Family', date(2026, 10, 18))}**",
                  f"- Pattern: `{n['folder_pattern']}` with the date as `{n['date_format']}`"
                  + (f", learned from your example `{n['example']}`" if n.get("example") else "")]
    else:
        lines += ["- Shoot folders: (not set)"]
    lines += [f"- Photos: {'keep the names your camera gave them' if camera_names(n) else 'take the shoot name and a running number, with the original frame name kept at the end'}",
              ]
    c = sf.get("note", {})
    if c and c.get("on"):
        lines += ["", "## Client notes", ""]
        tones = {"warm": "warm and personal", "plain": "short and plain", "playful": "playful"}
        lines += ["- How you write to clients, kept from before (notes to clients are no longer written with a backup).",
                  "- Written to match a note you sent before:" if c.get("sample") else f"- Tone: {tones.get(c.get('tone', 'warm'), 'warm and personal')}"]
        if c.get("sample"):
            lines += ["", "  > " + c["sample"].strip().replace("\n", "\n  > "), ""]
        lines += [f"- Signed: {c['sign_off']}" if c.get("sign_off") else "- Sign-off: (not set)"]
    if sf.get("notes"):
        lines += ["", "## Notes", ""] + [f"- {x['on']}: {x['note']}" for x in sf["notes"]]
    lines += ["", f"_Updated {sf.get('updated', '')}_", ""]
    return "\n".join(lines)


PHOTO_EXT = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".jpg", ".jpeg", ".heic", ".tif", ".tiff"}
SHOOT_WORDS = re.compile(r"(?<![a-z])(photo ?shoots?|shoots?|sessions?|clients?|weddings?|photos?|photography|raws?|jobs?)(?![a-z])")
PACKAGES = (".photoslibrary", ".photolibrary", ".aplibrary", ".lrlibrary", ".lrdata", ".lrcat-data", ".cocatalog",
            ".cosessiondb", ".fcpbundle", ".imovielibrary", ".tvlibrary", ".musiclibrary", ".app", ".sparsebundle",
            ".backupbundle", ".bundle", ".pkg", ".framework", ".logicx", ".band", ".dvdmedia")
NOT_SHOOTS = re.compile(r"(?<![a-z])(backups?|back ?ups?|time machine|exports?|exported|delivered|deliver(y|ies)|finals?|"
                        r"edit(s|ed)?|librar(y|ies)|catalogs?|trash|downloads?|installers?|applications?)(?![a-z])")
CARD_FOLDERS = ("DCIM", "PRIVATE/M4ROOT", "PRIVATE/AVCHD", "PRIVATE/SONY", "AVCHD", "M4ROOT", "XDROOT", "CONTENTS/CLIPS001",
                "MP_ROOT", "AVF_INFO")
DATED = re.compile(r"(19|20)\d\d[-._ ]?\d\d[-._ ]?\d\d|\b(19|20)\d\d\b|(?<![0-9])\d{1,2}-\d{1,2}-\d{2}(?![0-9])")


def _looks_like_shoot(folder, limit=40):
    dated = photos = subs = 0
    try:
        for i, p in enumerate(folder.iterdir()):
            if i >= limit:
                break
            if p.name.startswith("."):
                continue
            if p.is_dir():
                subs += 1
                if DATED.search(p.name):
                    dated += 1
            elif p.suffix.lower() in PHOTO_EXT:
                photos += 1
    except OSError:
        return 0, 0
    return dated * 3 + (2 if photos >= 5 else 0) + (1 if subs >= 3 else 0), subs


def shoot_folders(drive, limit=2):
    found = []
    try:
        tops = [p for p in Path(drive).iterdir() if p.is_dir() and not p.name.startswith(".")]
    except OSError:
        return []
    for p in tops[:60]:
        if p.name in ("Backups.backupdb", "System Volume Information", "$RECYCLE.BIN"):
            continue
        low = p.name.lower()
        if low.endswith(PACKAGES) or p.is_symlink():
            continue
        score, subs = _looks_like_shoot(p)
        named = bool(SHOOT_WORDS.search(low))
        if named:
            score += 2
        if score >= 3:
            found.append({"path": str(p), "name": p.name, "shoots": subs, "score": score,
                          "sure": named and not NOT_SHOOTS.search(low) and subs >= 2})
    found.sort(key=lambda f: -f["score"])
    return found[:limit]


def looks_like_card(top):
    top = Path(top)
    for rel in CARD_FOLDERS:
        try:
            if top.joinpath(*rel.split("/")).is_dir():
                return True
        except OSError:
            return True
    return False


def card_above(path):
    try:
        p = Path(path).expanduser().resolve()
    except OSError:
        p = Path(path).expanduser()
    for q in (p, *p.parents):
        if q == q.parent:
            break
        if looks_like_card(q):
            return q
        try:
            if os.path.ismount(str(q)):
                break
        except OSError:
            break
    return None


def card_folder_at(top):
    top = Path(top)
    for rel in CARD_FOLDERS:
        try:
            if top.joinpath(*rel.split("/")).is_dir():
                return rel
        except OSError:
            return rel
    return None


def _drive_top(path):
    row, _ = this_computer._volume_at(path)
    if row is not None and not row.get("system"):
        return Path(row["path"])
    if this_computer._pretend_volumes() is not None or on_internal_disk(path):
        return None
    top = this_computer._mount_of(path)
    if not top or top == os.path.abspath(os.sep):
        return None
    return Path(top)


def _quiet():
    return _read(0.3)[0]


def _marked_id(kind, drive_id, sf=None):
    rows = ((_quiet() if sf is None else sf).get("drives") or {}).get(kind) or []
    return bool(drive_id) and any(isinstance(r, dict) and str(r.get("id")) == str(drive_id) for r in rows)


def _marked(kind, path, sf=None):
    sf = _quiet() if sf is None else sf
    if not ((sf.get("drives") or {}).get(kind) or []):
        return False
    return _marked_id(kind, this_computer.drive_id(path), sf)


def mine(path, sf=None):
    return _marked("mine", path, sf)


def asked(path, sf=None):
    if not _marked("asked", path, sf):
        return False
    top = _drive_top(path)
    return top is not None and not looks_like_card(top)


def _backups_at(top, most=500):
    n = 0
    try:
        for i, r in enumerate(sorted(os.listdir(Path(top) / RECORDS_NAME))):
            if i >= most:
                break
            d = Path(top) / RECORDS_NAME / r
            if (d / "settled.json").is_file() or (d / "manifest.json").is_file():
                n += 1
    except OSError:
        return 0
    return n


def _assistant_folder(folder):
    inner = this_computer.listing(folder)
    if inner is None:
        return False, None
    content = next((c for c in CONTENT_NAMES if c in inner and (Path(folder) / c).is_dir()), None)
    return bool(content or ".studio" in inner), content


def in_use(top, sf=None):
    top = Path(top)
    d = ((_quiet() if sf is None else sf).get("drives") or {})
    for key in ("session", "second"):
        if d.get(key) and _inside(d[key], top):
            sid = d.get(f"{key}_id")
            here = this_computer.drive_id(top) if sid else None
            if sid and here and str(here) != str(sid):
                continue
            return True
    names = this_computer.listing(top) or set()
    for a in ASSISTANT_NAMES:
        if a in names and _assistant_folder(top / a)[0]:
            return True
    return _backups_at(top) > 0


def is_card(path):
    top = _drive_top(path)
    if top is None or not looks_like_card(top):
        return None
    sf = _quiet()
    if mine(top, sf) or in_use(top, sf):
        return None
    return top


def card_like_in_use(path):
    top = _drive_top(path)
    if top is None or not looks_like_card(top):
        return None
    sf = _quiet()
    if mine(top, sf) or not in_use(top, sf):
        return None
    return top


def card_for_place(path):
    top = card_above(path)
    if top is not None and mine(top):
        return None
    return top


def card_line(top):
    name = this_computer.drive_called(top) or Path(top).name or str(top)
    return OUR_WORDS["card_like"].format(name=name, folder=(card_folder_at(top) or "DCIM").split("/")[-1])


def _card_why(path):
    looks = card_like_in_use(path)
    return CARD_WORDS if looks is None else card_line(looks)


def cards_in():
    found = this_computer.cards()
    if not found:
        return found
    sf = _quiet()
    if not ((sf.get("drives") or {}).get("mine") or []):
        return found
    return [c for c in found if not _marked_id("mine", this_computer._drive_id(c), sf)]


def _mark(kind, path, why=None, need_card=False):
    def no(words):
        if isinstance(why, list):
            why.append(words)
        return False
    root = this_computer.drive_root(path)
    if not Path(root).is_dir():
        vol = this_computer.volume_by_name(str(path))
        if not vol:
            return no(OUR_WORDS["mine_not_there"])
        root = Path(vol["path"])
    top = _drive_top(root)
    if top is None:
        return no(OUR_WORDS["mine_own_disk"])
    if need_card and not looks_like_card(top):
        return no(OUR_WORDS["mine_not_needed"])
    did = this_computer.drive_id(top)
    if not did:
        return no(OUR_WORDS["mine_no_id"])
    sf = load()
    if cant_read():
        return no(CANT_READ)
    d = sf.setdefault("drives", {})
    if _marked_id(kind, did, sf):
        return True
    _add_mark(d, kind, top, did)
    try:
        save(sf)
    except OSError:
        return no(CANT_READ)
    return True


def _add_mark(d, kind, top, did=None):
    did = did or this_computer.drive_id(top)
    if not did:
        return False
    rows = [r for r in (d.get(kind) or []) if isinstance(r, dict) and str(r.get("id")) != str(did)]
    called = (this_computer._volume_at(top)[0] or {}).get("name") if this_computer.WINDOWS else this_computer.drive_words(top)
    rows.append({"id": str(did), "name": called or Path(top).name})
    d[kind] = rows
    if kind == "mine":
        left = [r for r in (d.get("asked") or []) if isinstance(r, dict) and str(r.get("id")) != str(did)]
        if left:
            d["asked"] = left
        else:
            d.pop("asked", None)
    return True


def mark_mine(path, why=None):
    return _mark("mine", path, why, need_card=True)


def mark_asked(path, why=None):
    return _mark("asked", path, why)


def can_write(folder, probe=True):
    if not probe:
        try:
            return bool(os.access(str(folder), os.W_OK)) and this_computer.read_only(folder) is not True
        except OSError:
            return False
    test = Path(folder) / ".studio-write-test"
    try:
        test.write_text("ok", encoding="utf-8")
    except OSError:
        return False
    try:
        test.unlink()
    except OSError:
        pass
    return True


def room_needed(source):
    try:
        import cards
        return sum(s for _, s in cards.files_on(Path(source))) * 1.05 + 2 * 1024 ** 3
    except Exception:
        return None


def cannot_use(place, need=None, found=None, probe=True):
    place = Path(place)
    found = drives() if found is None else found
    row = next((x for x in found if _inside(place, x["path"])), None)
    name = row["name"] if row else (this_computer.drive_words(place) or f"this {this_computer.COMPUTER}")
    if not place.is_dir():
        return f"{name} is not there right now."
    card = is_card(place)
    if card is not None:
        return card_line(card)
    if probe and card_like_in_use(place) is not None:
        probe = False
    if not can_write(place, probe):
        return f"I can't save photos to {name}: it can be read but not written to."
    if need:
        free = row["free"] if row and row.get("free") else this_computer.free_bytes(place)
        if free is not None and free < need:
            return (f"{name} does not have room for this card: about {need / 1e9:.0f} GB is needed and "
                    f"{free / 1e9:.0f} GB is free.")
    return None


BLANK_NAMES = re.compile(r"^(untitled|no name)( \d+)?$", re.IGNORECASE)


def drives():
    out = []
    sf = None
    for vol in this_computer.volumes():
        v = Path(vol["path"])
        total, free = vol["total"], vol["free"]
        try:
            if total < 8 * 1024 ** 3 or vol["system"]:
                continue
            if looks_like_card(v):
                sf = _quiet() if sf is None else sf
                if not ((sf.get("drives") or {}).get("mine") and _marked_id("mine", this_computer._drive_id(vol), sf)):
                    continue
            if (v / "Backups.backupdb").is_dir() or (v / ".com.apple.timemachine.supported").exists():
                continue
        except OSError:
            continue
        folders = shoot_folders(v)
        root_score, _ = _looks_like_shoot(v)
        has_shoots = bool(folders) or root_score >= 3
        blank = bool(BLANK_NAMES.match(str(vol["name"]).strip())) and not has_shoots
        if blank:
            sf = _quiet() if sf is None else sf
            marks = sf.get("drives") or {}
            if (marks.get("asked") or marks.get("mine")):
                did = this_computer._drive_id(vol)
                blank = not (_marked_id("asked", did, sf) or _marked_id("mine", did, sf))
        out.append({"path": str(v), "name": vol["shown"], "total_gb": round(total / 1024 ** 3),
                    "free_gb": round(free / 1024 ** 3), "free": free, "shoot_folders": folders,
                    "maybe_card": this_computer.removable(vol) is True, "blank_name": blank,
                    "has_shoots": has_shoots, "recommended": False})
    out.sort(key=lambda d: (-int(d["has_shoots"]), -d["total_gb"]))
    if out:
        out[0]["recommended"] = True
    return out


def on_internal_disk(path):
    p = Path(path).expanduser()
    pretend = this_computer._pretend_volumes()
    if pretend is not None:
        return not any(_inside(p, v["path"]) for v in pretend if not v.get("system"))
    try:
        if os.name == "nt":
            sysdrive = (os.environ.get("SystemDrive") or "C:").upper()
            return p.resolve().drive.upper() == sysdrive
        if str(p).startswith("/Volumes/"):
            return False
        here = p if p.exists() else next((q for q in p.parents if q.exists()), Path("/"))
        if str(here.resolve()).startswith("/Volumes/"):
            return False
        return os.stat(here).st_dev == os.stat("/").st_dev
    except OSError:
        return False


def _letter(path):
    m = re.match(r"\s*([A-Za-z]):", str(path or ""))
    return m.group(1).upper() if m else None


def drive_facts(path):
    if not this_computer.WINDOWS:
        return None, None
    letter = _letter(path)
    for v in this_computer.volumes() if letter else []:
        if _letter(v["path"]) == letter:
            return v.get("name"), v.get("id")
    return None, None


def keep_drive_facts(d, key, was=None):
    names = (f"{key}_label", f"{key}_id", f"{key}_rel")
    if this_computer.WINDOWS or not d.get(key):
        for k in names:
            d.pop(k, None)
        if not d.get(key):
            return
        label, vid = drive_facts(d[key])
        if label:
            d[f"{key}_label"] = label
        if vid:
            d[f"{key}_id"] = vid
        return
    row, rel = this_computer._volume_at(d[key])
    vid = this_computer._drive_id(row) if (row is not None and not row.get("system")) else None
    if vid:
        d[f"{key}_label"] = row["name"]
        d[f"{key}_id"] = str(vid)
        d[f"{key}_rel"] = rel or ""
        return
    if was and str(was) == str(d[key]) and d.get(f"{key}_id"):
        return
    for k in names:
        d.pop(k, None)


def learn_drive_facts(key="session"):
    learn_home_facts()
    if this_computer.WINDOWS:
        return False
    sf = load()
    if cant_read():
        return False
    d = sf.get("drives") or {}
    if not d.get(key) or d.get(f"{key}_id"):
        return False
    keep_drive_facts(d, key)
    if not d.get(f"{key}_id"):
        return False
    try:
        save(sf)
    except OSError:
        return False
    return True


def _there(path):
    try:
        return Path(this_computer.drive_root(path)).expanduser().is_dir()
    except OSError:
        return False


def drive_today(d, key):
    try:
        return _drive_today(d, key)
    except Exception:
        path = d.get(key) if isinstance(d, dict) else None
        return {"state": "same", "path": path, "name": None, "words": None}


def _drive_today(d, key):
    path, sid = d.get(key), d.get(f"{key}_id")
    label = d.get(f"{key}_label")
    out = {"state": "same", "path": path, "name": label or (this_computer.drive_words(path) if path else None),
           "words": None}
    if not path:
        out["state"] = "away"
        return out
    there = _there(path)
    if not sid:
        if not there:
            out["state"] = "away"
        return out
    if this_computer.WINDOWS:
        letter = _letter(path)
        vols = this_computer.volumes()
        here = next((v for v in vols if _letter(v["path"]) == letter), None) if letter else None
        if here and (here.get("id") == sid or not here.get("id")):
            return out
        elsewhere = next((v for v in vols if v.get("id") == sid), None)
        if elsewhere:
            rest = str(path)[2:].lstrip("\\/")
            out.update(state="elsewhere", path=str(Path(elsewhere["path"]) / rest) if rest else elsewhere["path"])
        elif here:
            out.update(state="other", name=here.get("shown") or here.get("name"), words=drive_moved(d, key))
        else:
            out["state"] = "away"
        return out
    row, _ = this_computer._volume_at(path)
    here = None
    if row is not None and not row.get("system"):
        here = this_computer._drive_id(row)
        if here and str(here) == str(sid):
            return out
    root = this_computer.drive_there({"id": sid, "name": label}, strict=True)
    if root and not (row is not None and str(row["path"]) == str(root)):
        rel = d.get(f"{key}_rel") or ""
        out.update(state="elsewhere", path=str(Path(root).joinpath(*rel.split("/"))) if rel else str(root))
        return out
    if row is not None and not row.get("system") and here:
        out.update(state="other", name=row["shown"],
                   words=OUR_WORDS["other_second" if key == "second" else "other_session"].format(name=row["shown"]))
        return out
    if not there:
        out["state"] = "away"
    return out


_HOME_LOOKED = {}
HOME_LOOK_AGAIN = 2.0


def _home_note(sf):
    p = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
    note = p.get("drive")
    if isinstance(note, dict) and note.get("id"):
        return note
    return _session_note(sf)


def _session_note(sf):
    p = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
    d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
    at, home = d.get("session"), p.get("home")
    if not (d.get("session_id") and isinstance(at, str) and at and isinstance(home, str) and home):
        return None
    if this_computer.WINDOWS:
        root = Path(at).anchor
    else:
        rel = [x for x in str(d.get("session_rel") or "").split("/") if x]
        parts = Path(at).parts
        if rel and list(parts[-len(rel):]) != rel:
            return None
        root = str(Path(*parts[:len(parts) - len(rel)]))
    under = this_computer._under(home, root) if root and root != "/" else None
    if under is None:
        return None
    name = d.get("session_label") or ""
    return {"name": name, "shown": name, "id": str(d["session_id"]), "rel": under}


def _home_apart(sf):
    p = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
    d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
    return bool(p.get("apart")) and str(p["apart"]) == str(d.get("session_id") or "")


def home_today(sf):
    p = (sf.get("posts") or {}).get("home") if isinstance(sf.get("posts") or {}, dict) else None
    if not p:
        return None
    h = Path(p)
    try:
        there = h.is_dir()
        note = _home_note(sf)
        if not note:
            return h
        d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
        sid = str(d.get("session_id") or "")
        own = sid == str(note["id"]) or _home_apart(sf)
        if there:
            if not own or not _another_drive_there(h, note):
                return h
        elif sid and not own:
            now_on = _session_note(sf)
            if now_on:
                root = this_computer.drive_there(now_on, strict=True)
                if not root or Path(root).joinpath(*[x for x in now_on["rel"].split("/") if x]).is_dir():
                    return h
        key = (str(p), str(note["id"]), there)
        last = _HOME_LOOKED.get(key)
        if last is not None and time.monotonic() - last < HOME_LOOK_AGAIN:
            return h
        import where
        now = where.today(p, note)
        if now is not None and now.is_dir():
            return now
        _HOME_LOOKED[key] = time.monotonic()
    except Exception:
        pass
    return h


def home_on_other_drive(sf):
    try:
        p = sf.get("posts")
        note = p.get("drive") if isinstance(p, dict) and p.get("home") and p.get("apart") else None
        if not (isinstance(note, dict) and note.get("id")) or not Path(p["home"]).is_dir():
            return None
        here = this_computer.drive_id(p["home"])
        if not here or str(here) == str(note["id"]):
            return None
        d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
        if str(here) == str(d.get("session_id") or "") and not _home_apart(sf):
            return None
        return None if this_computer.drive_there(note, strict=True) else note
    except Exception:
        return None


def _another_drive_there(h, note):
    key = (str(h), str(note["id"]), os.stat(h).st_dev)
    last = _HOME_LOOKED.get(key)
    if last is not None and time.monotonic() - last < HOME_LOOK_AGAIN:
        return False
    if sum(1 for v in this_computer.volumes() if not v.get("system")) > 1:
        here = this_computer.drive_id(h)
        if here and str(here) != str(note["id"]):
            return True
    _HOME_LOOKED[key] = time.monotonic()
    return False


def keep_home_facts(sf, chosen=False):
    p = sf.get("posts")
    if not isinstance(p, dict) or not p.get("home"):
        return False
    d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
    sid = str(d.get("session_id") or "")
    if chosen and sid:
        import where
        now = where.drive_note(Path(p["home"]))
        if now and now.get("id") and str(now["id"]) != sid:
            p["drive"], p["apart"] = now, sid
            return True
    note, today = _home_note(sf), home_today(sf)
    changed = False
    if p.get("apart") and note and sid == str(note["id"]):
        p.pop("apart")
        changed = True
    if note and p.get("drive") != note:
        p["drive"], changed = dict(note), True
    try:
        if str(today) != str(p["home"]):
            if Path(p["home"]).is_dir():
                return changed
            p["home"], changed = str(today), True
        if today.is_dir():
            import where
            now = where.drive_note(today)
            if (not chosen and note and now and str(now.get("id")) != str(note["id"])
                    and (sid != str(now.get("id")) or _home_apart(sf))):
                return changed
            if now and now.get("id") and now != p.get("drive") and (changed or not note or str(now["id"]) != str(note["id"])):
                p["drive"], changed = now, True
                if str(now["id"]) == sid:
                    p.pop("apart", None)
    except OSError:
        pass
    return changed


def learn_home_facts():
    try:
        sf = load()
        if not sf or cant_read():
            return False
        about = lambda s: json.dumps([s.get("posts"), s.get("drives")], sort_keys=True, default=str)
        before = about(sf)
        if keep_home_facts(sf):
            now = load()
            if not now or cant_read() or about(now) != before:
                return False
            now["posts"] = sf["posts"]
            save(now)
            return True
    except Exception:
        pass
    return False


def follow_drive(key="session"):
    sf = load()
    if cant_read():
        return None
    d = sf.get("drives") or {}
    today = drive_today(d, key)
    if today["state"] != "elsewhere" or not today.get("path"):
        return None
    name = today.get("name") or "Your drive"
    keep_home_facts(sf)
    if not set_drive(d, key, today["path"]):
        return None
    sf["drives"] = d
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note": OUR_WORDS["followed"].format(name=name)})
    try:
        save(sf)
    except OSError:
        return None
    return d[key]


def drive_moved(d, key):
    if not this_computer.WINDOWS:
        today = drive_today(d, key)
        return today["words"] if today["state"] == "other" else None
    saved, path = d.get(f"{key}_id"), d.get(key)
    letter = _letter(path)
    if not saved or not letter:
        return None
    vols = this_computer.volumes()
    here = next((v for v in vols if _letter(v["path"]) == letter), None)
    if here and (here.get("id") == saved or not here.get("id")):
        return None
    elsewhere = next((v for v in vols if v.get("id") == saved), None)
    if here is None and elsewhere is None:
        return None
    name = d.get(f"{key}_label") or ("your photo drive" if key == "session" else "your second-copy drive")
    there = f"{name} is {_letter(elsewhere['path'])}: now" if elsewhere else f"{name} isn't plugged in"
    if here:
        try:
            card = (Path(here["path"]) / "DCIM").is_dir()
        except OSError:
            card = False
        now = f"{letter}: is {'the memory card' if card else here.get('name') or 'another drive'} today"
    else:
        now = f"nothing is at {letter}: today"
    return (f"Windows gave your drives different letters today: {there}, and {now}. I won't start until we're sure "
            "where your photos are going.")


def set_drive(d, key, path, why=None):
    root = this_computer.drive_root(path)
    if not root.is_dir():
        return False
    if is_card(root) is not None:
        if isinstance(why, list):
            why.append(CARD_WORDS)
        return False
    looks = card_like_in_use(root)
    if looks is not None:
        if isinstance(why, list):
            why.append(card_line(looks))
        return False
    was = d.get(key)
    d[key] = str(root.expanduser().resolve())
    keep_drive_facts(d, key, was)
    return True


SHOOTS_ON_COMPUTER = "Shoots"


def skipped_lines(skipped):
    out = []
    for x in skipped or ():
        out.append(f"NOT OFFERED: {x['name']}: {x['why']}  (say this in one plain line only if they ask about that drive)")
    return out


def ask_words(state, found=(), skipped=(), left_off=()):
    lines = _ask_words(state, found, skipped)
    for x in left_off or ():
        lines.append(f"NOT OFFERED: {x['name']}: {x['why']}  (say this in one plain line only if they ask about that "
                     f"drive. If they say it is their photo drive:  studio_file.py set --mine \"{x['path']}\"   and run "
                     "the backup again.)")
    return lines


def _ask_words(state, found=(), skipped=()):
    if state == "ask-which":
        lines = ["ASK which-drive",
                 "More than one drive is plugged in, so this is the one question, asked once ever:",
                 '  "Which drive should your photos go on?"  One button per drive, by its name and free space, '
                 "the recommended one first:"]
        lines += drive_lines(found)
        lines += skipped_lines(skipped)
        lines += ['Then save it:  studio_file.py defaults --drive "<that drive\'s path>"   and run the backup again. '
                  "Ask nothing else."]
        return lines
    if state == "ask-sure":
        d = found[0]
        return ["ASK is-this-the-drive",
                f"One thing is plugged in besides the card, {d['name']}, and it may be a memory card or a USB stick "
                "rather than a photo drive, so it is not chosen by itself. This is the one question, asked once ever:",
                f'  "Should your photos go on {d["name"]}?"  [Yes, on {d["name"]}]  [No, I\'ll plug my drive in]',
                f'Yes:  studio_file.py defaults --drive "{d["path"]}"   and run the backup again.',
                "No: wait for them to say it is in, then run the backup again. Ask nothing else."]
    here = this_computer.COMPUTER
    if skipped:
        x = skipped[0]
        return ["ASK no-drive",
                f"The only drive plugged in cannot be used today. Say this first, as it is: \"{x['why']}\"",
                "Nothing was saved. Then the one question, asked once ever:",
                f'  "Where should your photos go?"  [I\'ll plug another drive in]  [On this {here} for now]',
                "Plug one in: wait for them to say it is in, then run the backup again.",
                f"On this {here} for now:  studio_file.py defaults --computer   and run the backup again."]
    return ["ASK no-drive",
            "No external drive is plugged in, so this is the one question, asked once ever:",
            f'  "I don\'t see an external drive. Where should your photos go?"  [I\'ll plug one in]  [On this {here} for now]',
            "Plug one in: wait for them to say it is in, then run the backup again.",
            f"On this {here} for now:  studio_file.py defaults --computer   and run the backup again. "
            "No speech about external drives now; the report says one quiet line afterwards."]


def drive_lines(found):
    out = []
    for d in found:
        tag = "   (recommended: already has shoots on it)" if d["recommended"] and d["has_shoots"] else ("   (recommended)" if d["recommended"] else "")
        out.append(f"{d['path']}   {d['name']}   {d['total_gb']:,} GB, {d['free_gb']:,} GB free{tag}")
        for f in d["shoot_folders"]:
            out.append(f"    shoot folder: {f['name']}   {f['shoots']} folders in there")
    return out


def _same(a, b):
    try:
        return Path(a).expanduser().resolve() == Path(b).expanduser().resolve()
    except OSError:
        return False


def _inside(inner, outer):
    try:
        i, o = Path(inner).expanduser().resolve(), Path(outer).expanduser().resolve()
    except (OSError, TypeError, ValueError):
        return False
    return i == o or o in i.parents


def _where_words(place, found):
    for d in found:
        if _same(place, d["path"]):
            return d["name"], "right on the drive"
    for d in found:
        if _inside(place, d["path"]):
            return d["name"], f"in {Path(place).name}"
    drive = this_computer.drive_words(place)
    if drive:
        return drive, ("right on the drive" if len(Path(place).parts) <= 3 else f"in {Path(place).name}")
    return f"this {this_computer.COMPUTER}", f"in {Path(place).name}"


def place_on(drive):
    root = this_computer.drive_root(drive)
    top = next((x for x in drives() if _same(root, x["path"])), None)
    return sure_place(top) if top else root


def sure_place(row):
    sure = [f for f in row["shoot_folders"] if f.get("sure")]
    return Path(sure[0]["path"]) if sure else Path(row["path"])


def use_next(drive=None, computer=False):
    sf = load()
    if cant_read():
        return {"state": "stop", "why": CANT_READ}
    d = sf.setdefault("drives", {})
    now = d.get("session")
    if computer:
        place = this_computer.known_folder("Pictures") / SHOOTS_ON_COMPUTER
        name, where = f"this {this_computer.COMPUTER}", f"in {SHOOTS_ON_COMPUTER}, inside Pictures"
        if now and on_internal_disk(now):
            return {"state": "same", "place": now, "drive": name, "where": where}
    else:
        root = this_computer.drive_root(drive or "")
        if not drive or not root.is_dir():
            return {"state": "stop", "why": "That drive is not plugged in right now."}
        replaced = bool(now) and _inside(now, root) and drive_today(d, "session")["state"] in ("other", "elsewhere")
        if now and _inside(now, root) and not replaced:
            n, w = _where_words(now, drives())
            return {"state": "same", "place": now, "drive": n, "where": w}
        place = Path(now) if replaced and Path(now).is_dir() else place_on(root)
        name, where = _where_words(place, drives())
        if d.get("second") and second_remembered() and (_inside(d["second"], root) or _inside(place, d["second"])):
            return {"state": "second", "place": str(place), "drive": name, "where": where}
        why = cannot_use(place)
        if why:
            return {"state": "stop", "why": why, "cannot": True}
    if computer:
        place.mkdir(parents=True, exist_ok=True)
    why = []
    keep_home_facts(sf)
    if not set_drive(d, "session", place, why):
        return {"state": "stop", "why": why[0] if why else "That drive is not plugged in right now."}
    keep_home_facts(sf)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                       (f"Shoots are kept on this {this_computer.COMPUTER}'s own disk, in {SHOOTS_ON_COMPUTER} inside Pictures; "
                                        "chosen on the report." if computer else
                                        f"Photos go onto {name}, {where}, from now on: chosen on the report.")})
    save(sf)
    return {"state": "saved", "place": d["session"], "drive": name, "where": where}


def set_backup_place(place, source=None, need=None, computer=False, picked=False):
    if computer:
        folder = this_computer.known_folder("Pictures") / SHOOTS_ON_COMPUTER
    else:
        folder = Path(str(place or "")).expanduser()
        if not place or not folder.is_absolute() or not folder.is_dir():
            return {"state": "stop", "why": "That folder is not there right now."}
    if card_for_place(folder if folder.is_dir() else folder.parent) is not None:
        return {"state": "stop", "why": _card_why(folder if folder.is_dir() else folder.parent)}
    if source:
        if _inside(source, folder) or _inside(folder, source):
            return {"state": "stop", "why": "That is where the photos are coming from. Pick a different place."}
        try:
            import backup
            why = backup.onto_itself(source, folder, "the backup")
        except Exception:
            why = None
        if why:
            return {"state": "stop", "why": why}
    if computer:
        folder.mkdir(parents=True, exist_ok=True)
    why = cannot_use(folder, need)
    if why:
        return {"state": "stop", "why": why}
    sf = load()
    if cant_read():
        return {"state": "stop", "why": CANT_READ}
    d = sf.setdefault("drives", {})
    try:
        exact = str(folder.resolve())
    except OSError:
        exact = str(folder)
    n = sf.setdefault("naming", {})
    named = bool(n.get("folder_pattern"))
    if d.get("session") == exact and named:
        if picked:
            before = {k: d.get(k) for k in ("session_label", "session_id", "session_rel")}
            keep_drive_facts(d, "session", d["session"])
            posts_ = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
            moved = bool(posts_.get("drive")) and keep_home_facts(sf)
            if moved or before != {k: d.get(k) for k in ("session_label", "session_id", "session_rel")}:
                save(sf)
        return {"state": "same", "place": exact}
    why = []
    keep_home_facts(sf)
    if not set_drive(d, "session", folder, why):
        return {"state": "stop", "why": why[0] if why else "That folder is not there right now."}
    keep_home_facts(sf)
    if not named:
        n.update(OFFERED[0])
        n.pop("example", None)
        n.setdefault("file_names", FILE_NAMES_DEFAULT)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                       f"Backups go into {place_words(d['session'])}: picked on the home page."})
    save(sf)
    return {"state": "saved", "place": d["session"]}


def set_offered(n):
    if type(n) is not int or not 1 <= n <= len(OFFERED):
        raise ValueError("not one of the offered ways")
    sf = load()
    if cant_read():
        raise Unreadable()
    now, way = sf.setdefault("naming", {}), OFFERED[n - 1]
    if now.get("folder_pattern") == way["folder_pattern"] and now.get("date_format") == way["date_format"]:
        return False
    now.update(way)
    now.pop("example", None)
    now.setdefault("file_names", FILE_NAMES_DEFAULT)
    save(sf)
    return True


def _left_off(source=None):
    out = []
    for vol in this_computer.volumes():
        v = Path(vol["path"])
        try:
            if vol["system"] or vol["total"] < 8 * 1024 ** 3 or not looks_like_card(v):
                continue
        except OSError:
            continue
        if source and (_inside(source, v) or _inside(v, source)):
            continue
        if mine(v):
            continue
        out.append({"name": vol["shown"], "path": str(v), "why": card_line(v)})
    return out


def choose_defaults(drive=None, computer=False, write=True, source=None, need=None):
    sf = load()
    if cant_read():
        return {"state": "stop", "why": CANT_READ}
    d = sf.get("drives") or {}
    if d.get("session"):
        name, where = _where_words(d["session"], drives())
        other = False
        if computer:
            other = not on_internal_disk(d["session"])
        elif drive:
            root = this_computer.drive_root(drive)
            other = not (_inside(d["session"], root) or _inside(root, d["session"]))
        return {"state": "set-other" if other else "set", "place": d["session"], "drive": name, "where": where}
    found = drives()
    if source:
        found = [x for x in found if not _inside(source, x["path"])]
        if found and not any(x["recommended"] for x in found):
            found[0]["recommended"] = True
        if need is None and not computer:
            need = room_needed(source)
    note = None
    if computer:
        place = this_computer.known_folder("Pictures") / SHOOTS_ON_COMPUTER
        name, where = f"this {this_computer.COMPUTER}", f"in {SHOOTS_ON_COMPUTER}, inside Pictures"
        note = (f"Shoots are kept on this {this_computer.COMPUTER}'s own disk, in {SHOOTS_ON_COMPUTER} inside Pictures; "
                "said OK on the first backup.")
    elif drive:
        root = this_computer.drive_root(drive)
        if not root.is_dir():
            return {"state": "stop", "why": f"{drive} is not a folder I can see."}
        if card_for_place(root) is not None:
            return {"state": "stop", "why": _card_why(root)}
        if source and (_inside(source, root) or _inside(root, source)):
            return {"state": "stop", "why": "That is where the photos are coming from. Pick a different drive."}
        place = place_on(root)
        name, where = _where_words(place, drives())
        why = cannot_use(place, need, probe=write)
        if why:
            return {"state": "stop", "why": why}
    elif len(found) == 1:
        only = found[0]
        place = sure_place(only)
        name, where = _where_words(place, found)
        unsure = bool(only.get("maybe_card") or only.get("blank_name")) and not asked(only["path"], sf)
        why = cannot_use(place, need, found, probe=write and not unsure)
        if why:
            return {"state": "ask-none", "drives": [], "skipped": [{"name": only["name"], "why": why}],
                    "left_off": _left_off(source)}
        if unsure:
            return {"state": "ask-sure", "drives": found, "left_off": _left_off(source)}
    else:
        skipped = []
        for x in found:
            why = cannot_use(sure_place(x), need, found, probe=False)
            if why:
                skipped.append({"name": x["name"], "why": why})
        return {"state": "ask-which" if found else "ask-none", "drives": found, "skipped": skipped,
                "left_off": _left_off(source)}
    got = {"state": "chose" if write else "would", "place": str(place), "drive": name, "where": where}
    if not write:
        return got
    if computer:
        place.mkdir(parents=True, exist_ok=True)
    d = sf.setdefault("drives", {})
    why = []
    if not set_drive(d, "session", place, why):
        return {"state": "stop", "why": why[0] if why else f"{place} is not a folder I can see."}
    if drive and not computer:
        row = next((x for x in drives() if _inside(place, x["path"])), None)
        if row and (row.get("maybe_card") or row.get("blank_name")):
            _add_mark(d, "asked", Path(row["path"]))
    got["place"] = d["session"]
    n = sf.setdefault("naming", {})
    if not n.get("folder_pattern"):
        n.update(OFFERED[0])
        n.pop("example", None)
        n.setdefault("file_names", FILE_NAMES_DEFAULT)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note": note or
                                       f"Photos go onto {name}, {where}: chosen by itself on the first backup."})
    save(sf)
    return got


def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


FIND_FOLDERS = 400
FIND_SECONDS = 6.0


def _folders_at(top, most=None):
    out = []
    try:
        with os.scandir(top) as rows:
            for e in rows:
                if e.name.startswith((".", "$")) or e.name in ASSISTANT_NAMES or e.name in ("Backups.backupdb", "System Volume Information") \
                        or e.name.lower().endswith(PACKAGES):
                    continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        out.append(e.path)
                except OSError:
                    continue
    except OSError:
        return []
    return [Path(x) for x in sorted(out)[:FIND_FOLDERS if most is None else most]]


def _found_at(place, row):
    top, names = Path(row["path"]), this_computer.listing(place) or set()
    home, kits = None, 0
    for a in ASSISTANT_NAMES:
        if a not in names or not (place / a).is_dir():
            continue
        ours, content = _assistant_folder(place / a)
        if not ours:
            continue
        home = place / a
        if content:
            try:
                kits = sum(1 for k in os.listdir(home / content)[:2000] if (home / content / k / ".kit").is_dir())
            except OSError:
                kits = 0
        break
    backups = _backups_at(place) if RECORDS_NAME in names else 0
    if not home and not backups:
        return None
    said = []
    if home:
        said.append("an Assistant folder" + (f" with {_plural(kits, 'post kit')}" if kits else ""))
    if backups:
        said.append(_plural(backups, "backup"))
    at = f" on {row['name']}" if place == top else f" in {place.name} on {row['name']}"
    return {"drive": row["name"], "path": str(place), "home": str(home) if home else None, "kits": kits,
            "backups": backups, "words": " and ".join(said) + at}


def find_existing():
    if os.environ.get("STUDIO_HOME") and this_computer._pretend_volumes() is None:
        return []
    out, until = [], time.monotonic() + FIND_SECONDS
    rows = drives()
    for row in rows:
        got = _found_at(Path(row["path"]), row)
        if got:
            out.append(got)
    for row in rows:
        for place in _folders_at(row["path"]):
            if time.monotonic() > until:
                break
            got = _found_at(place, row)
            if got:
                out.append(got)
    return out


def found_words(found=None):
    found = find_existing() if found is None else found
    first = next((f for f in found if f.get("home")), None)
    return OUR_WORDS["found_named"].format(drive=first["drive"]) if first else None


def _adopt_drive_there(sf, h):
    p = sf["posts"]
    note = p.get("drive")
    here = this_computer.drive_id(h) if isinstance(note, dict) and note.get("id") and h.is_dir() and is_card(h) is None else None
    if not here or str(here) == str(note["id"]):
        return False
    p.pop("drive")
    p.pop("apart", None)
    keep_home_facts(sf, chosen=True)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                       f"Your Assistant folder is the one already in {place_words(h.parent)}."})
    return True


def adopt(place=None, home=None):
    sf = load()
    how = state()
    if how == "busy":
        return {"state": "stop", "why": CANT_READ}
    afresh = how == "unreadable"
    if afresh:
        sf = {}
    d = sf.setdefault("drives", {})
    changed, stops = False, []
    if place:
        root = this_computer.drive_root(place)
        if d.get("session"):
            if not _same(d["session"], root):
                stops.append(OUR_WORDS["adopt_drive_on_file"])
        elif not root.is_dir():
            stops.append(OUR_WORDS["adopt_not_place"])
        else:
            why = []
            if set_drive(d, "session", root, why):
                changed = True
                n = sf.setdefault("naming", {})
                if not n.get("folder_pattern"):
                    n.update(OFFERED[0])
                    n.pop("example", None)
                    n.setdefault("file_names", FILE_NAMES_DEFAULT)
                sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                                   f"Backups go into {place_words(d['session'])}: found there from before."})
            else:
                stops.append(why[0] if why else OUR_WORDS["adopt_not_place"])
    if home:
        h = Path(home).expanduser()
        on_file = (sf.get("posts") or {}).get("home")
        if on_file:
            if not _same(on_file, h):
                stops.append(OUR_WORDS["adopt_home_on_file"])
            elif _adopt_drive_there(sf, h):
                changed = True
        elif not (h.is_dir() and h.name in ASSISTANT_NAMES and _assistant_folder(h)[0]) or is_card(h) is not None:
            stops.append(OUR_WORDS["adopt_not_home"])
        else:
            try:
                h = h.resolve()
            except OSError:
                pass
            sf["posts"] = {"home": str(h), "made": datetime.now().isoformat(timespec="seconds")}
            keep_home_facts(sf, chosen=True)
            sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                               f"Your Assistant folder is the one already in {place_words(h.parent)}."})
            changed = True
    got = {"place": d.get("session"), "home": (sf.get("posts") or {}).get("home")}
    if afresh and not changed:
        return dict(got, state="stop", why=" ".join(stops) or CANT_READ)
    if changed:
        try:
            save(sf, afresh=afresh)
        except OSError:
            return dict(got, state="stop", why=CANT_READ)
    if stops:
        return dict(got, state="stop", why=" ".join(stops), saved=changed)
    return dict(got, state="saved" if changed else "same")


def learn_pattern(example):
    ex = example.strip()
    for rx, fmt in DATE_FORMS:
        m = re.search(rx, ex, re.IGNORECASE)
        if not m:
            continue
        try:
            datetime.strptime(m.group(0).replace("Sept", "Sep"), fmt.replace("%-d", "%d"))
        except ValueError:
            continue
        before, after = ex[:m.start()], ex[m.end():]
        words = lambda s: re.search(r"[A-Za-z0-9]", s) is not None
        if words(before):
            sep = re.search(r"[^A-Za-z0-9]*$", before).group(0)
            shoot = before[:len(before) - len(sep)]
            pat = "{shoot}" + sep + "{date}" + after
        elif words(after):
            sep = re.match(r"^[^A-Za-z0-9]*", after).group(0)
            shoot = after[len(sep):]
            pat = before + "{date}" + sep + "{shoot}"
        else:
            return None
        got = {"folder_pattern": pat, "date_format": fmt, "example": ex, "example_shoot": shoot.strip()}
        if " " not in shoot.strip() and "_" in shoot:
            got["space"] = "_"
        return got
    return None


def render(naming, shoot, when):
    pat = naming.get("folder_pattern") or "{shoot}, {date}"
    fmt = naming.get("date_format") or "%b %-d %Y"
    if isinstance(when, str):
        when = datetime.fromisoformat(when[:19] if len(when) > 10 else when)
    out = pat.replace("{date}", this_computer.strftime(when, fmt)).replace("{shoot}", shoot.replace(" ", naming.get("space", " ")))
    out = re.sub(r'[\\/:*?"<>|]+', " ", out).strip(" .")
    return this_computer.unreserved(out)


def place_words(path):
    if not path:
        return ""
    path = Path(path)
    drive = this_computer.drive_words(path)
    if not drive:
        return f"{path.name or path} on this {this_computer.COMPUTER}"
    here = path.name
    return drive if (not here or here == drive or len(path.parts) <= 3) else f"{here} on {drive}"


SECOND_EACH_TIME = ("A second copy is yours to ask for after each backup, on its report",
                    "a second copy when you ask for one on the report")
SECOND_EACH_TIME_MD = "- Second copy: asked for each time, with Make a second copy on a backup's report"


def second_remembered():
    try:
        import second_copy
        return bool(second_copy.REMEMBER_SECOND)
    except Exception:
        return False


def glance(sf=None):
    sf = load() if sf is None else sf
    drives_ = (sf or {}).get("drives", {})
    if not drives_.get("session"):
        return [], ""
    naming = sf.get("naming", {})
    lines = [("Photos go onto " + place_words(drives_["session"]), "photos onto " + place_words(drives_["session"]))]
    second = drives_.get("second") if second_remembered() else None
    lines.append(("A second copy goes onto " + place_words(second), "a second copy onto " + place_words(second)) if second
                 else SECOND_EACH_TIME if not second_remembered() else ("No second copy", "no second copy"))
    label = naming.get("label")
    if not label and naming.get("folder_pattern"):
        try:
            label = render(naming, "Smith Family", "2026-10-18T10:00:00")
        except Exception:
            label = None
    if label:
        lines.append((f"Folders named like \u201c{label}\u201d", f"folders like \u201c{label}\u201d"))
    if camera_names(naming):
        lines.append(("Photos keep the camera's own names", "photos keep the camera's names"))
    else:
        lines.append(("Photos named after the shoot, with the camera's number kept", "photos named after the shoot"))
    note = sf.get("note") or {}
    if CLIENT_NOTES and note.get("on"):
        how = "the way you write" if note.get("sample") else {"warm": "warm and personal", "plain": "short and plain",
                                                             "playful": "playful"}.get(note.get("tone"), "in your voice")
        sign = " / ".join(x.strip() for x in (note.get("sign_off") or "").splitlines() if x.strip())
        lines.append((f"Client notes written {how}" + (f", signed \u201c{sign}\u201d" if sign else ""), f"client notes {how}"))
    try:
        import json as _json
        import os as _os
        home = Path(_os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
        per_week = _json.loads((home / "posting.json").read_text(encoding="utf-8")).get("interval")
        if per_week:
            import posting_queue
            words = posting_queue.interval_words(per_week)
            lines.append((f"Posts lined up at {words}", f"posts at {words}"))
    except Exception:
        pass
    one = "; ".join(short for _, short in lines)
    return [long for long, _ in lines], one[:1].upper() + one[1:] + "."


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("glance", help="the usual, as short plain lines to glance at before a backup, and as one line for the question")
    sub.add_parser("drives")
    sub.add_parser("cards", help="memory cards in right now: one line each, the path first")
    sub.add_parser("found", help="what the Assistant already made on the drives plugged in (for someone whose settings are gone). A look; writes nothing")
    ad = sub.add_parser("adopt", help="on their yes, after `found`: use the Assistant folder and the backups' place that are already there")
    ad.add_argument("--home", help="the Assistant folder that `found` printed")
    ad.add_argument("--place", help="where backups go from now on: the place `found` printed")
    i = sub.add_parser("internal", help="is this folder on the computer's own disk? prints yes or no")
    i.add_argument("path")
    s = sub.add_parser("set")
    s.add_argument("--drive")
    s.add_argument("--second")
    s.add_argument("--no-second", action="store_true")
    s.add_argument("--mine", metavar="DRIVE", help="after THEY say so: this drive is their own photo drive even though it has a "
                   "camera folder (DCIM) at its top, so it is no longer taken for a memory card. The drive's path or name")
    s.add_argument("--example", help="a folder name from a past shoot to match")
    s.add_argument("--folder-pattern")
    s.add_argument("--date-format")
    s.add_argument("--offered", type=int, help="1 or 2: one of the two offered patterns")
    s.add_argument("--file-names", choices=["original", "shoot"])
    s.add_argument("--note", help="a line to remember about their setup (e.g. shoots kept on the computer's own disk, said OK)")
    s.add_argument("--name", help='what they call their helper ("Sherman"); every page and message uses it. "" to go back to the product\'s name')
    df = sub.add_parser("defaults", help="the first backup's setup, chosen by itself: the drive, where on it, the naming. Asks nothing")
    df.add_argument("--drive", help="the answer to the one question: the drive (or a folder on one) their photos go on")
    df.add_argument("--computer", action="store_true", help="they chose the computer itself: a Shoots folder inside Pictures")
    df.add_argument("--source", help="the card or folder about to be backed up; a drive that holds it is never chosen")
    df.add_argument("--dry-run", action="store_true", help="say what would be chosen; write nothing")
    p = sub.add_parser("pattern")
    p.add_argument("example")
    r = sub.add_parser("render")
    r.add_argument("shoot")
    r.add_argument("date")
    a = ap.parse_args()

    if a.cmd == "show":
        sf = load()
        print(as_markdown(sf) if sf else "No Studio File yet. The first 'backup now' sets it up.")
        return
    if a.cmd == "glance":
        lines, one = glance()
        if not lines:
            print("No setup yet. The first 'backup now' sets it up by itself.")
            return
        print("THE USUAL (say these to them, one short line each, exactly as written):")
        for ln in lines:
            print(ln)
        print("ONE LINE (put this in the question itself):")
        print(one)
        return
    if a.cmd == "defaults":
        if a.source:
            import cards
            if not cards.answers(a.source):
                sys.exit(f"STOP: {cards.QUIET_CARD}")
        got = choose_defaults(drive=a.drive, computer=a.computer, write=not a.dry_run, source=a.source)
        if got["state"] == "set":
            print(f"SET: {got['place']} | {got['drive']}")
            print("A drive is already on file. Nothing changed.")
        elif got["state"] == "set-other":
            print(f"SET-OTHER: {got['place']} | {got['drive']}")
            print(f"A different place is already on file ({got['drive']}, {got['where']}), so NOTHING CHANGED and their photos "
                  "would still go there. This command never changes a drive that is on file.")
            print('If they mean this as where their photos go from now on:  studio_file.py set --drive "<path>"')
            print('If it is for this one backup only:  night.py --source "<card>" --dest "<path>"')
            sys.exit(6)
        elif got["state"] in ("chose", "would"):
            print(f"{'CHOSE' if got['state'] == 'chose' else 'WOULD CHOOSE'}: {got['place']} | {got['drive']} | {got['where']}")
            if got["state"] == "would":
                print("Nothing written (dry run).")
        elif got["state"] == "stop":
            top = card_for_place(this_computer.drive_root(a.drive)) if a.drive else None
            if top is not None and got["why"] in (CARD_WORDS, card_line(top)):
                sys.exit(f"STOP: {got['why']}\n  Nothing was saved. Only if THEY say that drive is their own photo drive:  "
                         f"studio_file.py set --mine \"{top}\"   and then this command again.")
            sys.exit(f"STOP: {got['why']}")
        else:
            print("\n".join(ask_words(got["state"], got.get("drives", ()), got.get("skipped", ()), got.get("left_off", ()))))
            sys.exit(4 if got["state"] == "ask-none" else 3)
        return
    if a.cmd == "found":
        sf = peek()
        found = find_existing()
        on_file_home = (sf.get("posts") or {}).get("home")
        lost_home = bool(on_file_home) and not _there(home_today(sf))
        on_file_drive = (sf.get("drives") or {}).get("session")
        new = [f for f in found if (f["home"] and (lost_home or not on_file_home)) or (f["backups"] and not on_file_drive)]
        if state() == "unreadable":
            print("SETTINGS: there, and can't be read. `adopt` on their yes sets that file aside (never deleted) and starts the settings from what is found here.")
        if not new:
            print("NONE: nothing of the Assistant's found on the drives plugged in that is not already on file.")
            return
        for f in new:
            print(f"FOUND: {f['drive']} | {f['words']}")
            line = "  On their yes:  studio_file.py adopt"
            if f["home"] and lost_home:
                print("  " + OUR_WORDS["home_lost"].format(was=on_file_home, home=f["home"]))
                if not (f["backups"] and not on_file_drive):
                    continue
            if f["home"] and not on_file_home:
                print(f"  Assistant folder: {f['home']}")
                line += f' --home "{f["home"]}"'
            if f["backups"] and not on_file_drive:
                print(f"  Backups' records at: {f['path']}")
                line += f' --place "{f["path"]}"'
            print(line)
        print("Say what was found in one plain line and ask whether to use it. Adopt nothing unasked; make no new Assistant folder while one is found.")
        return
    if a.cmd == "adopt":
        if not a.home and not a.place:
            sys.exit("STOP: say what to adopt: --home and/or --place, as `studio_file.py found` printed them.")
        got = adopt(place=a.place, home=a.home)
        if got["state"] == "stop":
            sys.exit(f"STOP: {got['why']}" + (" (The rest was saved.)" if got.get("saved") else ""))
        print(f"{'ADOPTED' if got['state'] == 'saved' else 'SAME'}: photos go to {got.get('place') or '(not set)'} | "
              f"Assistant folder {got.get('home') or '(not set)'}")
        return
    if a.cmd == "cards":
        found = cards_in()
        if not found:
            print("No memory card in right now.")
        for c in found:
            print(f"{c['path']}   {c['shown']}")
        return
    if a.cmd == "drives":
        found = drives()
        if not found:
            print(f"No drives plugged in besides the {this_computer.COMPUTER} itself.")
        for ln in drive_lines(found):
            print(ln)
        return
    if a.cmd == "internal":
        print("yes" if on_internal_disk(a.path) else "no")
        return
    if a.cmd == "pattern":
        got = learn_pattern(a.example)
        if not got:
            sys.exit("Could not find a date in that name. Ask where the date goes, or offer the two patterns.")
        print(json.dumps(got, indent=1))
        print("Smith Family on Oct 18, 2026 would be:", render(got, "Smith Family", date(2026, 10, 18)))
        return
    if a.cmd == "render":
        print(render(load().get("naming", {}), a.shoot, a.date))
        return

    sf = load()
    if cant_read():
        sys.exit(f"STOP: {CANT_READ}")
    if a.mine:
        why = []
        if not mark_mine(a.mine, why):
            sys.exit(f"STOP: {why[0] if why else CANT_READ}")
        sf = load()
    d = sf.setdefault("drives", {})
    n = sf.setdefault("naming", {})
    if a.note:
        sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note": a.note})
    if a.name is not None:
        sf["name"] = " ".join(a.name.split())[:40]
    if a.drive:
        keep_home_facts(sf)
    for key, named in (("session", a.drive), ("second", a.second)):
        why = []
        if named and not set_drive(d, key, named, why):
            if why:
                sys.exit(f"STOP: {why[0]}\n  Nothing was saved. Only if THEY say that drive is their own photo drive:  "
                         f"studio_file.py set --mine \"{named}\"   and then this command again.")
            sys.exit(f"STOP: {named} is not a folder I can see.")
    if a.drive:
        keep_home_facts(sf)
    if a.no_second:
        d["second"] = None
        keep_drive_facts(d, "second")
    if a.example:
        got = learn_pattern(a.example)
        if not got:
            sys.exit("Could not find a date in that example.")
        n.update(got)
    if a.offered:
        n.update(OFFERED[a.offered - 1])
        n.pop("example", None)
    if a.folder_pattern:
        n["folder_pattern"] = a.folder_pattern
        n.pop("example", None)
    if a.date_format:
        n["date_format"] = a.date_format
    if a.file_names:
        n["file_names"] = a.file_names
        n["file_names_chosen"] = True
        n["files_since"] = FILES_SINCE
    save(sf)
    print(as_markdown(sf))


def _main():
    ending = None
    try:
        try:
            main()
        except SystemExit as e:
            ending = e
        sys.stdout.flush()
    except Unreadable as e:
        raise SystemExit("STOP: " + e.words)
    except record_file.Unreadable as e:
        raise SystemExit("STOP: " + CANT_READ)
    except NotSaved as e:
        full = own_disk_full()
        raise SystemExit("STOP: " + (full or OUR_WORDS["not_saved"]) + f"\n(for the Assistant, not to be read out: {_cause(e)})")
    except BrokenPipeError:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError, AttributeError):
            pass
        if ending is None:
            ending = SystemExit(0)
    except OSError as e:
        full = own_disk_full()
        raise SystemExit("STOP: " + (full or OUR_WORDS["trouble"]) + f"\n(for the Assistant, not to be read out: {type(e).__name__}: {e})")
    if ending is not None:
        raise ending


def _cause(e):
    c = e.__cause__ or e
    return f"{type(c).__name__}: {c}"


if __name__ == "__main__":
    _main()
