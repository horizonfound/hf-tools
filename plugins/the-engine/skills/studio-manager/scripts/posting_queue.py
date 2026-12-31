#!/usr/bin/env python3
"""The posts: what's ready, what's planned and how the grid will look. Also the pages' own server."""
import argparse
import base64
import contextlib
import errno
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand
import look
import fresh
import record_file
import this_computer
this_computer.utf8_output()
REEL_SCRIPTS = HERE.parent.parent / "assistant-make-a-reel" / "scripts"

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
PFILE = HOME / "posting.json"
THUMBS = HOME / "posting-thumbs"
PAGE = HOME / "posting.html"
FEED = HOME / "feed.json"
FEED_THUMBS = HOME / "feed"
FEED_MAX = 15
FEED_ORIGINS = ("https://www.instagram.com", "https://instagram.com")
FEED_PICTURE_HOSTS = (".cdninstagram.com", ".fbcdn.net")
FEED_TILE_MAX = 2_500_000
KINDS = ("reel", "carousel", "single")

def to_library(kit):
    if os.environ.get("STUDIO_VAULT_EVERY_FOR_TESTS"):
        return False
    try:
        import vault
        return vault.is_vault(kit)
    except Exception:
        return False

KIT_OWN_FILES = ("Post kit.html", "Reel.txt")
KIT_PIECE_FOLDERS = ("Singles", "Carousel", "Stories", "Covers")
LOW_WEEKS = 1.0
STALE_DAYS = 7
POSTED_DAYS = 30
THUMB_FOLDERS = {"posting-thumbs": 1, "feed": 1, "queue-thumbs": 2, "home-thumbs": 1}
PICTURE_SUFFIXES = (".jpg", ".jpeg", ".png")
_POSTING_LOCK = threading.Lock()
QUEUE_LOCK_WAIT = 30.0
_CAPCUT_LOCK = threading.Lock()
_CLICK_LOCK = threading.Lock()


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


class QueueBusy(OSError):
    pass


OUR_RECORD_WORDS = {
    "unread": "The posting queue can't be read right now, so nothing in it was changed. Everything else works as usual.",
    "prev": ("The newest save of the posting queue couldn't be read, so the one just before it is being used. "
             "Check the last thing you changed there."),
    "way_on": ("  The file is damaged and there is no earlier save beside it. With their yes, `posting_queue.py set-aside` "
               "keeps the damaged file aside and starts a new posting queue. Their post kits and everything they made stay as they are."),
    "aside": "Kept the damaged posting queue aside as {name}. A new one starts with the next post that is added.",
    "aside_not": "The posting queue isn't damaged, so nothing was set aside.",
}
_READ = {"bad": None}


def _read_queue():
    try:
        st = PFILE.stat()
        version = (st.st_mtime_ns, st.st_size)
    except OSError:
        version = None
    state_, p = record_file.look(PFILE, dict, 0.0 if version is not None and version == _READ["bad"] else 0.6)
    _READ["bad"] = version if record_file.cant_read(state_) else None
    if state_ in ("ok", "busy"):
        return p, state_
    before, was = record_file.look(record_file.prev_path(PFILE), dict, 0.0)
    if before == "ok":
        return was, "prev"
    return None, "none" if state_ == "missing" else "damaged"


def queue_trouble():
    how = _read_queue()[1]
    return OUR_RECORD_WORDS["prev"] if how == "prev" else OUR_RECORD_WORDS["unread"] if how in ("busy", "damaged") else ""


def load():
    p, how = _read_queue()
    if how == "busy":
        raise QueueBusy("posting.json would not open")
    if how == "damaged":
        sys.exit(f"STOP: {PFILE} could not be read. Nothing changed.")
    if p is None:
        return {"pieces": [], "interval": None, "reminded": {}}
    p.setdefault("pieces", [])
    p.setdefault("interval", None)
    p.setdefault("reminded", {})
    return p


def set_aside():
    with queue_lock():
        if _read_queue()[1] != "damaged":
            say(OUR_RECORD_WORDS["aside_not"])
            return 0
        got = record_file.set_aside(PFILE)
    if got is None:
        say("STOP: " + OUR_RECORD_WORDS["unread"])
        return 1
    say(OUR_RECORD_WORDS["aside"].format(name=got.name))
    return 0


@contextlib.contextmanager
def queue_lock():
    with _POSTING_LOCK:
        f = None
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            f = open(HOME / "posting.lock", "a", encoding="utf-8")
        except OSError:
            f = None
        end = time.time() + QUEUE_LOCK_WAIT
        while f is not None:
            try:
                got = this_computer.try_lock(f)
            except ImportError:
                got = None
            if got:
                break
            if got is None:
                f.close()
                f = None
                break
            if time.time() > end:
                f.close()
                raise QueueBusy("posting.lock was held too long")
            time.sleep(0.02)
        try:
            yield
        finally:
            if f is not None:
                try:
                    this_computer.unlock(f)
                finally:
                    f.close()


def write_whole(path, text):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def save(p):
    HOME.mkdir(parents=True, exist_ok=True)
    record_file.write_whole(PFILE, p, prev=True, indent=1, ensure_ascii=False)
    me = sys.modules.get(__name__) if _SERVING else next(
        (m for m in map(sys.modules.get, ("__main__", "posting_queue")) if getattr(m, "_SERVING", False)), None)
    if me is not None and not getattr(me._IN_ROUND, "on", False):
        me.remind_soon()


def today():
    o = os.environ.get("STUDIO_TODAY")
    return date.fromisoformat(o) if o else date.today()


def now():
    return datetime.now().isoformat(timespec="seconds")


def parse_interval(text):
    t = str(text).strip().lower()
    words = {"daily": 7, "every day": 7, "everyday": 7, "every other day": 3.5, "every second day": 3.5,
             "twice a week": 2, "two a week": 2, "2 a week": 2, "three a week": 3, "3 a week": 3,
             "once a week": 1, "weekly": 1, "one a week": 1, "four a week": 4, "4 a week": 4,
             "five a week": 5, "5 a week": 5, "every weekday": 5, "weekdays": 5,
             "every other week": 0.5, "twice a month": 0.5, "once a month": 0.25, "monthly": 0.25}
    for k, v in words.items():
        if k in t:
            return float(v)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x|times|posts?)?\s*(?:a|per|/)\s*week", t)
    if m:
        return float(m.group(1))
    m = re.search(r"every\s+(\d+)\s*days?", t)
    if m and int(m.group(1)) > 0:
        return 7.0 / int(m.group(1))
    try:
        v = float(t)
        return v if 0 < v <= 7 else None
    except ValueError:
        return None


def interval_words(per_week):
    if not per_week:
        return "no posting rhythm set"
    if per_week >= 7:
        return "every day"
    if per_week == 5:
        return "every weekday"
    if per_week == 3.5:
        return "every other day"
    if per_week == 1:
        return "once a week"
    if per_week == 0.5:
        return "every other week"
    if per_week < 1:
        return f"about {per_week * 4:.0f} a month"
    return f"{per_week:g} a week"


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def piece_name(p):
    return (f"{p['shoot_name']} {p['kind']}" + (f" {p['n']}" if p.get("n") else "")
            + (f" ({p['reel_name']})" if isinstance(p.get("reel_name"), str) and p.get("reel_name") else ""))


def thumb_file(pid, suffix=".jpg"):
    name = pid.replace(":", "_") if this_computer.WINDOWS else pid
    return THUMBS / f"{name}{suffix}"


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def kit_folder(x):
    was = x.get("kit") if isinstance(x, dict) else None
    if not isinstance(was, str) or not was:
        return ""
    return re.split(r"[\\/]", was.rstrip("\\/"))[-1]


def same_kit(x, kit_dir):
    if not isinstance(x, dict):
        return False
    name = kit_folder(x)
    if name:
        return _nfc(name) == _nfc(Path(kit_dir).name)
    return x.get("shoot_id") == "kit:" + slug(Path(kit_dir).name)


def kit_role(x):
    pid = str(x.get("id") or "") if isinstance(x, dict) else ""
    if not (pid.startswith("kit:") or kit_folder(x)):
        return ""
    if pid.endswith("-reel") or REEL_LATER.search(pid):
        return "reel"
    if pid.endswith("-carousel"):
        return "carousel"
    if re.search(r"-single-\d+$", pid):
        return "single"
    return ""


REEL_FIRST_ID = "v1"
REEL_LATER = re.compile(r"-reel-(v[1-9][0-9]{0,3})$")


def reel_version(x):
    m = REEL_LATER.search(str(x.get("id") or "")) if isinstance(x, dict) else None
    return m.group(1) if m else REEL_FIRST_ID


def kit_piece(p, kit_dir, role, n=None, version=None):
    want = version or REEL_FIRST_ID
    for x in p.get("pieces", []):
        if isinstance(x, dict) and kit_role(x) == role and same_kit(x, kit_dir) and (n is None or x.get("n") == n):
            if role == "reel" and reel_version(x) != want:
                continue
            return x
    return None


def kit_reel_pieces(p, kit_dir):
    out = {}
    for x in p.get("pieces", []):
        if isinstance(x, dict) and kit_role(x) == "reel" and same_kit(x, kit_dir):
            out.setdefault(reel_version(x), x)
    return out


def kit_reels(kit_dir, rec=None):
    try:
        import reel_page
        got = reel_page.reels_for_kit(Path(kit_dir), rec_kit=rec)
    except (Exception, SystemExit):
        return []
    return got if isinstance(got, list) and len(got) > 1 else []


def _reels_readable(kit_dir):
    try:
        import reel_page
        return reel_page.readable(Path(kit_dir)) is not False
    except (Exception, SystemExit):
        return True


def kit_sid(p, kit_dir):
    name = Path(kit_dir).name
    pieces = [x for x in p.get("pieces", []) if isinstance(x, dict)]
    for x in pieces:
        if kit_folder(x) and same_kit(x, kit_dir) and str(x.get("shoot_id") or "").startswith("kit:"):
            return x["shoot_id"]
    others = [x for x in pieces if kit_folder(x) and not same_kit(x, kit_dir)]

    def taken(sid):
        own = re.compile(re.escape(sid) + r"-(reel(-v\d+)?|carousel|single-\d+)$")
        return any(x.get("shoot_id") == sid or own.match(str(x.get("id") or "")) for x in others)
    base = "kit:" + slug(name)
    if not taken(base):
        return base
    mark = hashlib.sha1(_nfc(name).encode("utf-8")).hexdigest()
    for k in (8, 12, 16, 40):
        sid = "kit:" + (slug(name)[:30].strip("-") + "-" + mark[:k]).strip("-")
        if not taken(sid):
            return sid
    return sid


def cover_file(kit_dir, role, rel, rec=None):
    import arrange
    import kit as kit_mod
    if not isinstance(rel, str) or not 3 <= len(rel) <= 400:
        return None
    head, sep, name = rel.partition("/")
    if not sep or not name or "/" in name or "\\" in name or "\x00" in name or name.startswith(".") or name in (".", ".."):
        return None
    try:
        if role == "reel" and head == "Photos":
            if re.fullmatch(r"#[0-9]{1,6}", name):
                row = next((r for r in arrange.sheet_rows(kit_dir) if (isinstance(r.get("kit"), str) or isinstance(r.get("kp"), str))
                            and r["n"] == int(name[1:])), None)
            else:
                row = next((r for r in arrange.sheet_rows(kit_dir) if not isinstance(r.get("kit"), str) and not isinstance(r.get("kp"), str)
                            and _nfc(arrange.photo_name(r)) == _nfc(name)), None)
            if row is not None and isinstance(row.get("kp"), str):
                import home_base
                f = home_base.pointed_picture(kit_dir, rec if rec is not None else kit_mod.load_rec(kit_dir), row)
                return f if f is not None and f.is_file() and not f.is_symlink() else None
            f = arrange.photo_path(kit_dir, rec if rec is not None else kit_mod.load_rec(kit_dir), row) if row else None
        elif role == "carousel" and head == "Carousel":
            f = next((x for x in kit_mod.carousel_shown(kit_dir, rec)["files"] if _nfc(x.name) == _nfc(name)), None)
        else:
            return None
        if f is None or f.is_symlink() or not f.is_file():
            return None
        return f
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def cover_stands(kit_dir, role, rel, rec=None):
    if cover_file(kit_dir, role, rel, rec) is not None:
        return True
    import arrange
    import kit as kit_mod
    m = re.fullmatch(r"Photos/#([0-9]{1,6})", rel) if role == "reel" and isinstance(rel, str) else None
    if not m or not kit_mod.is_pointing(kit_dir, rec or None):
        return False
    rows = arrange.sheet_rows(kit_dir)
    return not rows or any(isinstance(r.get("kp"), str) and r["n"] == int(m.group(1)) for r in rows)


def reel_first_photo(kit_dir, rec, photos, reel=None):
    import arrange
    import kit as kit_mod
    points = kit_mod.is_pointing(kit_dir, rec or None)
    try:
        import home_base
        import reel_page
        photo = home_base.pointed_picture if points else arrange.photo_path
        rows = arrange.sheet_rows(kit_dir)
        by_n = {r["n"]: r for r in rows}
        for x in reel_page.order_for_kit_page(kit_dir, rows, rec, reel=reel):
            f = photo(kit_dir, rec, by_n[x["n"]]) if x.get("n") in by_n else None
            if f is not None:
                return f
    except (Exception, SystemExit):
        pass
    if points or reel not in (None, REEL_FIRST_ID):
        return photos[0] if photos else None
    try:
        pick = (rec.get("picks", {}).get("reel") or [None])[0]
        sheet_p = Path(kit_dir) / ".kit" / "sheet.json"
        if pick is not None and sheet_p.exists():
            by = {x["n"]: x["file"] for x in json.loads(sheet_p.read_text(encoding="utf-8"))["photos"]}
            if by.get(pick):
                return by[pick]
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return photos[0] if photos else None


def find(p, text, statuses=None):
    t = str(text).strip().lower()
    cands = [x for x in p["pieces"] if (statuses is None or x["status"] in statuses) and x["status"] != "skipped"]
    exact = [x for x in cands if piece_name(x).lower() == t or x["id"] == t]
    if exact:
        return exact[0]
    words = [w for w in re.split(r"[^a-z0-9]+", t) if w]
    kind = next((k for k in KINDS if k in words), None)
    rest = [w for w in words if w not in KINDS]
    hits = []
    for x in cands:
        name = x["shoot_name"].lower() + (" " + x["reel_name"].lower() if isinstance(x.get("reel_name"), str) else "")
        if (not rest or all(w in name for w in rest)) and (not kind or x["kind"] == kind):
            hits.append(x)
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"STOP: nothing in the posting queue matches \"{text}\".")
    names = ", ".join(piece_name(x) for x in hits)
    sys.exit(f"STOP: \"{text}\" could mean more than one: {names}. Say which.")


def meant_on_calendar(x, text, cmd):
    if x.get("status") not in ("red", "yellow") or str(text).strip().lower() == x["id"]:
        return ""
    role = kit_role(x)
    groups = {"reel": ("reel", "trend"), "carousel": ("carousel",)}.get(role)
    if not groups:
        return ""
    try:
        import ideas
        mine = {c["id"]: c for c in ideas.load_cal()["posts"]}
        if any(ideas._linked_piece({"pieces": [x]}, c) is x for c in mine.values()):
            return ""
        on = [y for y in ideas.calendar_state()["posts"] if y["id"] in mine and y["stage"] != "posted" and y["group"] in groups
              and _nfc(y["kit"]) == _nfc(kit_folder(x))]
    except (Exception, SystemExit):
        return ""
    if not on:
        return ""
    return (f"STOP: the {piece_name(x)} in the queue isn't the one on the calendar: " + ", ".join(f"{y['id']} {y['short']}: {y['title']} ({y['date']}, {y['words']})" for y in on)
            + ". " + ("For one of those: ideas.py posted <its id>." if cmd == "posted" else "One of those is ready by itself once it's made; its day: ideas.py move <its id> --to <YYYY-MM-DD>.")
            + f" The queue's own: posting_queue.py {cmd} \"{x['id']}\". Nothing changed.")


def reel_pieces_by_words(p, text):
    t = str(text).strip().lower()
    words = [w for w in re.split(r"[^a-z0-9]+", t) if w and w not in KINDS]
    hits = [x for x in p["pieces"] if isinstance(x, dict) and kit_role(x) == "reel" and x.get("status") != "skipped"
            and (x.get("id") == t or all(w in str(x.get("shoot_name") or "").lower() for w in words))]
    return hits, sorted({_nfc(kit_folder(x)) for x in hits})


def several_reels_kit(p, text):
    hits, names = reel_pieces_by_words(p, text)
    if len(names) != 1:
        return None
    kit = piece_kit(hits[0])
    return kit if kit is not None and kit_reels(kit) else None


def reel_piece_for(p, text, reel_words):
    hits, names = reel_pieces_by_words(p, text)
    if not names:
        sys.exit(f"STOP: no post kit's reel in the posting queue matches \"{text}\". Add the kit first (add --kit), then say which reel. Nothing changed.")
    if len(names) > 1:
        sys.exit(f"STOP: \"{text}\" could mean more than one shoot: {', '.join(names)}. Say which. Nothing changed.")
    kit = piece_kit(hits[0])
    if kit is None:
        sys.exit(f"STOP: I can't reach the post kit of \"{names[0]}\" right now (is its drive plugged in?). Nothing changed.")
    import reel_page
    vid, why = reel_page.which_reel(kit, reel_words)
    if vid is None:
        sys.exit(f"STOP: {why} Nothing changed.")
    info = reel_page.reels_for_kit(kit)
    r = next((y for y in info if y["id"] == vid), None)
    if r is None:
        sys.exit("STOP: that reel isn't there anymore. Nothing changed.")
    if not r["made"]:
        sys.exit(f"STOP: \"{r['name']}\" isn't made in CapCut yet, so it can't go in the queue. They make it on the reel page (Make my reel). Nothing changed.")
    add_for_kit(p, kit, reel=vid)
    x = kit_piece(p, kit, "reel", version=vid)
    if x is None:
        sys.exit("STOP: that reel's place in the queue couldn't be made. Nothing changed.")
    return x


def queue_shoot(text):
    import edit_queue
    q = edit_queue.load()
    t = str(text).strip().lower()
    byid = next((s for s in q["shoots"] if s["id"] == t), None)
    if byid:
        return byid
    return edit_queue.find(q, text, include_finished=True)


def add_for_shoot(p, shoot, kinds):
    made = []
    have = [HOME / t for t in (shoot.get("thumbs") or []) if (HOME / t).exists()]
    for n, kind in enumerate(kinds):
        if any(x["shoot_id"] == shoot["id"] and x["kind"] == kind for x in p["pieces"]):
            continue
        pid = f"{shoot['id']}-{kind}"
        thumb = None
        if have:
            src = have[n % len(have)]
            THUMBS.mkdir(parents=True, exist_ok=True)
            dst = thumb_file(pid, src.suffix.lower())
            shutil.copyfile(src, dst)
            thumb = dst.relative_to(HOME).as_posix()
        p["pieces"].append({"id": pid, "shoot_id": shoot["id"], "shoot_name": shoot["name"], "shot": shoot.get("shot"),
                            "kind": kind, "status": "red", "thumb": thumb, "added": now()})
        made.append(pid)
    return made


def carousel_kind(shown):
    return "single" if shown.get("kind") == "laid-out" and len(shown.get("files") or []) == 1 else "carousel"


def add_for_kit(p, kit_dir, reel=None):
    import kit as kit_mod
    kit_dir = Path(kit_dir)
    rec = kit_mod.load_rec(kit_dir)
    name = kit_mod.posts.shown_name(rec, kit_dir.name)
    sid = kit_sid(p, kit_dir)
    THUMBS.mkdir(parents=True, exist_ok=True)
    if kit_mod.is_pointing(kit_dir, rec or None):
        import home_base
        photos = home_base.pointed_pictures(kit_dir, rec, 2)
    else:
        photos = kit_mod.photo_list(kit_dir, rec)

    def thumb_of(src, pid):
        if not src or not Path(src).exists():
            return None
        dst = thumb_file(pid)
        if not kit_mod.fit(Path(src), dst, (360, 450)):
            return None
        return dst.relative_to(HOME).as_posix()

    def upsert(pid, kind, status, thumb_src, where=None, n=None):
        x = next((y for y in p["pieces"] if y["id"] == pid and same_kit(y, kit_dir)), None)
        if x is None:
            x = {"id": pid, "shoot_id": sid, "shoot_name": name, "shot": rec.get("date"), "kind": kind, "status": "red", "added": now(), "kit": str(kit_dir)}
            if n is not None:
                x["n"] = n
            p["pieces"].append(x)
        x["kit"] = str(kit_dir)
        x["kind"] = kind
        picked = x.get("cover") and x.get("thumb") and cover_stands(kit_dir, kit_role(x), x["cover"], rec)
        if not picked:
            x.pop("cover", None)
            x["thumb"] = thumb_of(thumb_src, pid) or x.get("thumb")
        if x["status"] in ("red", "yellow") and status != x["status"]:
            set_status(p, x, status, by="kit", where=where)
        return x

    out = []
    several = kit_reels(kit_dir, rec)
    if not _reels_readable(kit_dir):
        out.extend(y for y in p["pieces"] if y.get("kind") == "reel" and same_kit(y, kit_dir))
    elif several:
        have = kit_reel_pieces(p, kit_dir)
        first = next((r for r in several if r["id"] == REEL_FIRST_ID), several[0])
        base_id = have[REEL_FIRST_ID]["id"] if REEL_FIRST_ID in have else f"{sid}-reel"
        for r in several:
            is_first = r is first
            if not ((is_first and rec.get("singles") is not True) or r["id"] in have or r["id"] == reel):
                continue
            x = upsert(base_id if is_first else f"{base_id}-{r['id']}", "reel", "yellow" if r["made"] else "red",
                       reel_first_photo(kit_dir, rec, photos, reel=r["id"]), where=r["project"])
            x["version"], x["reel_name"] = r["id"], r["name"]
            out.append(x)
    else:
        made = rec.get("reel")
        out.append(upsert(f"{sid}-reel", "reel", "yellow" if made else "red", reel_first_photo(kit_dir, rec, photos),
                          where=made["project"] if made else None))
    shown = kit_mod.carousel_shown(kit_dir, rec)
    slides = shown["files"]
    no_carousel = (kit_mod.is_single(rec) and not slides and not photos
                   and not any(y["id"] == f"{sid}-carousel" and same_kit(y, kit_dir) for y in p["pieces"]))
    if rec.get("singles") is True:
        no_carousel = True
    if not no_carousel:
        out.append(upsert(f"{sid}-carousel", carousel_kind(shown), "yellow" if slides else "red", slides[0] if slides else (photos[1] if len(photos) > 1 else None),
                          where="the Carousel folder" if slides else None))
    singles = sorted(f for f in (kit_dir / "Singles").glob("*.jpg") if not f.name.startswith(".")) if (kit_dir / "Singles").is_dir() else []
    for i, f in enumerate(singles, 1):
        out.append(upsert(f"{sid}-single-{i}", "single", "yellow", f, where="the Singles folder", n=i))
    return out


def refresh_kit_carousel(kit_dir):
    import kit as kit_mod
    kit_dir = Path(kit_dir)
    was = kit_piece(load(), kit_dir, "carousel")
    if was is None:
        return False
    pid = was["id"]
    shown = kit_mod.carousel_shown(kit_dir)
    slides = shown["files"]
    cover = was.get("cover")
    keep = bool(cover) and cover_file(kit_dir, "carousel", cover) is not None
    thumb = None
    if slides and not keep:
        THUMBS.mkdir(parents=True, exist_ok=True)
        dst = thumb_file(pid)
        if kit_mod.fit(slides[0], dst, (360, 450)):
            thumb = dst.relative_to(HOME).as_posix()
    with queue_lock():
        p = load()
        x = next((y for y in p["pieces"] if y.get("id") == pid and same_kit(y, kit_dir)), None)
        if x is None:
            return False
        if not (keep and x.get("cover") == cover):
            if x.get("cover") == cover:
                x.pop("cover", None)
            if x.get("cover") is None:
                x["thumb"] = thumb or x.get("thumb")
        x["kind"] = carousel_kind(shown)
        status = "yellow" if slides else "red"
        if x["status"] in ("red", "yellow") and status != x["status"]:
            set_status(p, x, status, by="kit", where="the Carousel folder" if slides else None)
        save(p)
        write_page(p)
    return True


def greens(p):
    return sorted((x for x in p["pieces"] if x["status"] == "green"), key=lambda x: x.get("slot", 10 ** 6))


def renumber(p):
    for i, x in enumerate(greens(p), 1):
        x["slot"] = i


def schedule(p, reflow=False):
    per_week = p.get("interval")
    g = greens(p)
    def by_cal(x):
        return x.get("date_by") == "calendar" and bool(x.get("date"))
    if not per_week or not g:
        for x in g:
            if not by_cal(x):
                x.pop("date", None)
        return
    gap = 7.0 / per_week
    last_posted = max((x["posted_at"][:10] for x in p["pieces"] if x["status"] == "posted"
                       and isinstance(x.get("posted_at"), str) and re.match(r"\d{4}-\d\d-\d\d", x["posted_at"])), default=None)
    start = today() + timedelta(days=1)
    if last_posted:
        start = max(start, date.fromisoformat(last_posted) + timedelta(days=max(1, round(gap))))
    if reflow:
        for x in g:
            if not by_cal(x):
                x.pop("date", None)
    anchor, k = start, 0
    dated = [x for x in g if x.get("date") and not by_cal(x)]
    if dated:
        anchor = max(date.fromisoformat(x["date"]) for x in dated)
        k = 1
    held = {x["date"] for x in g if by_cal(x)}
    last = None
    for x in g:
        if x.get("date"):
            continue
        d = anchor + timedelta(days=round(k * gap))
        if held:
            if last is not None and d <= last:
                d = last + timedelta(days=1)
            while d.isoformat() in held:
                d += timedelta(days=1)
        x["date"] = d.isoformat()
        last = d
        k += 1
    if held:
        slots_by_date(p)


def slots_by_date(p):
    for i, x in enumerate(sorted(greens(p), key=lambda x: (x.get("date") or "9999", x.get("slot", 10 ** 6))), 1):
        x["slot"] = i


def follow_calendar(p, only=None):
    try:
        import ideas
        if only is None:
            ideas.follow_queue(p)
        else:
            ideas.follow_queue(p, only=only)
    except (Exception, SystemExit):
        pass


class QueueLockAgain:

    def __init__(self):
        self._held = threading.local()

    def __enter__(self):
        cm = queue_lock()
        cm.__enter__()
        self._held.cm = cm
        return self

    def __exit__(self, *exc):
        cm, self._held.cm = self._held.cm, None
        return cm.__exit__(*exc)


QUEUE_LOCK = QueueLockAgain()


def moved_ids(before, after, hint=None):
    after = [i for i in after if i in before]
    if after == [i for i in before if i in after]:
        return []
    if hint in after and [i for i in before if i != hint] == [i for i in after if i != hint]:
        return [hint]
    pos = {i: k for k, i in enumerate(before)}
    seq = [pos[i] for i in after]
    best = [1] * len(seq)
    back = [-1] * len(seq)
    for k in range(len(seq)):
        for j in range(k):
            if seq[j] < seq[k] and best[j] + 1 > best[k]:
                best[k], back[k] = best[j] + 1, j
    k = max(range(len(seq)), key=lambda t: (best[t], -t)) if seq else -1
    kept = set()
    while k >= 0:
        kept.add(after[k])
        k = back[k]
    return [i for i in after if i not in kept]


def place_moved(p, moved):
    want = set(moved)
    g = greens(p)
    for x in g:
        if x["id"] in want:
            x.pop("date_by", None)
    per_week = p.get("interval")
    if not per_week:
        for x in g:
            if x["id"] in want:
                x.pop("date", None)
        return
    gap = timedelta(days=max(1, round(7.0 / per_week)))
    tomorrow = today() + timedelta(days=1)
    last_posted = max((x["posted_at"][:10] for x in p["pieces"] if x["status"] == "posted"
                       and isinstance(x.get("posted_at"), str) and re.match(r"\d{4}-\d\d-\d\d", x["posted_at"])), default=None)
    start = tomorrow
    if last_posted:
        start = max(start, date.fromisoformat(last_posted) + gap)

    def day(x):
        try:
            return date.fromisoformat(x["date"]) if isinstance(x.get("date"), str) else None
        except ValueError:
            return None

    waiting = set(want)
    for k, m in enumerate(g):
        if m["id"] not in want:
            continue
        waiting.discard(m["id"])
        others = [x for x in g if x is not m and x["id"] not in waiting]
        taken = {day(x) for x in others if day(x)}
        a = next((day(x) for x in reversed(g[:k]) if x["id"] not in waiting and day(x)), None)
        b = next((day(x) for x in g[k + 1:] if x["id"] not in waiting and day(x)), None)
        lo = max(tomorrow, a) if a else tomorrow
        hi = b if b and b >= lo else None
        old = day(m)
        if old and old >= lo and (hi is None or old <= hi) and old not in taken:
            m["date"] = old.isoformat()
            continue
        d = max(a + gap if a else start, lo)
        while d in taken:
            d += timedelta(days=1)
        if hi is not None and d > hi:
            room = [lo + timedelta(days=t) for t in range((hi - lo).days + 1)]
            room = [t for t in room if t not in taken]
            if room:
                mid = lo + (hi - lo) / 2
                d = min(room, key=lambda t: (abs((t - mid).total_seconds()), t))
            else:
                d = hi
        m["date"] = d.isoformat()
    slots_by_date(p)


def hinted_line(line, page_ids, hint):
    rest = [i for i in line if i != hint]
    k = page_ids.index(hint)
    prev = next((i for i in reversed(page_ids[:k]) if i in rest), None)
    if prev is not None:
        at = rest.index(prev) + 1
    else:
        nxt = next((i for i in page_ids[k + 1:] if i in rest), None)
        if nxt is None:
            return list(line)
        at = rest.index(nxt)
    return rest[:at] + [hint] + rest[at:]


def reorder(p, new_ids, hint=None):
    before = [x["id"] for x in greens(p)]
    snap = [(x, dict(x)) for x in greens(p)]
    g = {x["id"]: x for x in greens(p)}
    if hint in g and hint in new_ids:
        new_ids = hinted_line(before, new_ids, hint)
    for i, pid in enumerate([i for i in new_ids if i in g], 1):
        g[pid]["slot"] = i
    renumber(p)
    after = [x["id"] for x in greens(p)]
    moved = moved_ids(before, after, hint)
    if not moved:
        for x, was in snap:
            x.clear()
            x.update(was)
        return []
    place_moved(p, moved)
    return moved


def tank(p):
    n = len(greens(p)) + cal_ready(p)
    per_week = p.get("interval")
    if not per_week:
        return None, n
    return n / per_week, n


def cal_ready(p):
    try:
        import ideas
        return ideas.ready_posts(p)
    except (Exception, SystemExit):
        return 0


def cal_away():
    try:
        import ideas
        n = ideas.away_count()
        return ideas.away_words(n) if n else ""
    except (Exception, SystemExit):
        return ""


def tank_words(p, have=None):
    weeks, n = have or tank(p)
    if n == 0 and cal_away():
        return cal_away()
    if n == 0:
        return "Nothing ready to post yet."
    if weeks is None:
        return f"{n} piece{'s' if n != 1 else ''} ready to post. Tell me how often you like to post and I'll turn that into weeks."
    if weeks < 1:
        days = round(weeks * 7)
        return f"{n} piece{'s' if n != 1 else ''} ready: about {days} day{'s' if days != 1 else ''} of posts at {interval_words(per_week := p['interval'])}."
    w = round(weeks, 1)
    w = int(w) if w == int(w) else w
    return f"{n} piece{'s' if n != 1 else ''} ready: about {w} week{'s' if w != 1 else ''} of posts at {interval_words(p['interval'])}."


def nice_day(iso):
    d = date.fromisoformat(iso)
    return d.strftime("%a %b ") + str(d.day)


def reminders(p, mark=False):
    lines = []
    t = today().isoformat()
    rem = p.setdefault("reminded", {})
    for x in greens(p):
        d = x.get("date")
        if not d:
            continue
        key = f"due:{x['id']}:{d}"
        if d == t and rem.get(key) != t:
            lines.append(f"Today's post: the {piece_name(x)}.")
            if mark:
                rem[key] = t
        elif d < t and rem.get(f"late:{x['id']}") != t:
            lines.append(f"The {piece_name(x)} was down for {nice_day(d)} and hasn't gone out. Post it, or drag it later on the page.")
            if mark:
                rem[f"late:{x['id']}"] = t
    weeks, n = tank(p)
    if weeks is not None and weeks <= LOW_WEEKS and rem.get("low") != t and p.get("pieces") and not cal_away():
        if n == 0:
            lines.append("Nothing ready to post. Time to get something in the pipeline.")
        else:
            lines.append(f"You've got about a week of posts left ({n} ready). Time to get something in the pipeline.")
        if mark:
            rem["low"] = t
    for x in p["pieces"]:
        if x["status"] == "yellow" and x.get("made_at"):
            days = (today() - date.fromisoformat(x["made_at"][:10])).days
            if days >= STALE_DAYS and rem.get(f"stale:{x['id']}") != t:
                where = " in CapCut" if x["kind"] == "reel" else ""
                lines.append(f"The {piece_name(x)} has been sitting{where} for {days} days. Finish it up and tell me it's ready.")
                if mark:
                    rem[f"stale:{x['id']}"] = t
    return lines


def load_feed():
    if FEED.exists():
        try:
            f = json.loads(FEED.read_text(encoding="utf-8"))
            f.setdefault("posts", [])
            return f
        except ValueError:
            pass
    return {"handle": None, "read_at": None, "posts": []}


HANDLE = re.compile(r"[A-Za-z0-9._]{1,30}")


def save_handle(name):
    name = name.strip().lstrip("@") if isinstance(name, str) else ""
    if not HANDLE.fullmatch(name):
        raise ValueError("not an Instagram name")
    if FEED.exists():
        try:
            f = json.loads(FEED.read_text(encoding="utf-8"))
        except ValueError:
            f = None
        if not isinstance(f, dict):
            raise OSError("the grid's record can't be read")
    f = load_feed()
    was = f.get("handle")
    if was and was.lower() != name.lower() and (f.get("posts") or f.get("read_at")):
        record_file.write_whole(FEED.with_name("feed.prev.json"), f, ensure_ascii=False)
        f = {"read_at": None, "posts": []}
    f["handle"] = name
    save_feed(f)


def save_feed(f):
    write_whole(FEED, json.dumps(f, indent=1, ensure_ascii=False))


def post_id(href):
    m = re.search(r"/(?:p|reel|tv)/([A-Za-z0-9_-]+)", str(href))
    return m.group(1) if m else re.sub(r"[^A-Za-z0-9_-]", "", str(href))[-24:]


def curl_program():
    if this_computer.WINDOWS:
        system32 = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "curl.exe"
        return str(system32) if system32.is_file() else "curl.exe"
    return "curl"


def fetch_tile(src):
    u = urlsplit(str(src))
    if u.scheme != "https" or not u.hostname or not u.hostname.endswith(FEED_PICTURE_HOSTS):
        raise ValueError("not an Instagram picture address")
    quiet = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}
    r = this_computer.run_curl([curl_program(), "-sS", "--fail", "--max-time", "25", "--max-filesize", str(FEED_TILE_MAX),
                                "-A", "The Assistant by Horizon Found", "-o", "-", src], capture_output=True, **quiet)
    if r.returncode != 0:
        raise ValueError(f"curl {r.returncode}: {r.stderr.decode('utf-8', errors='replace')[:120]}")
    raw = r.stdout
    if not raw.startswith(b"\xff\xd8") or len(raw) > FEED_TILE_MAX:
        raise ValueError("not a jpeg")
    return raw


def tile_bytes(t, why=None):
    if t.get("src"):
        try:
            return fetch_tile(t["src"])
        except OSError as e:
            if why is not None:
                why.append(f"curl couldn't be started ({e.strerror or e.__class__.__name__})")
        except ValueError as e:
            if why is not None:
                why.append(" ".join(str(e).split()))
    data = str(t.get("data", ""))
    if data.startswith("data:image/jpeg;base64,"):
        try:
            raw = base64.b64decode(data.split(",", 1)[1], validate=True)
        except ValueError:
            return None
        if raw.startswith(b"\xff\xd8") and len(raw) <= 400_000:
            return raw
    return None


FEED_PROFILE = "_profile.jpg"


def import_feed(tiles, handle=None, avatar=None):
    if not isinstance(tiles, list) or not tiles:
        raise ValueError("no tiles")
    FEED_THUMBS.mkdir(parents=True, exist_ok=True)
    posts, seen, why = [], set(), []
    for t in tiles[:FEED_MAX]:
        if not isinstance(t, dict):
            continue
        pid = post_id(t.get("href", ""))
        if not pid or pid in seen:
            continue
        if this_computer.WINDOWS and this_computer.unreserved(pid) != pid:
            continue
        raw = tile_bytes(t, why)
        if raw is None:
            continue
        (FEED_THUMBS / f"{pid}.jpg").write_bytes(raw)
        seen.add(pid)
        kind = "reel" if t.get("reel") else "carousel" if t.get("carousel") else "photo"
        posts.append({"id": pid, "kind": kind, "pinned": bool(t.get("pinned")), "w": t.get("w"), "h": t.get("h"),
                      "thumb": f"feed/{pid}.jpg"})
    if not posts:
        raise ValueError("no usable tiles" + (f"; the first picture couldn't be fetched: {why[0]}" if why else ""))
    old = load_feed()
    for p_ in FEED_THUMBS.glob("*.jpg"):
        if p_.stem not in seen and not p_.name.startswith("_"):
            keep = FEED_THUMBS / "older"
            keep.mkdir(exist_ok=True)
            this_computer.replace(p_, keep / p_.name)
    f = {"handle": (handle or old.get("handle") or "").lstrip("@") or None, "read_at": now(), "posts": posts}
    f["profile"] = None
    if isinstance(avatar, str) and avatar:
        try:
            raw = fetch_tile(avatar)
            name = "_profile-" + hashlib.sha1(raw).hexdigest()[:10] + ".jpg"
            (FEED_THUMBS / name).write_bytes(raw)
            f["profile"] = f"feed/{name}"
        except (OSError, ValueError) as e:
            say(f"(your profile photo couldn't be fetched: {' '.join(str(e).split())[:120]})")
    save_feed(f)
    return f


def grab_script(port=None, handle=None):
    return r"""await (async () => {
  for (let i = 0; i < 4; i++) { window.scrollBy(0, 1600); await new Promise(r => setTimeout(r, 1200)); }
  window.scrollTo(0, 0); await new Promise(r => setTimeout(r, 600));
  const handle = (location.pathname.split('/').filter(Boolean)[0] || '').toLowerCase();
  const links = [...document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]')].filter(a => a.querySelector('img')).slice(0, %d);
  const best = img => {
    const c = (img.getAttribute('srcset') || '').split(',').map(x => x.trim().split(/\s+/)).filter(x => x[0])
      .map(x => ({u: x[0], w: parseInt(x[1]) || 0})).sort((a, b) => b.w - a.w);
    return c.length ? c[0].u : (img.currentSrc || img.src);
  };
  const av = document.querySelector('header img[alt*="profile picture" i]') || document.querySelector('header img');
  const avatar = av ? best(av) : null;
  const tiles = links.map(a => {
    const img = a.querySelector('img');
    const href = a.getAttribute('href').split('?')[0];
    return {href, src: best(img), reel: href.includes('/reel/'),
      carousel: !!a.querySelector('svg[aria-label="Carousel"]'), pinned: !!a.querySelector('svg[aria-label="Pinned post icon"]')};
  });
  return JSON.stringify({handle, avatar, tiles});
})()""" % FEED_MAX


def feed_words(f):
    if not f["posts"]:
        return "I haven't read your Instagram grid yet." + (f" Your handle is @{f['handle']}." if f.get("handle") else "")
    when = f.get("read_at", "")[:10]
    try:
        when = nice_day(when)
    except ValueError:
        pass
    pinned = sum(1 for x in f["posts"] if x.get("pinned"))
    return (f"Your grid, read {when}: the last {len(f['posts'])} posts" + (f" on @{f['handle']}" if f.get("handle") else "")
            + (f", {pinned} pinned" if pinned else "") + ".")


PANEL_KINDS = ("reel", "carousel")
POST_CAP = 65536
COVER_BOX = (360, 450)


def panel_role(x):
    role = kit_role(x)
    if role in PANEL_KINDS:
        return role
    if not role and not kit_folder(x) and x.get("kind") in PANEL_KINDS:
        return x["kind"]
    return ""


def piece_kit(x):
    import arrange
    name = kit_folder(x)
    return arrange.kit_by_name(name) if name and kit_role(x) else None


def panel_choices(x, kit):
    import arrange
    import kit as kit_mod
    kq = quote(kit.name, safe="")
    rec = kit_mod.load_rec(kit)
    if not isinstance(rec, dict):
        rec = {}
    if panel_role(x) == "carousel":
        files = kit_mod.carousel_shown(kit, rec)["files"]
        return [{"src": "/content/%s/Carousel/%s" % (kq, quote(f.name, safe="")), "rel": "Carousel/" + f.name, "first": i == 0}
                for i, f in enumerate(files)], False
    import reel_page
    rows = arrange.sheet_rows(kit)
    if not rows:
        return [], False
    try:
        order = [o["n"] for o in reel_page.order_for_kit_page(kit, rows, rec, reel=reel_version(x))]
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        order = []
    by_n = {r["n"]: r for r in rows}
    order = [n for i, n in enumerate(order) if n in by_n and n not in order[:i]]
    inside = set(order)
    shown = [by_n[n] for n in order] + [r for r in rows if r["n"] not in inside]
    photos, _ = arrange.page_photos(kit, rec, shown)
    out, need = [], False
    for row, ph in zip(shown, photos):
        if ph["missing"] and not ph["have"]:
            continue
        need = need or not ph["have"]
        out.append({"src": "/kit-photo?kit=%s&n=%d&size=s&v=%s" % (kq, ph["n"], quote(ph["v"] or "", safe="")),
                    "rel": "Photos/" + ("#%d" % row["n"] if isinstance(row.get("kit"), str) or isinstance(row.get("kp"), str) else arrange.photo_name(row)),
                    "in_reel": row["n"] in inside})
    return out, need


def panel_words(x, kit):
    import reminders as posting_reminders
    import words as words_mod
    which = posting_reminders.words_piece(x)
    if not which:
        return None
    reel = reel_version(x) if which == "reel" and kit_role(x) == "reel" else None
    try:
        w = words_mod.read_of(words_mod.load(kit), which, reel)
    except words_mod.Stop:
        w = {}
    def text(v):
        return v.strip() if isinstance(v, str) else ""
    return {"piece": which, "reel": reel, "caption": text(w.get("caption")) or text(w.get("own")),
            "hook": posting_reminders.picked_hook(w) if x.get("kind") == "reel" else ""}


def panel_for(pid):
    import arrange
    p = load()
    x = next((y for y in p.get("pieces", []) if isinstance(y, dict) and y.get("id") == pid), None)
    if x is None or x.get("status") != "green" or not panel_role(x):
        return None
    out = {"ok": True, "id": pid, "choices": [], "cover": None, "words": None, "reach": False}
    kit = piece_kit(x)
    if kit is None:
        return out
    out["reach"] = True
    try:
        out["choices"], need = panel_choices(x, kit)
        if need and not arrange.cant_make(kit, arrange.sheet_rows(kit)):
            arrange.start_previews(kit)
    except (Exception, SystemExit) as e:
        say(f"posting panel: the photos of {kit.name!r} couldn't be listed ({e.__class__.__name__}: {str(e)[:160]})")
        out["choices"] = []
    rels = [c["rel"] for c in out["choices"]]
    cover = x.get("cover") if isinstance(x.get("cover"), str) else None
    out["cover"] = next((r for r in rels if cover and _nfc(r) == _nfc(cover)), rels[0] if rels else None)
    return out


def cover_tile(pid, rel):
    import kit as kit_mod
    p = load()
    x = next((y for y in p.get("pieces", []) if isinstance(y, dict) and y.get("id") == pid), None)
    if x is None:
        raise ValueError("no such post")
    if x.get("status") != "green":
        raise ValueError("not an upcoming post")
    role = kit_role(x)
    kit = piece_kit(x) if role in PANEL_KINDS else None
    if kit is None:
        raise ValueError("this post's kit can't be found")
    f = cover_file(kit, role, rel)
    if f is None:
        raise ValueError("not a photo in this post's kit")
    st = f.stat()
    mark = hashlib.sha1(f"{_nfc(rel)}|{st.st_size}|{st.st_mtime_ns}".encode("utf-8")).hexdigest()[:10]
    THUMBS.mkdir(parents=True, exist_ok=True)
    dst = thumb_file(f"{pid}-{mark}")
    if not dst.is_file() and not kit_mod.fit(f, dst, COVER_BOX):
        raise ValueError("the tile couldn't be made")
    return dst.relative_to(HOME).as_posix()


_SERVING = False
_IN_ROUND = threading.local()
_REMIND = {"lock": threading.Lock(), "running": False, "again": False, "closed": False}
_CALS = {"lock": threading.Lock(), "names": None, "at": 0.0}
REMIND_WAIT = 170
REMIND_ACTS = ("remind", "remind-calendar", "remind-sync", "remind-open")


def remind_backend():
    import reminders as posting_reminders
    try:
        return posting_reminders.default_backend()
    except Exception:
        return None


def remind_last():
    try:
        d = json.loads((HOME / "reminders" / "last.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _remind_log(detail):
    try:
        (HOME / "logs").mkdir(parents=True, exist_ok=True)
        with open(HOME / "logs" / "reminders.log", "a", encoding="utf-8") as f:
            f.write(f"{now()} stopped: {str(detail)[:400]}\n")
    except Exception:
        pass


def _remind_keep(res):
    if res.get("detail") and res.get("detail") != res.get("problem"):
        _remind_log(res["detail"])
    try:
        was = remind_last()
        new = {"at": now(), "problem": res.get("problem") or None, "did": [str(x) for x in (res.get("did") or [])][:20]}
        if new["problem"] != (was.get("problem") or None) or new["did"]:
            (HOME / "reminders").mkdir(parents=True, exist_ok=True)
            write_whole(HOME / "reminders" / "last.json", json.dumps(new, indent=1, ensure_ascii=False))
    except Exception:
        pass


CAL_REMIND = "cal:"


class CalAndQueueLock:

    def __init__(self):
        self._held = threading.local()

    def __enter__(self):
        import arrange
        import ideas
        a = arrange.locked(ideas.home_lock())
        a.__enter__()
        try:
            q = queue_lock()
            q.__enter__()
        except BaseException:
            a.__exit__(*sys.exc_info())
            raise
        self._held.cms = (a, q)
        return self

    def __exit__(self, *exc):
        a, q = self._held.cms
        self._held.cms = None
        try:
            q.__exit__(*exc)
        finally:
            a.__exit__(*exc)
        return False


CAL_AND_QUEUE_LOCK = CalAndQueueLock()


def _cal_remind_pieces(p):
    import ideas
    try:
        cal = ideas.load_cal()
    except ideas.Unreadable:
        raise
    except (Exception, SystemExit):
        return []
    out = []
    off = [c for c in cal.get("off") or [] if isinstance(c, dict) and isinstance(c.get("id"), str)]
    for c in cal["posts"] + off:
        if not (c.get("remind_on") or c.get("event_uid")):
            continue
        try:
            kit = ideas.kit_dir_of(c)
            if kit is not None and c.get("idea"):
                ideas.load_ideas(kit)
            x = ideas._linked_piece(p, c) if kit is not None else None
            kind = ideas._kind_word(c, kit)
            name = ideas.shown(kit) if kit is not None else ""
        except (Exception, SystemExit):
            x, kind, name, kit = None, "post", "", None
        st = (x or {}).get("status")
        on = bool(c.get("remind_on")) and not (st == "green" and x.get("remind_on") and x.get("date")) and not c.get("off_at")
        y = {"id": CAL_REMIND + c["id"], "shoot_name": name, "kind": kind,
             "status": "posted" if (c.get("posted_at") or st == "posted") and not c.get("off_at") else "green",
             "date": c.get("date"), "remind_on": on, "remind_time": c.get("remind_time")}
        if kit is None and on:
            y["away"] = True
            y["shoot_name"] = re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", re.split(r"[\\/]", str(c.get("kit") or "").rstrip("\\/"))[-1])
        if kit is not None:
            y["kit"] = str(kit)
        for k in ("event_uid", "event_sig", "event_cal"):
            if c.get(k):
                y[k] = c[k]
        out.append(y)
    return out


def _remind_load():
    p = load()
    p["pieces"] = [x for x in p.get("pieces") or [] if not str((x or {}).get("id", "")).startswith(CAL_REMIND)] + _cal_remind_pieces(p)
    return p


def _remind_save(p):
    mine = [x for x in p.get("pieces") or [] if str((x or {}).get("id", "")).startswith(CAL_REMIND)]
    p["pieces"] = [x for x in p.get("pieces") or [] if not str((x or {}).get("id", "")).startswith(CAL_REMIND)]
    save(p)
    if not mine:
        return
    import ideas
    cal = ideas.load_cal()
    by = {x["id"][len(CAL_REMIND):]: x for x in mine}
    changed = False
    for c in cal["posts"] + [c for c in cal.get("off") or [] if isinstance(c, dict)]:
        y = by.get(c.get("id"))
        if y is None:
            continue
        for k in ("event_uid", "event_sig", "event_cal"):
            if y.get(k) is None and k in c:
                del c[k]
                changed = True
            elif y.get(k) is not None and c.get(k) != y[k]:
                c[k] = y[k]
                changed = True
    if changed:
        ideas._write(ideas.HOME / ideas.CALENDAR, dict(cal, v=1))


def remind_once(wait=0):
    import reminders as posting_reminders
    end = time.time() + wait
    while True:
        _IN_ROUND.on = True
        try:
            res = posting_reminders.run(_remind_load, _remind_save, CAL_AND_QUEUE_LOCK)
        except BaseException as e:
            res = {"changed": False, "changes": {}, "did": [], "problem": posting_reminders.STOPPED_HERE,
                   "detail": f"{e.__class__.__name__}: {str(e)[:160]}", "note": None, "to_open": []}
        finally:
            _IN_ROUND.on = False
        if not res.get("busy") or time.time() >= end:
            break
        time.sleep(0.5)
    if not res.get("busy"):
        _remind_keep(res)
    return res


def _remind_rounds():
    while True:
        try:
            remind_once(wait=REMIND_WAIT)
        except BaseException as e:
            say(f"reminders: a round stopped ({e.__class__.__name__}: {str(e)[:160]})")
        with _REMIND["lock"]:
            if _REMIND["again"]:
                _REMIND["again"] = False
                continue
            _REMIND["running"] = False
            return


def remind_soon():
    with _REMIND["lock"]:
        if _REMIND["closed"] or fresh._restarting.is_set():
            return
        if _REMIND["running"]:
            _REMIND["again"] = True
            return
        _REMIND["running"] = True
    try:
        threading.Thread(target=_remind_rounds, name="reminders", daemon=True).start()
    except RuntimeError:
        with _REMIND["lock"]:
            _REMIND["running"] = False


def _start_over(handler):
    with _REMIND["lock"]:
        if _REMIND["running"]:
            return False
        _REMIND["closed"] = True
    try:
        if fresh.restart(handler):
            return True
    except BaseException:
        with _REMIND["lock"]:
            _REMIND["closed"] = False
        raise
    with _REMIND["lock"]:
        _REMIND["closed"] = False
    return False


def remind_state():
    out = {"way": None, "busy": bool(_REMIND["running"]), "problem": None}
    try:
        backend = remind_backend()
        if backend is None:
            return out
        out["problem"] = remind_last().get("problem") or None
        if getattr(backend, "needs_calendar", True):
            out["way"] = "calendar"
            return out
        out["way"] = "file"
        out["waiting"] = {str(w.get("id")): ("off" if w.get("cancel") else "again" if w.get("again") else "new") for w in backend.waiting()}
        out["handed"] = sorted(str(i) for i in backend.handed())
    except Exception as e:
        say(f"reminders: couldn't read where things stand ({e.__class__.__name__}: {str(e)[:120]})")
    return out


class _Known:
    def __init__(self, names):
        self.names = list(names)

    def calendars(self):
        return self.names


def calendar_names(fresh_within=0.0):
    import reminders as posting_reminders
    backend = remind_backend()
    if backend is None or not getattr(backend, "needs_calendar", True):
        return []
    with _CALS["lock"]:
        if _CALS["names"] is not None and time.time() - _CALS["at"] <= fresh_within:
            return list(_CALS["names"])
        names = posting_reminders.calendars(backend)
        _CALS["names"], _CALS["at"] = list(names), time.time()
        return list(names)


def _ask_server_to_sync():
    try:
        import urllib.request
        base = (HOME / "posting-url.txt").read_text(encoding="utf-8").strip().rsplit("/", 1)[0]
        if not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", base):
            return False
        req = urllib.request.Request(base + "/posting", data=json.dumps({"action": "remind-sync"}).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with this_computer.open_local(req, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def calendar_in_step():
    try:
        import reminders as posting_reminders
        backend = remind_backend()
        if backend is None:
            return
        acts = [a for a in posting_reminders.plan(posting_reminders.snapshot(_remind_load()), need_calendar=getattr(backend, "needs_calendar", True),
                                                  made=posting_reminders._made()) if a.get("do") != "leave"]
        if not acts:
            return
        if getattr(backend, "opens_files", False):
            res = remind_once(wait=10)
            if res.get("busy"):
                say("(Another reminders check is running; the calendar files will follow in a moment.)")
                return
            for line in res.get("did") or []:
                say(line)
            if res.get("note"):
                say(res["note"])
            k = len(res.get("to_open") or [])
            if k:
                say(f"{k} calendar file{' is' if k == 1 else 's are'} waiting to be opened in your calendar app. Nothing changes on your calendar until then.")
            return
        k = len(acts)
        if _ask_server_to_sync():
            say(f"(The reminder{'' if k == 1 else 's'} on your calendar {'is' if k == 1 else 'are'} being brought into step in the background.)")
            return
        fresh.start_server([sys.executable, str(Path(__file__).resolve()), "remind-sync"], "reminders")
        say(f"(The reminder{'' if k == 1 else 's'} on your calendar {'is' if k == 1 else 'are'} being brought into step in the background. "
            "\"python3 reminders.py status\" says where each one stands.)")
    except Exception as e:
        say(f"(reminders not updated: {e.__class__.__name__}: {str(e)[:120]}. They are tried again when the posting queue page is opened.)")


CSS = r"""
:root{--red:#E0635A;--yellow:#E8B84A;--green:#4FB286}
.wrap{max-width:1040px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand b{font:600 16px/1 var(--sans)}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.bar .when{margin-left:auto;font:500 13px/1 var(--sans);color:var(--ink-2)}
.bar .homelink{margin-right:.25rem}.bar .homelink .short{display:none}@media(max-width:560px){.bar .homelink .long{display:none}.bar .homelink .short{display:inline}}
.head{padding:clamp(2rem,5vw,3.4rem) 0 1rem;display:grid;gap:.6rem}
h1{margin:0;font:600 clamp(32px,4.6vw,54px)/1.03 var(--sans);letter-spacing:-.035em;text-wrap:balance}
.lede{margin:0;color:var(--ink-2);font-size:clamp(16px,1.4vw,18px);max-width:38em}
.tankbar{height:14px;border-radius:999px;background:var(--sand-l);overflow:hidden;max-width:520px;margin-top:.4rem}
.tankbar i{display:block;height:100%;border-radius:999px;background:var(--green);transition:width .8s var(--ease)}
.tankbar.low i{background:var(--red)}.tankbar.mid i{background:var(--yellow)}
.rhythm{font-size:14px;color:var(--ink-2)}.rhythm b{color:var(--ink)}
.sec{padding:1.6rem 0 .4rem;display:grid;gap:.3rem}
.sec h2{margin:0;font:600 22px/1.15 var(--sans);letter-spacing:-.02em}
.sec p{margin:0;color:var(--ink-2);font-size:14.5px;max-width:40em}
.gridbox{width:fit-content;max-width:100%;display:flex;flex-direction:column;gap:.3rem}
.gridbox{min-width:min(564px,100%)}
.gridbox>.grid,.gridbox>.pick{width:0;min-width:100%}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:3px;margin:1rem 0 .4rem;background:var(--paper);padding:4px;border-radius:18px;box-shadow:0 1px 0 var(--line)}
.tile{position:relative;aspect-ratio:4/5;background:var(--sand-l);overflow:hidden;border-radius:6px;cursor:grab;user-select:none;transition:transform .35s var(--ease),box-shadow .35s var(--ease)}
.tile.mine{touch-action:none}body.lifting,body.lifting *{cursor:grabbing!important}.tile.dragging{opacity:.3;box-shadow:inset 0 0 0 3px var(--coral)}.tile.over{box-shadow:inset 0 0 0 5px var(--sun);transform:scale(.94);transition:transform .18s var(--ease),box-shadow .18s var(--ease)}.tile.lift{position:fixed;left:0;top:0;z-index:9999;margin:0;pointer-events:none;opacity:1;border-radius:8px;transform:scale(1.06);transition:none;box-shadow:inset 0 0 0 3px var(--coral),0 0 0 3px #fff,0 30px 60px -14px rgba(31,36,48,.6),0 8px 18px rgba(31,36,48,.25)}
.tile img{width:100%;height:100%;object-fit:cover;display:block;-webkit-user-drag:none;pointer-events:none}
.tile .k{position:absolute;top:8px;left:8px;font:600 10px/1 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:#fff;background:rgba(0,0,0,.45);padding:5px 8px;border-radius:999px}
.tile .d{position:absolute;bottom:8px;left:8px;max-width:calc(100% - 16px);font:600 11px/1 var(--sans);letter-spacing:.02em;color:#fff;background:rgba(0,0,0,.78);padding:6px 9px;border-radius:999px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tile.next .d{background:var(--coral);color:#fff}.tile.mine::after{content:'';position:absolute;left:0;right:0;bottom:0;height:42%;background:linear-gradient(to top,rgba(0,0,0,.38),rgba(0,0,0,0));pointer-events:none}.tile.mine .k,.tile.mine .d{z-index:1}.tile.mine:hover{transform:translateY(-3px);box-shadow:inset 0 0 0 3px var(--coral),0 16px 28px -12px rgba(31,36,48,.5)}
.tile.ghost{cursor:default;background:repeating-linear-gradient(45deg,#ECEAF6,#ECEAF6 6px,#E3E0F0 6px,#E3E0F0 12px)}
.tile.ghost small{position:absolute;inset:0;display:grid;place-items:center;font:400 12px/1.2 var(--sans);color:var(--ink-2);text-align:center;padding:8px}
.tile.real{cursor:default}.tile.real img{filter:saturate(.85)}
.tile.real .k{background:rgba(255,255,255,.8);color:var(--ink)}
.tile.mine{box-shadow:inset 0 0 0 3px var(--coral)}.tile.mine .k{background:rgba(0,0,0,.78);color:#fff;text-transform:none;letter-spacing:.02em;font-size:11px}
.gridnote{font-size:13px;color:var(--ink-2);max-width:820px;margin:0}
.list{display:grid;gap:.7rem;padding:.8rem 0 1rem;margin:0;list-style:none}
.row{display:grid;grid-template-columns:auto 64px 1fr auto;gap:.9rem;align-items:center;background:var(--paper);border-radius:18px;padding:.7rem .9rem;box-shadow:0 1px 0 var(--line)}
.light{width:14px;height:14px;border-radius:50%;background:var(--sand-l)}
.light.red{background:var(--red)}.light.yellow{background:var(--yellow)}.light.green{background:var(--green)}
.row .th{width:64px;height:76px;border-radius:10px;overflow:hidden;background:var(--sand-l)}.row .th img{width:100%;height:100%;object-fit:cover;display:block}
.row .name{font:600 17px/1.2 var(--sans);letter-spacing:-.01em}.row .sub{font-size:13.5px;color:var(--ink-2);margin-top:.15rem}
.row .act{display:flex;gap:.5rem;align-items:center}
.btn{border:0;border-radius:999px;padding:.5rem .95rem;font:600 13.5px/1 var(--sans);cursor:pointer;background:var(--ink);color:#fff}
.btn.o{background:transparent;color:var(--ink);border:1px solid var(--line)}
.btn.g{background:var(--green);color:#fff}
.empty{font:400 15px/1.3 var(--sans);color:var(--ink-2);padding:.4rem 0 1rem}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:.7rem 1.1rem;border-radius:999px;font-size:14px;opacity:0;transition:all .4s var(--ease);pointer-events:none}
.toast.on{opacity:1;transform:translateX(-50%)}
.offline{font-size:13px;color:var(--coral-2)}
@media(max-width:600px){.row{grid-template-columns:auto 52px 1fr}.row .act{grid-column:2/4}}
.sec p.pickhint{margin:.9rem 0 -.4rem;font:600 14px/1.35 var(--sans);color:var(--coral-2);max-width:none}
.sec p.pickhint[hidden]{display:block;visibility:hidden;height:0;margin:0 0 -.3rem;overflow:hidden}
.pickhint:before{content:'\270E';margin-right:.45rem}
.tile.mine:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.tile.picking{box-shadow:inset 0 0 0 4px var(--coral-2)!important}
.pick{max-width:820px;margin:.6rem 0 .4rem;background:var(--paper);border-radius:18px;padding:1rem 1.1rem;box-shadow:0 1px 0 var(--line),0 0 0 2px var(--coral-l);min-width:0}
.grid .pick{grid-column:1/-1;margin:4px 0;max-width:none}
.pick .ph{display:flex;align-items:flex-start;gap:1rem;justify-content:space-between}
.pick .ph>div{min-width:0}
.pick .ph b{font:600 17px/1.25 var(--sans);overflow-wrap:anywhere}.pick .ph p{margin:.2rem 0 0;color:var(--ink-2);font-size:14px;max-width:40em}
.pick .x{border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:999px;padding:.4rem .8rem;font:600 13px/1 var(--sans);cursor:pointer;white-space:nowrap}
.pick .pw{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin:.7rem 0 0}.pick .pw:empty{display:none}
.pick .pwl{font:600 13.5px/1 var(--sans);color:var(--coral-2);text-decoration:none;margin-left:.3rem}.pick .pwl:hover{text-decoration:underline}
.pick .pwn{font-size:14px;color:var(--ink-2)}
.pick .rslot:empty{display:none}
.pick .pr{margin:.55rem 0 0}.pick .pr:empty{display:none}
.pick .prl{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap;padding:.55rem .7rem;border-radius:12px;background:var(--sun-l)}
.pick .prh{font-size:14px;color:var(--ink);margin-right:.2rem}
.pick .prt{font-size:13.5px;color:var(--ink-2);display:inline-flex;gap:.35rem;align-items:center}.pick .prt input{font:inherit;padding:.3rem .4rem;border:1px solid var(--line);border-radius:8px;background:var(--paper);color:var(--ink)}
.pick .prx{margin-left:auto;border:0;background:transparent;font:400 20px/1 var(--sans);color:var(--ink-2);cursor:pointer;padding:0 .2rem}
.pick .prb.on{border-color:var(--sun);background:var(--sun-l)}
.pick .pn{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin:.5rem 0 0;font-size:14px;color:#8a4a12;background:#FFF4EC;border-radius:10px;padding:.55rem .8rem}.pick .pn:empty{display:none}
.pick .strip{display:flex;gap:6px;overflow-x:auto;padding:.8rem 0 .3rem;scroll-snap-type:x proximity}
.pick .strip .empty{padding:0;margin:0}
.pick .c{flex:none;width:96px;aspect-ratio:4/5;border-radius:8px;overflow:hidden;cursor:pointer;position:relative;scroll-snap-align:start;box-shadow:0 0 0 1px var(--line);background:var(--sand-l);border:0;padding:0}
.pick .c img{width:100%;height:100%;object-fit:cover;display:block}
.pick .c:hover{box-shadow:0 0 0 2px var(--coral)}
.pick .c.on{box-shadow:0 0 0 3px var(--coral-2)}
.pick .c.on::after{content:'\2713';position:absolute;top:6px;right:6px;width:22px;height:22px;border-radius:50%;background:var(--coral-2);color:#fff;display:grid;place-items:center;font:700 12px/1 var(--sans)}
.pick .c .n{position:absolute;left:6px;bottom:6px;font:600 10px/1 var(--sans);color:#fff;background:rgba(0,0,0,.6);padding:4px 6px;border-radius:999px}
.pick .warn{margin:.5rem 0 0;font-size:14px;color:#8a4a12;background:#FFF4EC;border-radius:10px;padding:.6rem .8rem;max-width:40em}
.pick .warn:empty{display:none}
.pick .sep{flex:none;align-self:center;font:600 10px/1.2 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--ink-2);padding:0 .4rem;width:70px;text-align:center}
.pick .sub{margin:.8rem 0 0;font:600 11px/1.2 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--ink-2)}
.pick .sub+.strip{padding-top:.45rem}
.pick .more{margin:.5rem 0 .2rem}
.pick .others[hidden]{display:none}
.tile.justposted{cursor:pointer}.tile.justposted img{filter:saturate(.85)}.tile.justposted:hover{box-shadow:inset 0 0 0 3px var(--line)}
.tile.justposted:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.tile .rk{position:absolute;top:8px;right:8px;color:#fff;font-size:13px;text-shadow:0 1px 3px rgba(0,0,0,.5)}
.pick .phr{display:flex;align-items:center;gap:.5rem;flex:none}
.pswitch{display:inline-flex;align-items:center;gap:.5rem;border:1px solid var(--line);background:#F1F0F4;color:var(--ink-2);border-radius:999px;padding:.35rem .8rem .35rem .4rem;font:600 13px/1 var(--sans);cursor:pointer;transition:background .25s,color .25s}
.pswitch i{position:relative;width:34px;height:20px;border-radius:999px;background:#C9C7D1;transition:background .25s;flex:none}
.pswitch i::after{content:'';position:absolute;left:2px;top:2px;width:16px;height:16px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.25);transition:transform .25s var(--ease)}
.pswitch.on{background:rgba(79,178,134,.14);color:#2f7d56;border-color:rgba(79,178,134,.4)}.pswitch.on i{background:var(--green)}.pswitch.on i::after{transform:translateX(14px)}
.pswitch:hover{border-color:var(--ink-2)}
.pswitch:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.tile.shine{z-index:3}.tile.shine::before{content:'';position:absolute;inset:0;z-index:2;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.8) 50%,transparent 70%);transform:translateX(-120%);animation:pqshine 1s .55s ease forwards;pointer-events:none}@keyframes pqshine{to{transform:translateX(120%)}}
.tile .yay{position:absolute;left:50%;top:50%;z-index:3;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:var(--green);color:#fff;display:grid;place-items:center;font:700 20px/1 var(--sans);box-shadow:0 8px 20px rgba(0,0,0,.3);animation:pqyay 1.6s .5s var(--ease) both;pointer-events:none}@keyframes pqyay{0%{opacity:0;transform:scale(.3)}25%{opacity:1;transform:scale(1.1)}40%{transform:scale(1)}80%{opacity:1}100%{opacity:0;transform:scale(1)}}
.pqconf{position:fixed;border-radius:2px;z-index:9999;pointer-events:none}
@media (prefers-reduced-motion:reduce){.tile.shine::before,.tile .yay,.pqconf{display:none;animation:none}}
"""

SCRIPT = r"""
const D=JSON.parse(document.getElementById('data').textContent);const live=location.protocol.startsWith('http');
const $=s=>document.querySelector(s);const toast=$('#toast');let tt;
function say(m){toast.textContent=m;toast.classList.add('on');clearTimeout(tt);tt=setTimeout(()=>toast.classList.remove('on'),2400)}
function esc(t){return String(t==null?'':t).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function nice(iso){if(!iso)return'';const d=new Date(iso+'T12:00:00');return d.toLocaleDateString(undefined,{weekday:'short',month:'short',day:'numeric'})}
async function post(body){if(TRYING){say(PW.preview);return null}
 if(!live){say('This is a saved copy. Ask the Assistant to “show my posting queue” to change things.');return null}
 try{const r=await fetch('/posting',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok)throw 0;return await r.json()}catch(e){say('Could not reach the Assistant. Tell the Assistant in the chat instead.');return null}}
let TRYING=false;
const CONFETTI=22;
const calm=()=>{try{return matchMedia('(prefers-reduced-motion: reduce)').matches}catch(e){return false}};
const played=(a,ms)=>Promise.race([a&&a.finished?a.finished.catch(()=>{}):Promise.resolve(),new Promise(r=>setTimeout(r,ms+250))]);
function lift(id,S2,yay){
 const g=$('#grid'),before=new Map();
 if(calm()||!g.animate){render(S2);return}
 g.querySelectorAll('.tile[data-id]').forEach(t=>before.set(t.dataset.id,t.getBoundingClientRect()));
 const real0=[...g.querySelectorAll('.tile.real:not(.justposted)')].map(t=>t.getBoundingClientRect());
 render(S2);
 const slide=(t,b)=>{if(!b)return;const a=t.getBoundingClientRect(),dx=b.left-a.left,dy=b.top-a.top;
  if(dx||dy)t.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:'none'}],{duration:650,easing:'cubic-bezier(.2,.7,.2,1)'})};
 g.querySelectorAll('.tile[data-id]').forEach(t=>{const b=before.get(t.dataset.id);if(!b)return;
  if(t.dataset.id!==id){slide(t,b);return}
  const a=t.getBoundingClientRect(),dx=b.left-a.left,dy=b.top-a.top;t.style.zIndex=5;
  played(t.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:`translate(${dx*.45}px,${dy*.45-34}px) scale(1.14)`,offset:.45},{transform:'none'}],{duration:950,easing:'cubic-bezier(.3,.7,.2,1)'}),950).then(()=>{t.style.zIndex=''});
  if(!yay)return;
  t.classList.add('shine');const y=mkel('span','yay','\u2713');y.setAttribute('aria-hidden','true');t.appendChild(y);
  setTimeout(()=>{t.classList.remove('shine');y.remove()},2300);
  setTimeout(()=>{if(!t.isConnected)return;const r=t.getBoundingClientRect(),cs=['#F07F5A','#F2CF72','#5EB5A9','#2f7d56','#D4643F'];
   for(let k=0;k<CONFETTI;k++){const c=mkel('i','pqconf'),w=Math.random()*6.283,d=60+Math.random()*90,ms=900+Math.random()*500;c.setAttribute('aria-hidden','true');
    c.style.cssText=`left:${r.left+r.width/2}px;top:${r.top+r.height/2}px;width:${6+Math.random()*5}px;height:${4+Math.random()*4}px;background:${cs[k%cs.length]}`;
    document.body.appendChild(c);
    played(c.animate([{transform:'translate(-50%,-50%) rotate(0)',opacity:1},{transform:`translate(calc(-50% + ${Math.cos(w)*d}px),calc(-50% + ${Math.sin(w)*d+40}px)) rotate(${Math.random()*540}deg)`,opacity:0}],{duration:ms,easing:'cubic-bezier(.2,.7,.3,1)',fill:'forwards'}),ms).then(()=>c.remove())}},520)});
 [...g.querySelectorAll('.tile.real:not(.justposted)')].forEach((t,i)=>slide(t,real0[i]));
}
function tryPosted(){
 const keep=LAST;if(!keep.greens||!keep.greens.length)return;
 const S=JSON.parse(JSON.stringify(keep)),x=S.greens.shift();x.status='posted';x.posted_at=new Date().toISOString().slice(0,19);S.posted=[x].concat(S.posted||[]);
 $('#grid').scrollIntoView({block:'center',behavior:calm()?'auto':'smooth'});
 setTimeout(()=>{if(LAST!==keep)return;
  TRYING=true;lift(x.id,S,true);say(PW.posted_toast);
  setTimeout(()=>{TRYING=false;if(LAST===S)render(keep);say(PW.preview)},4500)},700)}
const GRID_MOST=12;
function render(S){LAST=S;
 $('#tankh').innerHTML=S.tank_head;$('#tankp').textContent=S.tank_line;
 const bar=$('#tankbar');bar.className='tankbar'+(S.weeks===null?'':S.weeks<=1?' low':S.weeks<=2?' mid':'');bar.firstElementChild.style.width=(S.weeks===null?0:Math.min(100,S.weeks/4*100))+'%';
 $('#rhythm').innerHTML=S.interval?`Posting <b>${S.interval_words}</b>. Tell the Assistant to change it.`:`No posting rhythm yet. Tell the Assistant how often you like to post.`;
 const g=$('#grid');if(PEL.parentNode===g)g.after(PEL);g.innerHTML='';
 const greens=S.greens.slice().reverse();
 greens.sort((a,b)=>(a.date&&b.date&&a.date!==b.date)?(a.date<b.date?1:-1):0);
 const feed=S.feed&&S.feed.posts||[];const pinned=feed.filter(x=>x.pinned),rest=feed.filter(x=>!x.pinned);
 const real=x=>{const t=document.createElement('div');t.className='tile real';t.innerHTML=`<img src="${x.thumb}" alt="">`+(x.pinned?`<span class="k">pinned</span>`:'');return t};
 pinned.forEach(x=>g.appendChild(real(x)));
 {const h=$('#pickhint');if(h)h.hidden=!(live&&S.greens.some(x=>x.role))}
 const nextId=S.greens[0]&&S.greens[0].id;
 greens.forEach(x=>{const t=document.createElement('div');t.className='tile mine'+(x.id===nextId?' next':'');t.dataset.id=x.id;t.dataset.date=x.date||'';
  if(live&&x.role){t.title='Click to change its photo · drag to move it';t.tabIndex=0}
  t.innerHTML=(x.thumb?`<img src="${esc(x.thumb)}" alt="">`:'')+`<span class="k">${x.kind==='reel'?'&#9654;&#xFE0E; Reel':x.kind==='single'?'&#9634;&#xFE0E; Single post':'&#10697; Carousel'}</span><span class="d">${x.id===nextId?'Next up · ':''}${nice(x.date)}</span>`;g.appendChild(t)});
 (S.posted||[]).forEach(x=>{const t=mkel('div','tile real justposted');t.dataset.id=x.id;t.title=PW.posted_tip;
  if(x.thumb){const im=document.createElement('img');im.src=x.thumb;im.alt='';t.appendChild(im)}
  const rk=mkel('span','rk',x.kind==='reel'?'▶︎':x.kind==='single'?'▢︎':'⧉');rk.setAttribute('aria-label',x.kind==='reel'?'Reel':x.kind==='single'?'Single post':'Carousel');t.appendChild(rk);
  if(live){t.tabIndex=0;t.onclick=()=>openPick(x.id);t.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target===t){e.preventDefault();openPick(x.id)}})}
  g.appendChild(t)});
 if(feed.length){for(const x of rest){if(g.children.length>=GRID_MOST)break;g.appendChild(real(x))}
  while(g.children.length%3){const t=document.createElement('div');t.className='tile ghost';t.innerHTML='<small>older posts</small>';g.appendChild(t)}}
 else for(let i=0,n=Math.max(0,9-g.children.length);i<n;i++){const t=document.createElement('div');t.className='tile ghost';t.innerHTML=`<small>${i===0&&greens.length===0?'nothing ready yet':'what’s on your feed now'}</small>`;g.appendChild(t)}
 $('#gridnote').innerHTML=S.feed&&S.feed.posts.length?`Your last ${S.feed.posts.length} posts${S.feed.handle?' on <b>@'+esc(S.feed.handle)+'</b>':''}, read ${nice(S.feed.read_at.slice(0,10))}, with the pieces you've green-lit in their place. Say “read my grid again” to the Assistant to bring it up to date.`:`To see your real feed behind these, say “read my Instagram grid” to the Assistant.`;
 const mk=(sel,items,empty,act)=>{const el=$(sel);el.innerHTML='';if(!items.length){el.innerHTML=`<li class="empty">${empty}</li>`;return}
  items.forEach(x=>{const li=document.createElement('li');li.className='row';li.innerHTML=`<span class="light ${esc(x.status)}"></span><span class="th">${x.thumb?`<img src="${esc(x.thumb)}" alt="">`:''}</span><div><div class="name">${esc(x.shoot_name)} ${esc(x.kind)}${x.n?' '+esc(x.n):''}${x.reel_name?' · '+esc(x.reel_name):''}</div><div class="sub">${act.sub(x)}</div></div><div class="act">${act.btns(x)}</div>`;el.appendChild(li)})};
 mk('#greens',S.greens,'Nothing ready to post yet.',{sub:x=>x.date?`Down for ${nice(x.date)}`:'Ready, waiting for a rhythm',btns:x=>`<button class="btn" data-a="posted" data-id="${esc(x.id)}">Posted</button><button class="btn o" data-a="unready" data-id="${esc(x.id)}">Not ready yet</button>`});
 mk('#yellows',S.yellows,'Nothing in progress.',{sub:x=>`In progress${x.where?': '+esc(x.where):''}${x.days!=null?` · ${x.days} day${x.days!==1?'s':''}`:''}`,btns:x=>`<button class="btn g" data-a="ready" data-id="${esc(x.id)}">Ready to post</button>`});
 mk('#reds',S.reds,'Nothing waiting to be made.',{sub:x=>`Not started. Say “make the ${esc(x.shoot_name)} ${esc(x.kind)}” to the Assistant.`,btns:x=>`<button class="btn o" data-a="skip" data-id="${esc(x.id)}">Skip this one</button>`});
 document.querySelectorAll('[data-a]').forEach(b=>b.onclick=async()=>{const S2=await post({action:b.dataset.a,id:b.dataset.id});if(S2){
  if(b.dataset.a==='posted'){const li=b.closest('li');if(li&&li.animate&&!calm())await played(li.animate([{opacity:1,transform:'none'},{opacity:0,transform:'translateX(40px)'}],{duration:260,easing:'ease-in',fill:'forwards'}),260);lift(b.dataset.id,S2,true)}else render(S2);
  say({posted:PW.posted_toast,ready:'Green light. It has a date now.',unready:'Back to in progress.',skip:'Skipped.'}[b.dataset.a])}});
 drag(S);
 if(PICK)openPick(PICK,true);watchRemind();}
function drag(S){if(!live)return;const g=$('#grid');drag.st={g,src:null,lift:null,over:null,sx:0,sy:0,ox:0,oy:0,on:false};
 g.querySelectorAll('.tile.mine').forEach(t=>{t.draggable=false;t.querySelectorAll('img').forEach(i=>i.draggable=false);
  t.addEventListener('dragstart',e=>e.preventDefault());
  t.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target===t){e.preventDefault();openPick(t.dataset.id)}});
  t.addEventListener('pointerdown',e=>{if(e.button!==0)return;const s=drag.st;s.src=t;s.sx=e.clientX;s.sy=e.clientY;const r=t.getBoundingClientRect();s.ox=e.clientX-r.left;s.oy=e.clientY-r.top;try{t.setPointerCapture(e.pointerId)}catch(_){}e.preventDefault()});});
 if(drag.wired)return;drag.wired=true;
 const mark=t=>{const s=drag.st;if(s.over===t)return;if(s.over)s.over.classList.remove('over');s.over=(t&&t!==s.src)?t:null;if(s.over)s.over.classList.add('over')};
 const target=()=>{const s=drag.st;if(!s.lift)return null;const L=s.lift.getBoundingClientRect();let best=null,bestA=0;
  for(const t of s.g.querySelectorAll('.tile.mine')){if(t===s.src)continue;const r=t.getBoundingClientRect();
   const w=Math.min(L.right,r.right)-Math.max(L.left,r.left),h=Math.min(L.bottom,r.bottom)-Math.max(L.top,r.top);const a=(w>0&&h>0)?w*h:0;if(a>bestA){bestA=a;best=t}}
  return (best&&bestA>0.3*L.width*L.height)?best:null};
 const stop=()=>{const s=drag.st;if(s.lift)s.lift.remove();s.lift=null;if(s.src)s.src.classList.remove('dragging');mark(null);s.src=null;s.on=false;document.body.classList.remove('lifting')};
 document.addEventListener('pointermove',e=>{const s=drag.st;if(!s.src)return;
  if(!s.on){if(Math.hypot(e.clientX-s.sx,e.clientY-s.sy)<6)return;s.on=true;const r=s.src.getBoundingClientRect();s.lift=s.src.cloneNode(true);s.lift.classList.add('lift');s.lift.style.width=r.width+'px';s.lift.style.height=r.height+'px';document.body.appendChild(s.lift);s.src.classList.add('dragging');document.body.classList.add('lifting')}
  s.lift.style.left=(e.clientX-s.ox)+'px';s.lift.style.top=(e.clientY-s.oy)+'px';mark(target())});
 const finish=async()=>{const s=drag.st;if(!s.src)return;const from=s.src,to=s.over,was=s.on;stop();if(!was){openPick(from.dataset.id);return}
  if(!to||to===from)return;
  const list=[...s.g.querySelectorAll('.tile.mine')];const a=list.indexOf(from),b=list.indexOf(to);list.splice(a,1);list.splice(b,0,from);const order=list.map(x=>x.dataset.id).reverse();
  const S2=await post({action:'order',ids:order,moved:from.dataset.id});if(S2){render(S2);say('Moved. Every other post keeps its day.')}};
 document.addEventListener('pointerup',finish);document.addEventListener('pointercancel',stop);window.addEventListener('blur',stop);
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&drag.st.src)stop()});}
var LAST=D,PICK=null,PSEQ=0,MORE=null;
const PEL=$('#pick');
const PW={reel_line:'Pick the photo your reel shows in your grid. When you post it, tap Edit cover and choose the same photo so your feed matches.',
 carousel_line:'Instagram shows a carousel’s first slide in your grid, so pick the slide you want people to see first.',
 done:'Done',finding:'Finding the photos…',cant:'I can’t find this post’s photos right now. Open its post kit once, then try again.',
 slide:'Slide ',from_reel:'From your reel, in the order it plays',use_other:'+ Use a different photo',hide_other:'Hide the other photos',
 any_other:'Any other photo from the shoot',photo_n:'Photo {n} in your reel',
 warn:'This isn’t your first slide, so your real grid will show slide 1 instead. To match, move this one to the front in the carousel designer.',
 changed_reel:'Changed. Pick this one as the cover when you post.',changed_carousel:'Changed. That’s its photo in your grid now.',
 not_posted:'Not posted',posted:'Posted',
 in_feed:'It’s in your feed. If it didn’t actually go out, switch it back to Not posted and it goes back in your queue.',
 posted_tip:'Click if this one didn’t go out after all',
 back_in_queue:'Back in your queue, ready to post.',posted_toast:'Posted. Nice. It’s in your feed now.',
 preview:'That was a preview. Nothing changed.'};
const KINDW={reel:'reel',carousel:'carousel',single:'single post'};
function mkel(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function closePick(){PICK=null;MORE=null;PSEQ++;PEL.hidden=true;PEL.textContent='';delete PEL.dataset.id;delete PEL.dataset.posted;document.querySelectorAll('.tile.picking').forEach(z=>z.classList.remove('picking'))}
function postedSwitch(x){const on=x.status==='posted',b=mkel('button','pswitch'+(on?' on':''));b.type='button';b.setAttribute('role','switch');b.setAttribute('aria-checked',on?'true':'false');
 b.appendChild(mkel('i'));b.appendChild(mkel('span',null,on?PW.posted:PW.not_posted));
 b.onclick=async()=>{const S2=await post({action:on?'unposted':'posted',id:x.id});if(S2){lift(x.id,S2,!on);say(on?PW.back_in_queue:PW.posted_toast)}};
 return b}
function placePick(id){
 const g=$('#grid'),tiles=[...g.children].filter(c=>c!==PEL),t=tiles.find(c=>c.dataset&&c.dataset.id===id),i=tiles.indexOf(t);
 const end=tiles[Math.min(tiles.length-1,Math.floor(Math.max(0,i)/3)*3+2)];if(end)end.after(PEL);else g.appendChild(PEL);
 document.querySelectorAll('.tile.picking').forEach(z=>z.classList.remove('picking'));if(t)t.classList.add('picking')}
function openPick(id,again){
 const x=(LAST.greens||[]).find(y=>y.id===id)||(LAST.posted||[]).find(y=>y.id===id);
 const posted=!!x&&x.status==='posted';
 if(!live||!x||!(x.role||posted)){if(PICK===id||again)closePick();return}
 if(PICK===id&&!again){closePick();return}
 const fresh=PEL.dataset.id!==id||(PEL.dataset.posted==='1')!==posted;PICK=id;PEL.hidden=false;placePick(id);
 if(fresh){PEL.dataset.id=id;PEL.dataset.posted=posted?'1':'';PEL.textContent='';MORE=null;
  const ph=mkel('div','ph'),hd=mkel('div');hd.appendChild(mkel('b',null,'Your '+(x.shoot_name||'')+' '+(KINDW[x.kind]||x.kind)+(x.reel_name?' · '+x.reel_name:'')));
  hd.appendChild(mkel('p',null,posted?PW.in_feed:x.role==='reel'?PW.reel_line:PW.carousel_line));ph.appendChild(hd);
  const phr=mkel('div','phr');phr.appendChild(postedSwitch(x));
  const done=mkel('button','x',PW.done);done.type='button';done.onclick=closePick;phr.appendChild(done);ph.appendChild(phr);PEL.appendChild(ph);
  if(!posted){
  PEL.appendChild(mkel('div','pw'));
  PEL.appendChild(mkel('div','pr'));
  PEL.appendChild(mkel('div','pn'));
  const ps=mkel('div','ps'),strip=mkel('div','strip');strip.appendChild(mkel('p','empty',PW.finding));ps.appendChild(strip);PEL.appendChild(ps);
  PEL.appendChild(mkel('p','warn'))}
  if(!again)PEL.scrollIntoView({block:'nearest',behavior:'smooth'})}
 else if(!posted)remindNow(x);
 if(posted)return;
 const seq=++PSEQ;
 fetch('/posting/panel?id='+encodeURIComponent(id),{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null).then(P=>{
  if(seq!==PSEQ||PICK!==id)return;
  drawPick(x,P&&P.ok?P:{choices:[],cover:null,words:null},fresh)})}
function drawPick(x,P,fresh){const el=PEL,reel=x.role==='reel',C=P.choices||[];
 drawWords(el,x,P.words,!!P.reach);
 const ps=el.querySelector('.ps'),warn=el.querySelector('.warn'),was=ps.querySelector('.strip'),at=was?was.scrollLeft:0;ps.textContent='';warn.textContent='';
 const newStrip=()=>{const st=mkel('div','strip');ps.appendChild(st);return st};
 if(!C.length){newStrip().appendChild(mkel('p','empty',PW.cant));return}
 const cur=P.cover||C[0].rel;let on=null;
 const tile=(c,n)=>{const b=mkel('button','c'+(c.rel===cur?' on':''));b.type='button';b.dataset.rel=c.rel;
  if(n)b.title=reel?PW.photo_n.replace('{n}',n):PW.slide+n;
  b.setAttribute('aria-pressed',c.rel===cur?'true':'false');
  const im=document.createElement('img');im.alt='';im.loading='lazy';let tries=0;
  im.onerror=()=>{if(tries++<8)setTimeout(()=>{im.src=c.src+(c.src.indexOf('?')<0?'?':'&')+'again='+tries},1500)};
  im.src=c.src;b.appendChild(im);if(n)b.appendChild(mkel('span','n',String(n)));
  if(c.rel===cur)on=b;
  b.onclick=async()=>{if(c.rel===cur)return;const S2=await post({action:'cover',id:x.id,rel:c.rel});if(S2){render(S2);say(reel?PW.changed_reel:PW.changed_carousel)}};
  return b};
 const inReel=reel?C.filter(c=>c.in_reel):[],others=reel?C.filter(c=>!c.in_reel):[];
 let first=null;
 if(reel&&inReel.length){
  ps.appendChild(mkel('p','sub',PW.from_reel));first=newStrip();inReel.forEach((c,i)=>first.appendChild(tile(c,i+1)));
  if(others.length){
   const open=MORE!==null?MORE:others.some(c=>c.rel===cur);
   const mb=mkel('button','btn o more',open?PW.hide_other:PW.use_other);mb.type='button';mb.setAttribute('aria-expanded',open?'true':'false');ps.appendChild(mb);
   const o=mkel('div','others');o.hidden=!open;o.appendChild(mkel('p','sub',PW.any_other));ps.appendChild(o);
   const st=mkel('div','strip');o.appendChild(st);others.forEach(c=>st.appendChild(tile(c,0)));
   mb.onclick=()=>{o.hidden=!o.hidden;MORE=!o.hidden;mb.textContent=o.hidden?PW.use_other:PW.hide_other;mb.setAttribute('aria-expanded',o.hidden?'false':'true');
    if(!o.hidden)o.scrollIntoView({block:'nearest',behavior:'smooth'})}}}
 else{first=newStrip();C.forEach((c,i)=>first.appendChild(tile(c,reel?0:i+1)))}
 const one=C.find(c=>c.first);
 warn.textContent=(!reel&&one&&cur!==one.rel)?PW.warn:'';
 if(fresh&&on&&on.offsetParent){const st=on.parentNode;st.scrollLeft=Math.max(0,on.offsetLeft-st.offsetLeft-(st.clientWidth-on.offsetWidth)/2)}else if(first)first.scrollLeft=at}
function drawWords(el,x,W,reach){const w=el.querySelector('.pw');w.textContent='';if(!x.folder||!reach)return;
 const slot=mkel('span','rslot');slot.dataset.remindSlot=x.id;const rb=remindButton(x);if(rb)slot.appendChild(rb);
 w.appendChild(slot);wireRemind(el,x)}
const TIMES=[['09:00','9 am'],['12:00','Noon'],['18:00','6 pm'],['20:00','8 pm']];
let RMODE={};
let CALS=null;
const RW={set:'Set a reminder to post',on:'🔔 Reminder: ',close:'Close',
 ask:'Want a reminder on its posting day? Your phone will tell you when to post.',
 yes:'Remind me',no:"I'll post it myself",what:'What time?',or:'or ',own:'Set',
 finding:'Finding your calendars…',cant:'I can’t reach your Calendar right now.',
 which:'Which calendar does your phone show?',which2:' Your reminders go there.',
 on1:"🔔 I'll remind you on ",on2:' on your ',on3:' calendar.',change:'Change time',off:'Turn off',
 set_toast:'Reminder set: {when}.',off_toast:'No reminder for this one.',
 slow:' If your Mac asks whether this can use your Calendar, say yes.',again:'Try again',
 trouble:'I couldn’t update your calendar just now.',
 wait1:'🔔 Your reminder at ',wait2:' is waiting until this post has a posting day.',
 pc_ask:'Want a reminder on its posting day? I’ll make a calendar file to add to your calendar.',
 pc_new1:'🔔 Your reminder for ',pc_new2:' is ready. It isn’t on your calendar until you add it.',
 pc_again2:' has changed. Add it to your calendar again.',
 pc_handed1:'🔔 Reminder for ',pc_handed2:': opened in your calendar app. I can’t see your calendar, so check that it’s there and that it has an alert.',
 pc_notyet2:' isn’t ready to add yet. Give it a moment.',
 pc_add:'Add to my calendar',pc_add_again:'Add it again',
 pc_off:'This reminder is off. If it’s already on your calendar, take it off there too.',pc_take:'Take it off my calendar',pc_off2:' If your calendar app keeps it, delete that one event by hand.',
 pc_new_one:'Set a new reminder',
 pc_set_toast:'Reminder ready: {when}. Add it to your calendar.',pc_off_toast:'Reminder off. Take it off your calendar too.',
 pc_opened:'Opened in your calendar app. Say yes to it there.',pc_opened_n:'Opened {n} reminders in your calendar app. Say yes to each one there.',
 pc_open_cant:'I couldn’t open that calendar file. Tell the Assistant instead.',pc_trouble:'I couldn’t make your calendar file just now.'};
function hm(t){if(!t)return'';let[h,m]=t.split(':').map(Number);const ap=h>=12?'pm':'am';h=h%12||12;return h===12&&m===0&&ap==='pm'?'noon':`${h}${m?':'+String(m).padStart(2,'0'):''} ${ap}`}
function RM(){return LAST.reminding||{}}
function remindButton(x){if(!live||!RM().way)return null;
 if(!x.date&&!x.remind_on)return null;
 const b=mkel('button','btn o prb'+(x.remind_on?' on':''),x.remind_on?RW.on+(x.date?nice(x.date)+', ':'')+hm(x.remind_time||(LAST.remind||{}).time):RW.set);
 b.type='button';b.dataset.r='';b.setAttribute('aria-expanded',RMODE[x.id]?'true':'false');return b}
function wireRemind(el,x){const b=el.querySelector('[data-r]');
 if(b)b.onclick=()=>{RMODE[x.id]=RMODE[x.id]?null:'ask';if(!RMODE[x.id])CALS=null;b.setAttribute('aria-expanded',RMODE[x.id]?'true':'false');pickRemind(el,x)};
 pickRemind(el,x);remindNote(el,x)}
function remindNow(x){const slot=PEL.querySelector('[data-remind-slot]');if(!slot)return;
 slot.textContent='';const rb=remindButton(x);if(rb)slot.appendChild(rb);wireRemind(PEL,x)}
function redrawRemind(){if(!PICK||PEL.hidden)return;const x=(LAST.greens||[]).find(y=>y.id===PICK);if(x)remindNow(x)}
function askCalendars(){const mine=CALS={st:'wait'};
 const slow=setTimeout(()=>{if(CALS===mine&&mine.st==='wait'){mine.slow=true;redrawRemind()}},8000);
 fetch('/posting/calendars',{cache:'no-store'}).then(z=>z.json()).then(j=>{clearTimeout(slow);if(CALS!==mine)return;
   if(j.ok&&(j.calendars||[]).length){mine.st='ok';mine.names=j.calendars}else{mine.st='fail';mine.problem=j.problem||''}redrawRemind()})
  .catch(()=>{clearTimeout(slow);if(CALS!==mine)return;mine.st='fail';mine.problem='';redrawRemind()})}
function pickRemind(el,x,mode){const r=el.querySelector('.pr');if(!r||!live)return;const R=LAST.remind||{},M=RM(),pc=M.way==='file';
 if(mode)RMODE[x.id]=mode;mode=RMODE[x.id];
 const box=r.querySelector('input[type=time]'),typed=box&&r.dataset.mode==='time'&&r.dataset.id===x.id?box.value:'';
 r.textContent='';r.dataset.mode=mode||'';r.dataset.id=x.id;
 if(!mode||!M.way)return;
 const l=mkel('div','prl');r.appendChild(l);
 const words=(...parts)=>{const s=mkel('span','prh');parts.forEach(p=>s.appendChild(typeof p==='string'?document.createTextNode(p):p));l.appendChild(s);return s};
 const btn=(label,m,dark)=>{const b=mkel('button',dark?'btn':'btn o',label);b.type='button';if(m)b.dataset.m=m;l.appendChild(b);return b};
 const close=()=>{const c=mkel('button','prx','×');c.type='button';c.title=RW.close;c.setAttribute('aria-label',RW.close);c.dataset.close='';
  c.onclick=()=>{RMODE[x.id]=null;CALS=null;pickRemind(el,x);const b=el.querySelector('[data-r]');if(b)b.setAttribute('aria-expanded','false')};l.appendChild(c)};
 const when=t=>`${nice(x.date)} at ${hm(t)}`;
 const setT=async t=>{const was=M.handed&&M.handed.indexOf(x.id)>=0||(M.waiting||{})[x.id]==='again';
  RMODE[x.id]=pc&&(t||was)?'ask':null;r.textContent='';
  const S2=await post({action:'remind',id:x.id,time:t});
  if(S2){render(S2);say(t?(pc?RW.pc_set_toast:RW.set_toast).replace('{when}',when(t)):(pc&&was?RW.pc_off_toast:RW.off_toast))}else pickRemind(el,x)};
 const openFiles=async()=>{const S2=await post({action:'remind-open'});if(!S2)return;
  render(S2);say(S2.open_problem?RW.pc_open_cant:S2.opened>1?RW.pc_opened_n.replace('{n}',S2.opened):RW.pc_opened)};
 if(!x.date){
  if(!x.remind_on){RMODE[x.id]=null;r.textContent='';r.dataset.mode='';return}
  words(RW.wait1,mkel('b',null,hm(x.remind_time||R.time)),RW.wait2);btn(RW.off,'off').onclick=()=>setT(null);close();return}
 if(mode==='cal'||(mode==='time'&&!pc&&!R.calendar)){
  if(!CALS)askCalendars();
  if(CALS.st==='wait'){words(RW.finding+(CALS.slow?RW.slow:''));close();return}
  if(CALS.st==='fail'){words(RW.cant+(CALS.problem?' '+CALS.problem:''));btn(RW.again,'again').onclick=()=>{CALS=null;pickRemind(el,x)};close();return}
  words(mkel('b',null,RW.which),RW.which2);
  CALS.names.forEach(n=>{const b=btn(n);b.dataset.cal=n;b.onclick=async()=>{const S2=await post({action:'remind-calendar',calendar:n});if(S2){LAST=S2;pickRemind(el,x,'time')}}});
  close();return}
 if(mode==='time'){words(mkel('b',null,RW.what));
  TIMES.forEach(([v,t])=>{const b=btn(t);b.dataset.t=v;b.onclick=()=>setT(v)});
  const lab=mkel('label','prt',RW.or),inp=document.createElement('input');inp.type='time';inp.value=typed||x.remind_time||R.time||'18:00';lab.appendChild(inp);
  const own=mkel('button','btn o',RW.own);own.type='button';own.dataset.own='';own.onclick=()=>{const v=inp.value;if(v)setT(v.slice(0,5))};lab.appendChild(own);l.appendChild(lab);
  close();return}
 if(x.remind_on&&pc){const t=x.remind_time||R.time,w=(M.waiting||{})[x.id],handed=(M.handed||[]).indexOf(x.id)>=0;
  if(w==='new'||w==='again'){words(RW.pc_new1,mkel('b',null,when(t)),w==='new'?RW.pc_new2:RW.pc_again2);btn(w==='new'?RW.pc_add:RW.pc_add_again,'add',true).onclick=openFiles}
  else if(handed)words(RW.pc_handed1,mkel('b',null,when(t)),RW.pc_handed2);
  else words(RW.pc_new1,mkel('b',null,when(t)),RW.pc_notyet2);
  btn(RW.change,'time');btn(RW.off,'off');
  r.querySelector('[data-m="time"]').onclick=()=>pickRemind(el,x,'time');r.querySelector('[data-m="off"]').onclick=()=>setT(null);close();return}
 if(x.remind_on){words(RW.on1,mkel('b',null,when(x.remind_time||R.time)),RW.on2+(R.calendar||'')+RW.on3);btn(RW.change,'time');btn(RW.off,'off');
  r.querySelector('[data-m="time"]').onclick=()=>pickRemind(el,x,'time');r.querySelector('[data-m="off"]').onclick=()=>setT(null);close();return}
 if(pc&&(M.waiting||{})[x.id]==='off'){words(RW.pc_off+RW.pc_off2);btn(RW.pc_take,'take',true).onclick=openFiles;btn(RW.pc_new_one,'yes');
  r.querySelector('[data-m="yes"]').onclick=()=>pickRemind(el,x,'time');close();return}
 words(pc?RW.pc_ask:RW.ask);btn(RW.yes,'yes',true);btn(RW.no,'no');
 r.querySelector('[data-m="yes"]').onclick=()=>pickRemind(el,x,'time');
 r.querySelector('[data-m="no"]').onclick=()=>{RMODE[x.id]=null;pickRemind(el,x);const b=el.querySelector('[data-r]');if(b)b.setAttribute('aria-expanded','false')};
 close()}
function remindNote(el,x){const n=el.querySelector('.pn');if(!n)return;const M=RM();n.textContent='';
 if(!live||!M.way||!M.problem||M.busy)return;
 n.appendChild(mkel('span',null,(M.way==='file'?RW.pc_trouble:RW.trouble)+' '+M.problem));
 const b=mkel('button','btn o',RW.again);b.type='button';b.dataset.retry='';b.onclick=async()=>{n.textContent='';const S2=await post({action:'remind-sync'});if(S2)render(S2)};n.appendChild(b)}
let RPOLL=null,RFAIL=0;
function watchRemind(){if(!live||RPOLL||!RM().busy)return;
 RPOLL=setTimeout(async()=>{RPOLL=null;
  try{const j=await fetch('/posting/reminding',{cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject());RFAIL=0;
   const was=JSON.stringify(LAST.reminding);LAST.reminding=j;if(JSON.stringify(j)!==was)redrawRemind()}
  catch(e){if(++RFAIL>20){LAST.reminding=Object.assign({},RM(),{busy:false});return}}
  watchRemind()},600)}
if(!live)$('#offline').hidden=false;render(D);
if(new URLSearchParams(location.search).get('try')==='posted'&&D.greens&&D.greens.length)setTimeout(tryPosted,1500);
"""


def on_feed(p, f=None):
    f = f if f is not None else load_feed()
    since = f.get("read_at") if isinstance(f.get("read_at"), str) and f.get("read_at") else None
    floor = (today() - timedelta(days=POSTED_DAYS)).isoformat()
    def shown(x):
        at = x.get("posted_at")
        if x.get("status") != "posted" or not isinstance(at, str) or not at:
            return False
        return at > since if since else at[:10] >= floor
    return sorted((x for x in p["pieces"] if isinstance(x, dict) and shown(x)), key=lambda x: x["posted_at"], reverse=True)


def unpost(p, x, by="claude"):
    if x.get("status") == "green":
        return x
    if x.get("status") != "posted":
        raise ValueError("not a posted post")
    x.pop("posted_at", None)
    x.pop("date", None)
    x.pop("date_by", None)
    set_status(p, x, "green", by=by)
    return x


def state(p):
    schedule(p)
    weeks, n = tank(p)
    def pub(x):
        d = {k: x.get(k) for k in ("id", "shoot_name", "kind", "status", "thumb", "date", "slot", "where", "n")}
        d["remind_on"] = bool(x.get("remind_on"))
        d["remind_time"] = x.get("remind_time") if isinstance(x.get("remind_time"), str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x["remind_time"]) else None
        d["cover"] = x.get("cover") if isinstance(x.get("cover"), str) else None
        d["folder"] = kit_folder(x) or None
        d["role"] = panel_role(x)
        d["reel_name"] = x["reel_name"][:40] if isinstance(x.get("reel_name"), str) and x.get("reel_name") else None
        if x["status"] == "yellow" and x.get("made_at"):
            d["days"] = (today() - date.fromisoformat(x["made_at"][:10])).days
        return d
    if n == 0:
        head = "Nothing ready to post <em>yet.</em>"
    elif weeks is None:
        head = f"{n} piece{'s' if n != 1 else ''} ready to <em>post.</em>"
    elif weeks < 1:
        d = max(1, round(weeks * 7))
        head = f"About {d} day{'s' if d != 1 else ''} of posts <em>ready.</em>"
    else:
        w = round(weeks, 1); w = int(w) if w == int(w) else w
        head = f"About {w} week{'s' if w != 1 else ''} of posts <em>ready.</em>"
    f = load_feed()
    feed = {"handle": f.get("handle"), "read_at": f.get("read_at"),
            "posts": [{k: x.get(k) for k in ("id", "kind", "pinned", "thumb")} for x in f["posts"] if (FEED_THUMBS / f"{x['id']}.jpg").exists()]}
    r = p.get("remind") if isinstance(p.get("remind"), dict) else {}
    remind = {k: r[k] for k in ("calendar", "time") if isinstance(r.get(k), str)}
    return {"today": today().isoformat(), "interval": p.get("interval"), "interval_words": interval_words(p.get("interval")),
            "remind": remind, "reminding": remind_state(),
            "weeks": weeks, "tank_head": head, "tank_line": tank_words(p, (weeks, n)), "feed": feed,
            "greens": [pub(x) for x in greens(p)],
            "posted": [dict(pub(x), posted_at=x["posted_at"]) for x in on_feed(p, f)],
            "yellows": [pub(x) for x in p["pieces"] if x["status"] == "yellow"],
            "reds": [pub(x) for x in p["pieces"] if x["status"] == "red"]}


def page_html(p):
    data = json.dumps(state(p)).replace("</", "<\\/")
    when = today().strftime("%A, %B ") + str(today().day)
    try:
        import ideas_page
        cal_link, cal_css, cal_tail = ideas_page.queue_parts()
    except (Exception, SystemExit) as e:
        say(f"posting page: the calendar's posts couldn't be drawn ({e.__class__.__name__}: {str(e)[:120]})")
        cal_link = cal_css = cal_tail = ""
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(brand.title('Posting queue'))}</title><style>{look.head_css()}{CSS}{cal_css}</style></head><body>"
            f"<div class='wrap'><div class='bar'><a class='homelink' href='/home'><span aria-hidden='true'>&larr;</span><span class='long'>Back to home</span><span class='short'>Home</span></a>{brand.bar()}"
            f"<span class='when'>{html.escape(when)}</span></div>"
            "<header class='head'><span class='eyebrow'>Posting queue</span><h1 id='tankh'></h1><p class='lede' id='tankp'></p>"
            "<div class='tankbar' id='tankbar'><i></i></div><span class='rhythm' id='rhythm'></span>"
            "<p class='offline' id='offline' hidden>This is a saved copy. Ask the Assistant to “show my posting queue” to change things.</p>"
            + cal_link + "</header>" +
            "<section class='sec'><h2>Your Instagram grid, with your new posts in it</h2><p>Newest at the top, like Instagram. The outlined ones are your upcoming posts. Click one to pick the photo it shows. Drag one to a different spot to change the order; the dates update to match.</p>"
            "<div class='gridbox' id='gridbox'><p class='pickhint' id='pickhint' hidden>Click on a post to change the photo it shows in your grid.</p>"
            "<div class='grid' id='grid'></div><div class='pick' id='pick' hidden></div></div><p class='gridnote' id='gridnote'></p></section>"
            +
            "<section class='sec'><h2>Ready to post</h2></section><ul class='list' id='greens'></ul>"
            "<section class='sec'><h2>Still finishing</h2><p>These are made but you're still working on them in CapCut or Canva. Press Ready when one is done.</p></section><ul class='list' id='yellows'></ul>"
            "<section class='sec'><h2>Not started</h2></section><ul class='list' id='reds'></ul>"
            "</div><div class='toast' id='toast'></div>"
            f"<script type='application/json' id='data'>{data}</script><script>{SCRIPT}</script>{cal_tail}</body></html>")


def write_page(p):
    write_whole(PAGE, page_html(p))
    return PAGE


def open_capcut(rec, ok_words=None, button="Open in CapCut"):
    project = (rec.get("reel") or {}).get("project")
    if not project:
        return False, "The reel hasn't been made yet. Say “make the reel” to the Assistant."
    if not (this_computer.MAC or this_computer.WINDOWS):
        return False, "Opening CapCut only works on a Mac or a PC."
    if this_computer.no_windows():
        return True, ""
    capcut = _capcut()
    damaged = unsure = False
    with _CAPCUT_LOCK:
        try:
            ok, why = capcut.open_capcut()
            unsure = bool(getattr(capcut.open_capcut, "unsure", False))
        except Exception as e:
            say(f"open CapCut: the list of reels waiting for CapCut couldn't be used ({e.__class__.__name__}); starting CapCut without it")
            damaged = True
            ok, why = capcut.launch()
            why = capcut.OPENED if ok else f"STOP: {why}."
        slow = bool(getattr(capcut.launch, "slow", False))
        missing = bool(getattr(capcut.launch, "missing", False))
    say(f"open CapCut: {'ok' if ok else 'no'}: {why}")
    if not ok:
        if slow:
            return False, (f"CapCut is taking a while to start on this {this_computer.COMPUTER}. Give it a moment, then "
                           f"click “{project}” in its project list (near the top, newest first).")
        if this_computer.MAC and missing:
            return False, f"CapCut doesn't seem to be installed on this {this_computer.COMPUTER}. It's free from capcut.com."
        where = "the Start menu" if this_computer.WINDOWS else "your Applications folder"
        return False, (f"I couldn't open CapCut on this {this_computer.COMPUTER}. Open it from {where}, then click "
                       f"“{project}” in its project list (near the top, newest first). CapCut is free from capcut.com.")
    words = ok_words or f"CapCut is open. Click “{project}” in its project list (near the top, newest first), style it, and export it from there."
    base = capcut.OPENED
    extra = why[len(base):].strip() if why.startswith(base) else ""
    if extra:
        words += " " + extra
    if damaged:
        return True, words + " If it isn't in the list, tell the Assistant and it'll sort it out."
    try:
        waiting = capcut.waiting()
    except Exception:
        waiting = []
    if waiting and not extra:
        if unsure:
            words += f" If it isn't in the list, {capcut.QUIT} CapCut and tell the Assistant “add my waiting reel”."
        else:
            words += f" If it isn't in the list, {capcut.QUIT} CapCut and press {button} again, and I'll add it."
    return True, words


def _capcut():
    if str(REEL_SCRIPTS) not in sys.path:
        sys.path.append(str(REEL_SCRIPTS))
    saved = list(sys.path)
    try:
        import capcut
    finally:
        sys.path[:] = saved + [x for x in sys.path if x not in saved]
    return capcut


def thumb_wanted(path):
    try:
        decoded = unquote(path, errors="surrogatepass")
    except UnicodeDecodeError:
        decoded = unquote(path)
    parts = decoded.split("/")
    if len(parts) < 3 or parts[0] != "" or parts[1] not in THUMB_FOLDERS:
        return False
    folder, rest = parts[1], parts[2:]
    if len(rest) > THUMB_FOLDERS[folder]:
        return False
    for x in rest:
        if not x or x.startswith(".") or "\\" in x or "\x00" in x:
            return False
        if this_computer.WINDOWS and (":" in x or this_computer.unreserved(x) != x):
            return False
    if Path(rest[-1]).suffix.lower() not in PICTURE_SUFFIXES:
        return False
    base = HOME / folder
    f = base.joinpath(*rest)
    try:
        if f.is_symlink() or f.exists():
            if not f.is_file():
                return False
            f.resolve().relative_to(base.resolve())
    except (OSError, ValueError):
        return False
    return True


OPEN_WORDS = {"Carousel": "Your Carousel folder is open in {app}.", "Stories": "Your Stories folder is open in {app}."}


class _PageWriter:

    def __init__(self, real, owner):
        self.real, self.owner, self.buf = real, owner, None

    def write(self, b):
        if not getattr(self.owner, "_page", False):
            return self.real.write(b)
        if self.buf is None:
            self.buf = bytearray()
        self.buf += b
        return len(b)

    def flush(self):
        if self.buf is None:
            try:
                self.real.flush()
            except (OSError, ValueError):
                pass

    def done(self):
        if self.buf is None:
            return
        data, self.buf = bytes(self.buf), None
        try:
            head, sep, body = data.partition(b"\r\n\r\n")
            if sep and re.search(rb"(?im)^HTTP/\S+ 200", head):
                import topnav
                u = urlsplit(getattr(self.owner, "path", "") or "")
                body = topnav.page(unquote(u.path), u.query, body)
            at = body.rfind(b"</body>")
            csp = re.search(rb"(?im)^content-security-policy:\s*(.*)$", head)
            src = re.search(rb"script-src([^;]*)", csp.group(1)) if csp else None
            inline = bool(csp)
            if sep and at >= 0 and not (src and b"'unsafe-inline'" not in src.group(1)):
                import ideas_page
                tag = ideas_page.note_tag(inline=inline).encode("utf-8")
                body = body[:at] + tag + body[at:]
            if sep:
                head = re.sub(rb"(?im)^(content-length:\s*)\d+", lambda m: m.group(1) + str(len(body)).encode(), head)
                data = head + sep + body
        except Exception:
            pass
        try:
            self.real.write(data)
            self.real.flush()
        except (OSError, ValueError):
            pass


class Handler(SimpleHTTPRequestHandler):
    def send_header(self, keyword, value):
        if keyword.lower() == "content-type" and self.command == "GET" and str(value).lower().startswith("text/html"):
            self._page = True
        super().send_header(keyword, value)

    def handle_one_request(self):
        self._page = False
        real = self.wfile
        w = self.wfile = _PageWriter(real, self)
        try:
            super().handle_one_request()
        finally:
            self.wfile = real
            w.done()

    def ours(self):
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        if host in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        say(f"refused: a request for {urlsplit(self.path).path[:60]!r} named another host ({host[:80]!r})")
        self.send_error(HTTPStatus.FORBIDDEN)
        return False

    def do_HEAD(self):
        if not self.ours():
            return
        if thumb_wanted(urlsplit(self.path).path):
            return super().do_HEAD()
        self.send_error(HTTPStatus.NOT_FOUND)

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND)
        return None

    def do_GET(self):
        if not self.ours():
            return
        path = urlsplit(self.path).path
        if fresh.page_path(path) and fresh.stale() and _start_over(self):
            return
        if path == look.FONT_ROUTE:
            return look.serve_font(self, urlsplit(self.path).query)
        if path in ("", "/"):
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "/home")
            self.end_headers()
            return
        if path in ("/ideas-state", "/calendar-state", "/idea-open", "/calendar", "/calendar-cover",
                    "/put-day.js", "/put-day-state", "/made-posts",
                    "/shoot-ideas", "/ideas-ready", "/ideas-note.js", "/idea-card"):
            import ideas
            return ideas.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/single-ideas", "/single-ideas-state", "/single-idea-open"):
            import single_ideas
            return single_ideas.handle_get(self, path, urlsplit(self.path).query)
        if path == "/posting/panel":
            return self.posting_panel(urlsplit(self.path).query)
        if path == "/posting/calendars":
            return self.posting_calendars()
        if path == "/posting/reminding":
            if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                return self.answer({"ok": False}, HTTPStatus.FORBIDDEN)
            return self.answer(remind_state())
        if path == "/posting.html":
            remind_soon()
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "/calendar?view=grid")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if path == "/home-state":
            import home
            body = home.fingerprint().encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/update":
            import updates
            body = updates.page_html().encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/phone-setup":
            import phone_setup
            body = phone_setup.page_html().encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path in ("/home", "/home.html"):
            import home
            body = home.page_html(urlsplit(self.path).query, start=True).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path in ("/design.html", "/reel.html", "/talking.html") and self.vault_piece_to_library():
            return
        if path in ("/design.html", "/design-state", "/design-font-file", "/design-preview", "/design-queue",
                    "/design-logo"):
            import design
            return design.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/arrange.html", "/arrange-state", "/kit-photo"):
            import arrange
            return arrange.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/reel.html", "/reel-state", "/reel-font", "/reel-job", "/reel-songs", "/reel-footage", "/reel-video",
                    "/reel-strip", "/reel-moment-still", "/reel-song", "/reel-song-wave", "/reel-frame", "/reel-vault-clips", "/reel-vault-photos", "/reel-vault-still"):
            import reel_page
            return reel_page.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/words.html", "/words-state"):
            import words_page
            return words_page.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/talking.html", "/talking-state", "/talking-video"):
            import talking_page
            return talking_page.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/home-sample", "/home-sample-faces"):
            import samples
            return samples.handle_get(self, path, urlsplit(self.path).query)
        if path == "/kit-faces":
            import faces
            return faces.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/wrapped.html", "/wrapped-data", "/wrapped-font"):
            import wrapped
            return wrapped.handle_get(self, path, urlsplit(self.path).query)
        if path.startswith(("/posting-thumbs/", "/feed/", "/queue-thumbs/", "/home-thumbs/")):
            if thumb_wanted(path):
                return super().do_GET()
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if path.startswith("/content/"):
            return self.serve_content(path[len("/content/"):])
        if path in ("/backups", "/make-posts", "/home-data", "/kit-thumb"):
            import home_base
            return home_base.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/post-kits-data", "/kit-cover"):
            import post_kits
            return post_kits.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/name-shoots.html", "/name-shoots-data", "/name-shoots-pic"):
            import name_shoots
            return name_shoots.handle_get(self, path, urlsplit(self.path).query)
        if path == "/about-you":
            import about_you
            return about_you.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/box.js", "/box-thumb", "/box-status", "/single-posts", "/single-posts-data", "/single-cover", "/talk-cover"):
            import new_kit_box
            return new_kit_box.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/make-list", "/make-new-status", "/make-single-status"):
            import create_dialog
            return create_dialog.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/backup-popup", "/backup-job", "/backup-report", "/backup-live", "/backup-pic", "/backup-box"):
            import backup_popup
            return backup_popup.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/backups-data", "/backups-rename-status"):
            import backups_page
            return backups_page.handle_get(self, path, urlsplit(self.path).query)
        if path == "/photo-words-state":
            import photo_words
            return photo_words.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/library", "/library-data", "/library-picks"):
            import library_page
            return library_page.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/vault-add-status", "/vault.html", "/vault-data", "/vault-clip", "/vault-out-photo"):
            import vault_page
            return vault_page.handle_get(self, path, urlsplit(self.path).query)
        if path in ("/open", "/open-home", "/open-drop", "/open-shoot", "/queue-url", "/report-url", "/pick-folder") \
                and (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return self.answer({"ok": False, "words": ""}, HTTPStatus.FORBIDDEN)
        if path == "/open":
            return self.open_kit_folder(urlsplit(self.path).query)
        if path == "/open-home":
            return self.open_home_folder()
        if path == "/open-drop":
            return self.open_home_folder(drop=True)
        if path == "/open-shoot":
            return self.open_shoot(urlsplit(self.path).query)
        if path == "/open-plugins":
            import updates
            return self.answer(updates.open_plugins())
        if path == "/queue-url":
            return self.queue_url()
        if path == "/report-url":
            return self.report_url(urlsplit(self.path).query)
        if path == "/pick-folder":
            return self.pick_folder()
        self.send_error(HTTPStatus.NOT_FOUND)

    def answer(self, obj, code=HTTPStatus.OK):
        out = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(out)

    def posting_panel(self, query):
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return self.answer({"ok": False}, HTTPStatus.FORBIDDEN)
        try:
            ids = parse_qs(query or "", keep_blank_values=True).get("id") or [""]
            pid = ids[0]
            out = panel_for(pid) if 0 < len(pid) <= 200 else None
        except (Exception, SystemExit) as e:
            say(f"posting panel: couldn't answer ({e.__class__.__name__}: {str(e)[:160]})")
            return self.answer({"ok": False}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if out is None:
            return self.answer({"ok": False}, HTTPStatus.NOT_FOUND)
        return self.answer(out)

    def posting_calendars(self):
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return self.answer({"ok": False}, HTTPStatus.FORBIDDEN)
        import reminders as posting_reminders
        try:
            names = calendar_names(fresh_within=3.0)
        except posting_reminders.CalendarProblem as e:
            return self.answer({"ok": False, "problem": str(e)[:200]})
        except Exception as e:
            say(f"posting calendars: couldn't answer ({e.__class__.__name__}: {str(e)[:160]})")
            return self.answer({"ok": False, "problem": ""})
        if not names:
            return self.answer({"ok": False, "problem": "No calendar a reminder could go on was found."})
        return self.answer({"ok": True, "calendars": names})

    def open_home_folder(self, drop=False):
        import finder
        import home_base
        import posts
        h = posts.home()
        cant = None if h else home_base.settings_unreadable()
        if cant:
            return self.answer({"ok": False, "words": cant})
        if not h or not h.is_dir():
            return self.answer({"ok": False, "words": f"There's no {posts.HOME_NAME} folder yet. Ask the Assistant to set one up, or plug in the drive it lives on."})
        if drop:
            h = h / posts.DROP_NAME
            h.mkdir(exist_ok=True)
        ok, why = finder.open_folder(h)
        app = this_computer.FILES_APP
        words = (f"Opened {h.name} in {app}, behind this window. Click {app} in {this_computer.APP_BAR} to see it." if why == "behind"
                 else f"Opened {h.name} in {app}.") if ok else f"Couldn't open {app}. The folder is {h}."
        self.answer({"ok": ok, "words": words})

    def open_shoot(self, query):
        from urllib.parse import parse_qs
        import edit_queue
        sid = parse_qs(query).get("id", [""])[0]
        try:
            s = next((x for x in edit_queue.load()["shoots"] if x["id"] == sid), None)
            ok, words = edit_queue.open_folder(s) if s else (False, "I don't know that shoot.")
        except Exception as e:
            ok, words = False, f"Couldn't open it ({e.__class__.__name__}). Ask the Assistant."
        self.answer({"ok": ok, "words": words})

    def report_url(self, query):
        from urllib.parse import parse_qs
        import edit_queue
        q = parse_qs(query)
        sid = q.get("id", [""])[0]
        try:
            shoots = edit_queue.load()["shoots"]
            if sid == "latest":
                with_report = [x for x in shoots if x.get("studio")]
                s = max(with_report, key=lambda x: x.get("added", "")) if with_report else None
            else:
                s = next((x for x in shoots if x["id"] == sid), None)
            if not s or not s.get("studio"):
                return self.answer({"ok": False, "words": "There's no report for this one. It didn't come from a backup."})
            import home_base
            studio = home_base.records_of_row(s)
            if studio is None or not studio.is_dir():
                drive = this_computer.drive_words(s["studio"]) or "the drive"
                return self.answer({"ok": False, "words": f"Plug in {drive} to see this report."})
            import serve_report
            url = serve_report.report_url(studio)
            if not url:
                return self.answer({"ok": False, "words": "Couldn't open the report. Say \"show me the report\" and the Assistant will."})
            return self.answer({"ok": True, "url": url})
        except Exception as e:
            return self.answer({"ok": False, "words": f"Couldn't open the report ({e.__class__.__name__}). Say \"show me the report\" and the Assistant will."})

    def pick_folder(self):
        import home_base
        import posts
        h = posts.home()
        cant = None if h else home_base.settings_unreadable()
        if cant:
            return self.answer({"ok": False, "words": cant})
        if not h or not h.is_dir():
            return self.answer({"ok": False, "words": f"There's no {posts.HOME_NAME} folder yet. Ask the Assistant to set one up."})
        if not (this_computer.MAC or this_computer.WINDOWS):
            return self.answer({"ok": False, "words": "Drag the folder of finished photos into Drop a shoot here instead."})
        if this_computer.WINDOWS:
            no_window = ("The folder window didn't open. Tell the Assistant which folder your finished photos are in (you can copy its "
                         f"address from the top of its {this_computer.FILES_APP} window), and it'll copy the photos for you.")
        else:
            no_window = f"The folder window didn't open. Drag the folder into Drop a shoot here instead (hold the {this_computer.COPY_KEY} key so it copies)."
        folder, why = this_computer.pick_folder("Pick the folder your finished photos are in. The Assistant copies the photos; nothing is moved.")
        if not folder:
            return self.answer({"ok": False, "words": "No folder chosen." if why == "cancelled" else no_window})
        got = posts.bring(h, folder)
        if not got:
            import studio_file
            return self.answer({"ok": False, "words": studio_file.own_disk_full() or "Something stopped the copy. Tell the Assistant and it'll sort it out."})
        copied, skipped, dest = got
        left = ", ".join(posts.plural(n, k) for k, n in sorted(skipped.items()))
        label = Path(folder).name
        if not label and this_computer.WINDOWS:
            label = folder.rstrip("\\/")
        words = (f"Copied {copied} finished photo{'s' if copied != 1 else ''} from {label}. Your originals weren't moved." if copied
                 else f"No finished photos (JPEGs) in {label}.") + (f" Left behind: {left}." if left else "")
        say(f"pick-folder: {folder} -> {copied} copied, skipped {skipped}")
        self.answer({"ok": bool(copied), "words": words, "copied": copied})

    def queue_url(self):
        import serve_report
        u = serve_report.queue_url()
        self.answer({"url": u, "words": None if u else "Ask the Assistant: show my editing queue"})

    def open_kit_folder(self, query):
        from urllib.parse import parse_qs
        import finder
        import posts
        import kit as kit_mod
        q = parse_qs(query)
        kit_name, sub = q.get("kit", [""])[0], q.get("sub", [""])[0]
        h = posts.home()
        ok, words = False, "That isn't a folder this kit names."
        none = False
        content = (h / posts.CONTENT_NAME).resolve() if h else None
        named = (kit_name and "\x00" not in kit_name and "/" not in kit_name and not kit_name.startswith(".")
                 and not (this_computer.WINDOWS and ("\\" in kit_name or ":" in kit_name
                                                     or this_computer.unreserved(kit_name) != kit_name)))
        try:
            kd = (content / kit_name).resolve() if content and named else None
        except (OSError, ValueError):
            kd = None
        if kd and content in kd.parents and kd.is_dir():
            if sub == "CapCut":
                ok, words = open_capcut(kit_mod.load_rec(kd), ok_words=_capcut().OPEN_WORDS)
                target = None
            elif sub == "":
                target = kd
            elif sub == "Photos":
                target = kit_mod.photos_dir(kd)
            elif sub in ("Singles", "Carousel", "Stories", "Covers"):
                target = kd / sub
            else:
                target = None
            if target is None:
                pass
            elif not target.is_dir():
                none = sub != "Photos"
                points = sub == "Photos" and kit_mod.is_pointing(kd)
                ok, words = False, f"There's no {sub or 'kit'} folder yet." if none else "The photos folder isn't there right now. Is the drive plugged in?"
                if points:
                    import kit_points
                    words = kit_points.WORDS["open_photos"]
            else:
                ok, why = finder.open_folder(target)
                name = target.name
                app = this_computer.FILES_APP
                opened = OPEN_WORDS[sub].format(app=app) if sub in OPEN_WORDS else f"Opened {name} in {app}."
                words = (opened + f" It's behind this window: click {app} in {this_computer.APP_BAR} to see it." if why == "behind"
                         else opened) if ok else f"Couldn't open {app}. The folder is {target}. ({why})"
                if ok and sub == "" and kit_mod.is_pointing(kd):
                    import kit_points
                    words += kit_points.WORDS["open_kit"]
        elif h is None or not content.is_dir():
            words = f"The {posts.HOME_NAME} folder isn't there right now. Is the drive plugged in?"
        say(f"open asked: {kit_name} / {sub or '(kit)'} -> {'ok' if ok else 'no'}: {words}")
        out = json.dumps(dict({"ok": ok, "words": words}, **({"why": "none"} if none else {}))).encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(out)

    def serve_content(self, rel):
        import mimetypes
        from urllib.parse import unquote
        try:
            import posts
            h = posts.home()
        except Exception:
            h = None
        parts = unquote(rel).split("/")
        ok = bool(h) and len(parts) in (2, 3) and all(x and not x.startswith(".") and "\\" not in x and "\x00" not in x for x in parts)
        if ok and this_computer.WINDOWS:
            ok = not any(":" in x for x in parts)
        if ok and len(parts) == 2:
            ok = parts[1] in KIT_OWN_FILES
        elif ok:
            ok = parts[1] in KIT_PIECE_FOLDERS and Path(parts[2]).suffix.lower() in (".jpg", ".jpeg", ".png")
        if not ok:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if parts[1] == "Post kit.html":
            return self.serve_kit_page(parts[0])
        content = h / posts.CONTENT_NAME
        kit = content / parts[0]
        f = kit.joinpath(*parts[1:])
        if len(parts) == 2 and not f.is_file():
            f = kit / ".kit" / parts[1]
        try:
            inside = not kit.is_symlink() and f.is_file()
            if inside:
                f.resolve().relative_to(content.resolve())
        except (OSError, ValueError):
            inside = False
        if not inside:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        data = f.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def vault_piece_to_library(self):
        if os.environ.get("STUDIO_VAULT_PIECES_FOR_TESTS"):
            return False
        try:
            import arrange
            import single_posts
            query = urlsplit(self.path).query
            name = (parse_qs(query).get("kit") or [""])[0]
            kit = arrange.kit_by_name(name) if name else None
            if kit is None or not to_library(kit):
                return False
            page = urlsplit(self.path).path[1:].split(".")[0]
            if single_posts.vault_page_is_a_post(kit, page, query):
                return False
        except Exception:
            return False
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", "/library")
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return True

    def serve_kit_page(self, name):
        import arrange
        import kit as kit_mod
        kit = arrange.kit_by_name(name)
        body, code = None, HTTPStatus.OK
        if kit is not None and to_library(kit):
            self.send_response(HTTPStatus.SEE_OTHER)
            self.send_header("Location", "/library")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if kit is None:
            body, code = kit_mod.unreachable_html(), HTTPStatus.NOT_FOUND
        else:
            try:
                body, need = kit_mod.page_for_server(kit)
                if need:
                    arrange.start_previews(kit)
                import photo_words
                photo_words.opened(kit)
            except Exception as e:
                try:
                    body = kit_mod.page_path(kit).read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    body = None
                if body is None or kit_mod.PAGE_MARK not in body:
                    say(f"kit page: couldn't build {name!r} ({e.__class__.__name__}: {str(e)[:160]}); no saved copy of today's page, so saying so")
                    body, code = kit_mod.unreachable_html(arrange.trouble_words(e, kit_mod.OUR_KIT_WORDS["cant_build"])), HTTPStatus.INTERNAL_SERVER_ERROR
                else:
                    say(f"kit page: couldn't build {name!r} ({e.__class__.__name__}: {str(e)[:160]}); sending the saved copy")
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def cors(self):
        origin = self.headers.get("Origin", "")
        if origin in FEED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def do_OPTIONS(self):
        if not self.ours():
            return
        if urlsplit(self.path).path == "/feed":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.cors()
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path in ("/design", "/design-new", "/design-template", "/design-brand", "/design-font", "/design-slide", "/design-commit",
                    "/design-preview", "/design-asked", "/design-photos",
                    "/design-logo"):
            import design
            return design.handle_post(self, path, urlsplit(self.path).query)
        if path == "/ideas":
            import ideas
            return ideas.handle_post(self, path, urlsplit(self.path).query)
        if path == "/arrange":
            import arrange
            return arrange.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/reel-save", "/reel-open", "/reel-make", "/reel-capcut", "/reel-moment", "/reel-version", "/reel-song-remove", "/reel-preview", "/reel-video", "/reel-song-bring", "/reel-song-trim", "/reel-song-list", "/reel-frame",
                    "/reel-showing", "/reel-editing"):
            import reel_page
            return reel_page.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/words-save", "/words-carry", "/words-rhythm", "/words-queue", "/words-open"):
            import words_page
            return words_page.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/talking-open", "/talking-start", "/talking-save", "/talking-make", "/talking-version", "/talking-capcut",
                    "/talking-choose", "/talking-autoplace", "/talking-drop", "/talking-libadd"):
            import talking_page
            return talking_page.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/share-image", "/share-open"):
            import wrapped
            return wrapped.handle_post(self, path, urlsplit(self.path).query)
        if path == "/home-recap":
            import home
            return home.handle_post(self, path, urlsplit(self.path).query)
        if path == "/kit-archive":
            import home_base
            return home_base.handle_post(self, path, urlsplit(self.path).query)
        if path == "/kit-rename":
            import post_kits
            return post_kits.handle_post(self, path, urlsplit(self.path).query)
        if path == "/name-shoots-save":
            import name_shoots
            return name_shoots.handle_post(self, path, urlsplit(self.path).query)
        if path == "/single-ideas":
            import single_ideas
            return single_ideas.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/library-make", "/single-library-add", "/single-empty"):
            import library_page
            return library_page.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/about-you-save", "/about-you-later", "/about-you-done"):
            import about_you
            return about_you.handle_post(self, path, urlsplit(self.path).query)
        if path == "/first-time":
            import first_time
            return first_time.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/box-open", "/box-choose", "/box-drop-start", "/box-drop", "/box-make", "/single-rename", "/single-open", "/single-archive", "/box-library"):
            import new_kit_box
            return new_kit_box.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/make-new", "/make-new-name", "/make-vault", "/make-single"):
            import create_dialog
            return create_dialog.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/backup-folders", "/backup-folder-new", "/backup-pick", "/backup-naming", "/backup-start", "/backup-again", "/backup-open"):
            import backup_popup
            return backup_popup.handle_post(self, path, urlsplit(self.path).query)
        if path == "/backups-rename":
            import backups_page
            return backups_page.handle_post(self, path, urlsplit(self.path).query)
        if path in ("/vault-open", "/vault-add", "/vault-clips", "/vault-remove", "/vault-ask", "/vault-keep"):
            import vault_page
            return vault_page.handle_post(self, path, urlsplit(self.path).query)
        if not self.ours():
            return
        if path == "/feed":
            return self.post_feed()
        if path == "/clicked":
            import home
            try:
                n = int(self.headers.get("Content-Length", "0"))
                item = json.loads(self.rfile.read(n) or b"{}").get("item")
                with _CLICK_LOCK:
                    ok = home.record_click(item)
            except (ValueError, TypeError, AttributeError):
                ok = False
            except OSError as e:
                say(f"clicked: couldn't save the record ({e.__class__.__name__})")
                ok = False
            return self.answer({"ok": ok})
        if path != "/posting":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        import arrange
        port = self.server.server_address[1]
        origin = self.headers.get("Origin")
        if ((origin is not None and origin.strip().lower() not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"))
                or (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"):
            say(f"refused: a press on the posting page from another page ({str(origin)[:80]!r})")
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 <= n <= POST_CAP:
                self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("not a press")
            cover = None
            if body.get("action") == "cover":
                pid, rel = body.get("id"), body.get("rel")
                if not isinstance(pid, str) or not isinstance(rel, str):
                    raise ValueError("not a press")
                cover = (pid, rel, cover_tile(pid, rel))
            act = body.get("action")
            more, names = {}, None
            follow = False
            back = None
            if act in REMIND_ACTS:
                import reminders as posting_reminders
                if act == "remind-calendar":
                    if not isinstance(body.get("calendar"), str):
                        raise ValueError("no such calendar")
                    try:
                        names = calendar_names(fresh_within=600.0)
                    except posting_reminders.CalendarProblem:
                        raise ValueError("no such calendar")
                elif act == "remind":
                    if not isinstance(body.get("id"), str) or not (body.get("time") is None or isinstance(body.get("time"), str)):
                        raise ValueError("not a press")
                elif act == "remind-open":
                    got = posting_reminders.open_waiting(remind_backend())
                    more = {"opened": len(got.get("opened") or []), "open_problem": got.get("problem") or None}
                    if got.get("detail"):
                        _remind_log(got["detail"])
                elif act == "remind-sync":
                    remind_soon()
            with CAL_AND_QUEUE_LOCK if act == "remind" else queue_lock():
                p = load()
                if act == "handle":
                    save_handle(body.get("handle"))
                    out = json.dumps(state(p)).encode()
                    p = None
                elif act in ("remind-open", "remind-sync"):
                    out = json.dumps(dict(state(p), **more)).encode()
                    p = None
                elif act in ("ready", "unready", "posted", "skip", "unposted"):
                    x = next(y for y in p["pieces"] if y["id"] == body.get("id"))
                    if act == "unposted":
                        unpost(p, x, by="page")
                        back = x["id"]
                    else:
                        set_status(p, x, {"ready": "green", "unready": "yellow", "posted": "posted", "skip": "skipped"}[act], by="page")
                    follow = act in ("ready", "unposted")
                elif act == "cover":
                    x = next(y for y in p["pieces"] if y["id"] == cover[0])
                    if x.get("status") != "green":
                        raise ValueError("not an upcoming post")
                    x["thumb"], x["cover"] = cover[2], cover[1]
                elif act == "remind":
                    posting_reminders.set_reminder(p, body["id"], body.get("time"))
                elif act == "remind-calendar":
                    posting_reminders.set_calendar(p, body["calendar"], backend=_Known(names))
                elif act == "order":
                    ids = [str(i) for i in body.get("ids", [])]
                    hint = body.get("moved")
                    moved = reorder(p, ids, hint if isinstance(hint, str) else None)
                    if not moved:
                        out = json.dumps(state(p)).encode()
                        p = None
                    else:
                        follow = moved
                else:
                    raise ValueError(act)
                if p is not None:
                    schedule(p)
                    save(p)
                    if act == "remind":
                        import ideas
                        ideas.piece_reminds(p, body["id"])
                    write_page(p)
                    out = json.dumps(state(p)).encode()
            if back:
                import ideas
                ideas.unposted_piece(back)
            if follow:
                if isinstance(follow, list):
                    follow_calendar(None, only=follow)
                else:
                    follow_calendar(p)
        except (StopIteration, ValueError, TypeError) as e:
            self.send_error(HTTPStatus.BAD_REQUEST, str(e)[:200])
            return
        except (OSError, arrange.Busy, SystemExit) as e:
            say(f"posting: couldn't save the posting queue ({e.__class__.__name__}: {str(e)[:160]})")
            self.send_error(HTTPStatus.SERVICE_UNAVAILABLE, "The posting queue couldn't be saved just now")
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def post_feed(self):
        out, code = {}, HTTPStatus.OK
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 6_000_000:
                raise ValueError("too big")
            body = json.loads(self.rfile.read(n) or b"{}")
            f = import_feed(body.get("tiles"), handle=body.get("handle"), avatar=body.get("avatar"))
            write_page(load())
            out = {"ok": True, "posts": len(f["posts"]), "handle": f.get("handle")}
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            out, code = {"ok": False, "error": "nothing usable in what the page sent"}, HTTPStatus.BAD_REQUEST
            say(f"(feed refused: {str(e)[:300]})")
        data = json.dumps(out).encode()
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


def serve(port):
    global _SERVING
    if os.environ.get("REMINDERS_BACKEND", "").strip().lower() == "pretend":
        import reminders as posting_reminders
        if posting_reminders.pretend_config() is None:
            sys.exit("STOP: " + posting_reminders.PRETEND_ONLY)
    HOME.mkdir(parents=True, exist_ok=True)
    _SERVING = True
    for pt in range(port, port + 20):
        try:
            srv = fresh.Server(("127.0.0.1", pt), partial(Handler, directory=str(HOME)))
            break
        except OSError:
            continue
    else:
        sys.exit(f"STOP: no free port between {port} and {port + 19}.")
    url = f"http://127.0.0.1:{pt}/posting.html"
    (HOME / "posting-url.txt").write_text(url, encoding="utf-8")
    print(f"Posting queue: {url}", flush=True)
    remind_soon()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


OFF_CAL = "off_cal"


def set_status(p, x, status, by="claude", where=None):
    old = x["status"]
    x["status"] = status
    x.pop(OFF_CAL, None)
    if status == "yellow":
        x.setdefault("made_at", now())
        if where:
            x["where"] = where
        x.pop("slot", None); x.pop("date", None); x.pop("date_by", None)
    elif status == "green":
        x["green_at"] = now()
        if "slot" not in x or old != "green":
            x["slot"] = max((y.get("slot", 0) for y in p["pieces"] if y["status"] == "green" and y is not x), default=0) + 1
        try:
            import ideas
            day = ideas.day_for_piece(x)
            if day:
                x["date"] = day
                x["date_by"] = "calendar"
        except (Exception, SystemExit):
            pass
    elif status == "posted":
        x["posted_at"] = now()
        x.pop("slot", None)
    elif status in ("red", "skipped"):
        x.pop("slot", None); x.pop("date", None); x.pop("date_by", None)
    x["changed_by"] = by
    renumber(p)
    schedule(p)


def show(p):
    schedule(p)
    say(tank_words(p))
    g = greens(p)
    if g:
        say("Ready to post, in order:")
        for x in g:
            say(f"  {x['slot']}. {piece_name(x)}" + (f", {nice_day(x['date'])}" if x.get("date") else ""))
    y = [x for x in p["pieces"] if x["status"] == "yellow"]
    if y:
        say("In progress:")
        for x in y:
            days = (today() - date.fromisoformat(x["made_at"][:10])).days if x.get("made_at") else None
            say(f"  {piece_name(x)}" + (f" ({x['where']})" if x.get("where") else "") + (f", {days} days" if days is not None else ""))
    r = [x for x in p["pieces"] if x["status"] == "red"]
    if r:
        say("Not started: " + ", ".join(piece_name(x) for x in r))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("interval"); i.add_argument("text", nargs="?")
    a_ = sub.add_parser("add"); a_.add_argument("--shoot"); a_.add_argument("--kit"); a_.add_argument("--kinds", default="reel,carousel")
    m = sub.add_parser("made"); m.add_argument("piece"); m.add_argument("--where")
    for c in ("ready", "unready", "posted", "skip"):
        sp = sub.add_parser(c)
        sp.add_argument("piece")
        if c == "ready":
            sp.add_argument("--reel", help="which of the shoot's reels, by name (a shoot with more than one reel)")
    up = sub.add_parser("unposted"); up.add_argument("piece")
    mv = sub.add_parser("move"); mv.add_argument("piece"); mv.add_argument("--to", type=int, required=True)
    sub.add_parser("list"); sub.add_parser("tank"); sub.add_parser("page")
    r = sub.add_parser("reminders"); r.add_argument("--mark", action="store_true")
    s = sub.add_parser("serve"); s.add_argument("--port", type=int, default=8790)
    sub.add_parser("set-aside", help="on their yes only: keep a damaged posting queue aside and start a new one")
    sub.add_parser("remind-sync")
    fd = sub.add_parser("feed"); fd.add_argument("--handle"); fd.add_argument("--import", dest="import_file"); fd.add_argument("--clear", action="store_true")
    gs = sub.add_parser("grab-script"); gs.add_argument("--port", type=int)
    a = ap.parse_args()
    if a.cmd == "remind-sync":
        res = remind_once(wait=REMIND_WAIT)
        for line in res.get("did") or []:
            say(line)
        if res.get("note"):
            say(res["note"])
        return 1 if res.get("problem") else 0
    if a.cmd == "serve":
        serve(a.port); return 0
    if a.cmd == "set-aside":
        return set_aside()
    if a.cmd not in ("feed", "grab-script"):
        after = []
        try:
            with queue_lock():
                p, how = _read_queue()
                if how == "damaged":
                    say(f"STOP: {PFILE} could not be read. Nothing changed.")
                    say(OUR_RECORD_WORDS["way_on"])
                    return 1
                if how == "prev":
                    say(f"({OUR_RECORD_WORDS['prev']})")
                rc = _command(a, load(), after)
        except QueueBusy:
            say("STOP: the posting queue is busy with something else right now. Nothing changed. Try again in a moment.")
            return 1
        for fn in after:
            fn()
        return rc
    try:
        p = load()
    except QueueBusy:
        say("STOP: the posting queue is busy with something else right now. Nothing changed. Try again in a moment.")
        return 1

    if a.cmd == "feed":
        f = load_feed()
        if a.clear:
            for p_ in FEED_THUMBS.glob("*.jpg"):
                (FEED_THUMBS / "older").mkdir(parents=True, exist_ok=True)
                this_computer.replace(p_, FEED_THUMBS / "older" / p_.name)
            save_feed({"handle": a.handle or f.get("handle"), "read_at": None, "posts": []})
            write_page(p)
            say("Forgot your grid. The page shows placeholders again until it's read once more.")
            return 0
        if a.import_file:
            try:
                body = json.loads(Path(a.import_file).read_bytes())
                if isinstance(body, str):
                    body = json.loads(body)
            except FileNotFoundError:
                say(f"STOP: there's no file at {a.import_file}. Nothing changed.")
                return 1
            except (OSError, ValueError) as e:
                say(f"STOP: that file isn't the list the snippet returned ({e.__class__.__name__}). Nothing changed.")
                return 1
            tiles = body.get("tiles") if isinstance(body, dict) else body
            try:
                f = import_feed(tiles, handle=a.handle or (body.get("handle") if isinstance(body, dict) else None),
                                avatar=body.get("avatar") if isinstance(body, dict) else None)
            except ValueError as e:
                say(f"STOP: nothing usable in that file ({e}).")
                return 1
            write_page(p)
            say(feed_words(f))
            return 0
        if a.handle:
            try:
                save_handle(a.handle)
            except ValueError:
                say(f"STOP: {a.handle} isn't a name Instagram could have. Nothing changed.")
                return 1
            except OSError as e:
                say(f"STOP: that couldn't be saved ({e}). Nothing changed.")
                return 1
            f = load_feed()
            say(f"Your Instagram is @{f['handle']}. " + feed_words(f))
            return 0
        say(feed_words(f))
        return 0
    if a.cmd == "grab-script":
        say(grab_script(a.port))
        return 0


def _command(a, p, after):
    if a.cmd == "interval":
        if not a.text:
            say(interval_words(p.get("interval")))
            return 0
        v = parse_interval(a.text)
        if v is None:
            say(f"STOP: I couldn't turn \"{a.text}\" into a rhythm. Try \"3 a week\", \"every other day\", or \"daily\".")
            return 1
        if p.get("interval") == v:
            say(f"Posting {interval_words(v)}. " + tank_words(p))
            return 0
        p["interval"] = v
        schedule(p, reflow=True); save(p); write_page(p)
        say(f"Posting {interval_words(v)}. " + tank_words(p))
        after.append(lambda: follow_calendar(p))
        after.append(calendar_in_step)
        return 0
    if a.cmd == "add" and a.kit:
        import kit as kit_mod
        kd = kit_mod.find_kit(a.kit)
        pieces = add_for_kit(p, kd)
        schedule(p); save(p); write_page(p)
        say(f"{pieces[0]['shoot_name']}: {len(pieces)} pieces in the posting queue (" + ", ".join(f"{x['kind']}{' ' + str(x['n']) if x.get('n') else ''}{' (' + x['reel_name'] + ')' if x.get('reel_name') else ''}: {x['status']}" for x in pieces) + ").")
        after.append(calendar_in_step)
        return 0
    if a.cmd == "add":
        if not a.shoot:
            say("STOP: say which (--shoot <words> or --kit <words>).")
            return 1
        shoot = queue_shoot(a.shoot)
        kinds = [k.strip() for k in a.kinds.split(",") if k.strip() in KINDS]
        made = add_for_shoot(p, shoot, kinds)
        save(p); write_page(p)
        say(f"{shoot['name']}: {len(made)} piece{'s' if len(made) != 1 else ''} waiting to be made ({', '.join(kinds)})." if made else f"{shoot['name']} is already in the posting queue.")
        return 0
    if a.cmd == "made":
        multi = several_reels_kit(p, a.piece) if "reel" in re.split(r"[^a-z0-9]+", a.piece.lower()) else None
        if multi is not None:
            got = add_for_kit(p, multi)
            schedule(p); save(p); write_page(p)
            say(f"{got[0]['shoot_name']} has more than one reel: each reel's place in the posting queue is up to date. "
                "To put one in line, say which: ready \"<shoot> reel\" --reel \"<reel name>\".")
            after.append(calendar_in_step)
            return 0
        x = find(p, a.piece)
        if x["status"] in ("green", "posted"):
            if a.where and x.get("where") != a.where:
                x["where"] = a.where
                save(p); write_page(p)
            say(f"{piece_name(x)}: still {'ready to post' if x['status'] == 'green' else 'posted'}.")
            return 0
        set_status(p, x, "yellow", where=a.where)
        save(p); write_page(p)
        say(f"{piece_name(x)}: in progress. Say \"the {piece_name(x)} is ready\" when it's finished.")
        after.append(calendar_in_step)
        return 0
    if a.cmd in ("ready", "unready", "posted", "skip"):
        x = reel_piece_for(p, a.piece, a.reel) if a.cmd == "ready" and getattr(a, "reel", None) else find(p, a.piece)
        if a.cmd in ("ready", "posted") and not getattr(a, "reel", None):
            stop = meant_on_calendar(x, a.piece, a.cmd)
            if stop:
                say(stop)
                return 1
        set_status(p, x, {"ready": "green", "unready": "yellow", "posted": "posted", "skip": "skipped"}[a.cmd])
        save(p); write_page(p)
        if a.cmd == "ready":
            say(f"{piece_name(x)}: ready to post" + (f", down for {nice_day(x['date'])}" if x.get("date") else "") + ". " + tank_words(p))
        elif a.cmd == "posted":
            say(f"{piece_name(x)}: posted. " + tank_words(p))
        else:
            say(f"{piece_name(x)}: {'back to in progress' if a.cmd == 'unready' else 'skipped'}.")
        if a.cmd == "ready":
            after.append(lambda: follow_calendar(p))
        after.append(calendar_in_step)
        return 0
    if a.cmd == "unposted":
        x = find(p, a.piece, statuses=("posted",))
        unpost(p, x)
        save(p); write_page(p)
        say(f"{piece_name(x)}: back in your queue, ready to post" + (f", down for {nice_day(x['date'])}" if x.get("date") else "") + ". " + tank_words(p))
        pid = x["id"]
        after.append(lambda: __import__("ideas").unposted_piece(pid))
        after.append(lambda: follow_calendar(p))
        after.append(calendar_in_step)
        return 0
    if a.cmd == "move":
        x = find(p, a.piece, statuses=("green",))
        g = greens(p); g.remove(x); g.insert(max(0, min(a.to - 1, len(g))), x)
        moved = reorder(p, [y["id"] for y in g], x["id"])
        if not moved:
            say(f"{piece_name(x)} is already {x['slot']} in line" + (f", down for {nice_day(x['date'])}." if x.get("date") else "."))
            return 0
        schedule(p); save(p); write_page(p)
        say(f"{piece_name(x)} is now {x['slot']} in line, down for {nice_day(x['date'])}." if x.get("date") else f"{piece_name(x)} is now {x['slot']} in line.")
        after.append(lambda: follow_calendar(None, only=moved))
        after.append(calendar_in_step)
        return 0
    if a.cmd == "list":
        show(p); return 0
    if a.cmd == "tank":
        schedule(p); say(tank_words(p)); return 0
    if a.cmd == "reminders":
        schedule(p)
        for line in reminders(p, a.mark):
            say(line)
        if a.mark:
            save(p)
        return 0
    if a.cmd == "page":
        say(str(write_page(p))); return 0
    if a.cmd != "serve":
        fresh.announce()
    return 0


if __name__ == "__main__":
    sys.exit(main())
