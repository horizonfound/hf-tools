#!/usr/bin/env python3
"""Arranging a post kit's photos on a page: which photos are in the reel or the carousel, and in what order."""
import argparse
import contextlib
import errno
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
import kit as kit_mod
import pictures
import posts
import record_file

this_computer.utf8_output()

fcntl = True

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
WAITING = HOME / "arrange-waiting.json"
LOG = HOME / "arrange.log"

SIZES = {"s": 520, "l": 1600, "x": 2400, "xx": 4320}
QUALITY = {520: "82", 1600: "86", 2400: "90", 4320: "92"}
PIECES = ("reel", "carousel")
LIMITS = {"reel": {"min": 2, "max": 60, "best": [8, 14]},
          "carousel": {"min": 2, "max": 20, "best": [5, 8]}}
MARKS = ("", "+", "-")
POST_CAP = 65536
DRAIN_CAP = 1_048_576
KEEP_EARLIER = 5
KEEP_WAITING = 30
LOCK_WAIT = 10.0
BODY_WAIT = 15
PAGE_ID = re.compile(r"[A-Za-z0-9]{6,40}")
ORIGIN_ENFORCED = True

CANT_FIND = "I can't find that shoot's posts. Is the drive plugged in?"
SINGLE_NO_PHOTOS = "This single post is one video and has no photos yet, so there is nothing to lay out here."


def single_without_photos(kit):
    try:
        return kit_mod.is_single(kit_mod.load_rec(kit)) and not sheet_rows(kit)
    except (OSError, ValueError):
        return False


def not_ready_words(kit, start=True):
    import kit_ready
    return kit_ready.words(kit, start)
CANT_REACH = "Could not reach the Assistant. Tell the Assistant in the chat instead."
PHOTOS_CHANGED = "The photos in this shoot changed since this page opened."
NEWER = "This order was changed somewhere else. Here's the newest."
NOT_UNDERSTOOD = "That didn't arrive the way it should have. Reload the page and try again."
OUR_WORDS = {
    "order_unread": ("STOP: this shoot's saved order can't be read right now, so nothing was changed and nothing was "
                     "saved over it. Try again in a moment. (The order is kept in {file}.)"),
    "order_damaged": ("(This shoot's saved order is damaged and can't be read, so the order starts again from the photos "
                      "that were picked. If they had moved photos on the page, they will need to do it again. The file is "
                      "kept as it is, as {file}.)"),
}
TOO_MANY = {"reel": "A reel holds up to 60 photos. Take one out first.",
            "carousel": "Instagram allows up to 20. Take one out first."}
MAKING = "Making your slides..."
ALREADY_MAKING = "Your slides are already being made. One moment."
IN_ORDER = "Your slides are already in this order."
LEFT_AS_WAS = "Your Carousel folder was left as it was."
NOT_FINISHED = "Couldn't finish changing your slides. Nothing was lost. Tell the Assistant and it'll sort it out."
IN_THE_WAY = "Couldn't make the slides: a file in your Carousel folder has a name one of the new slides needs. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out."
JOB_STOPPED = "Making your slides was interrupted. Press \"I'm happy with this order\" again and it will finish."
JOB_BOOT = 20.0
JOB_OLD = 300.0
JOB_LOOPS = 6
LATER_WAITS = (2.0, 4.0)
FULL_BYTES = 50_000_000
CHILD_LOG = "ASSISTANT_ARRANGE_OWN_LOG"

_LOCK = threading.RLock()
_held = {}
_children = {}
_logged = set()


class Busy(Exception):
    pass


class Unreadable(Busy):
    def __init__(self, path):
        self.path = Path(path)
        super().__init__(f"{self.path.name} could not be read")


@contextlib.contextmanager
def locked(lock_file):
    with _LOCK:
        key = str(lock_file)
        ent = _held.get(key)
        if ent is not None:
            ent[1] += 1
            try:
                yield
            finally:
                ent[1] -= 1
            return
        f = None
        if fcntl is not None:
            try:
                make_folder(lock_file.parent)
                f = open(lock_file, "a", encoding="utf-8")
            except OSError:
                f = None
            end = time.time() + LOCK_WAIT
            while f is not None:
                got = this_computer.try_lock(f)
                if got:
                    break
                if got is None:
                    f.close()
                    f = None
                    break
                if time.time() > end:
                    f.close()
                    raise Busy(f"{lock_file.name} was held for more than {LOCK_WAIT:.0f} s")
                time.sleep(0.02)
        _held[key] = [f, 1]
        try:
            yield
        finally:
            _held.pop(key, None)
            if f is not None:
                this_computer.unlock(f)
                f.close()


def make_folder(folder):
    folder = Path(folder)
    parts = folder.parts
    if ".kit" not in parts:
        folder.mkdir(parents=True, exist_ok=True)
        return
    i = parts.index(".kit")
    d = Path(*parts[:i])
    for part in parts[i:]:
        d = d / part
        d.mkdir(exist_ok=True)


def kit_lock(kit):
    return kit / ".kit" / "arrange.lock"


WAITING_LOCK = HOME / "arrange-waiting.lock"


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def log(line):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{now_iso()} {line}\n")
    except OSError:
        pass


def write_whole(path, obj):
    make_folder(path.parent)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def kit_by_name(name):
    try:
        if not isinstance(name, str) or not 1 <= len(name) <= 200:
            return None
        if "/" in name or "\\" in name or "\x00" in name or name.startswith("."):
            return None
        h = posts.home()
        if not h:
            return None
        content = h / posts.CONTENT_NAME
        hits = [e for e in os.listdir(content) if _nfc(e) == _nfc(name)]
        if len(hits) != 1:
            return None
        k = content / hits[0]
        if k.is_symlink() or not k.is_dir():
            return None
        if not (k / ".kit" / "kit.json").is_file():
            return None
        return k
    except (Exception, SystemExit):
        return None


def sheet_rows(kit):
    try:
        d = json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))
        out = []
        for x in d.get("photos", []):
            if isinstance(x, dict) and type(x.get("n")) is int and x["n"] >= 1 and isinstance(x.get("file"), str) and x["file"]:
                out.append(x)
        return out
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def sheet_stamp(kit):
    try:
        return hashlib.sha1((kit / ".kit" / "sheet.json").read_bytes()).hexdigest()[:12]
    except OSError:
        return ""


def photo_path(kit, rec, row):
    try:
        name = Path(row["file"]).name
        if not name or name.startswith("."):
            return None
        if isinstance(row.get("kit"), str):
            import vault
            p = vault.row_file(kit, row)
            return p if p is not None and p.is_file() else None
        if isinstance(row.get("kp"), str):
            import kit_points
            p = kit_points.row_file(kit, row)
            return p if p is not None and p.is_file() else None
        p = kit_mod.photos_dir(kit, rec) / name
        return p if p.is_file() else None
    except (OSError, KeyError, TypeError, ValueError):
        return None


def photo_name(row):
    return Path(row["file"]).name


def photo_key(row):
    if isinstance(row.get("kit"), str) and row["kit"]:
        return f"{row['kit']}#{row.get('src')}/{photo_name(row)}"
    if isinstance(row.get("kit"), str) and isinstance(row.get("pt"), str) and row["pt"]:
        return f"pt:{row['pt']}/{photo_name(row)}"
    if isinstance(row.get("kp"), str) and row["kp"]:
        return f"kp:{row['kp']}/{photo_name(row)}"
    return photo_name(row)


def previews_dir(kit):
    return kit / ".kit" / "previews"


def _name6(name):
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:6]


def _key(src):
    st = src.stat()
    return f"{_name6(src.name)}-{st.st_size}-{st.st_mtime_ns}"


LIBRARY_BIG_MOST = 2 * 1024 ** 3
LIBRARY_BIG_MOST_FOR_TESTS = "STUDIO_LIBRARY_BIG_MOST_FOR_TESTS"
OPENED_NOTE_EVERY = 60
OPENED_KEEP_FRESH = 2 * OPENED_NOTE_EVERY
_OPENED_COPY = re.compile(r"[0-9]{4,6}-1600-[0-9a-f]{6}-[0-9]+-[0-9]+\.jpg")
_OPENED = threading.Lock()
_SERVING = {}

_THEIR = {}


def _their_row(home, n, name):
    f = home / ".kit" / "sheet.json"
    try:
        st = f.stat()
    except OSError:
        return None
    stamp = (st.st_mtime_ns, st.st_size)
    hit = _THEIR.get(str(home))
    if not hit or hit[0] != stamp:
        if len(_THEIR) > 500:
            _THEIR.clear()
        hit = (stamp, {x["n"]: x for x in sheet_rows(home)})
        _THEIR[str(home)] = hit
    x = hit[1].get(n)
    if x is None:
        return None
    return x if photo_name(x) == name else False


def copy_home(kit, row):
    member, n = row.get("kit"), row.get("src")
    if not (isinstance(member, str) and member) or type(n) is not int or n < 1:
        return Path(kit), row
    if "/" in member or "\\" in member or "\x00" in member or member.startswith("."):
        return Path(kit), row
    home = Path(kit).parent / member
    try:
        import vault
        if vault._member_photos(home) is None:
            return Path(kit), row
    except (Exception, SystemExit):
        return Path(kit), row
    theirs = _their_row(home, n, photo_name(row))
    if theirs is False:
        return Path(kit), row
    if theirs is None:
        theirs = {"n": n, "file": row["file"], "w": row.get("w") or 0, "h": row.get("h") or 0}
    return home, theirs


def up_front(kit, row):
    return (SIZES["s"],) if row.get("kit") == "" else (SIZES["l"], SIZES["s"])


def own_name(kit, row, size, src):
    return f"{row['n']:04d}-{size}-{_key(src)}.jpg"


def opened_dir(kit):
    return Path(kit) / ".kit" / "opened"


def preview_file(kit, row, size, src):
    home, theirs = copy_home(kit, row)
    name = own_name(home, theirs, size, src)
    if size == SIZES["l"] and size not in up_front(home, theirs):
        older = previews_dir(home) / name
        return older if older.is_file() else opened_dir(home) / name
    return previews_dir(home) / name


def failed_mark(kit, row, size, src):
    home, theirs = copy_home(kit, row)
    return previews_dir(home) / f"{theirs['n']:04d}-{size}-{_key(src)}.failed"


def _listed(p, listings):
    d = str(p.parent)
    if listings is None:
        return p.is_file()
    if d not in listings:
        try:
            listings[d] = set(os.listdir(p.parent))
        except OSError:
            listings[d] = set()
    return p.name in listings[d]


def _names(d, listings):
    if listings is not None and str(d) in listings:
        return listings[str(d)]
    try:
        got = set(os.listdir(d))
    except OSError:
        got = set()
    if listings is not None:
        listings[str(d)] = got
    return got


def earlier_copy(kit, row, size, listings=None):
    home, theirs = copy_home(kit, row)
    places = [(previews_dir(home), theirs)]
    if size == SIZES["l"] and size not in up_front(home, theirs):
        places.append((opened_dir(home), theirs))
    if home != Path(kit):
        places.append((previews_dir(kit), row))
    for d, r in places:
        best = _older_copy(_names(d, listings), r, size)
        if best:
            return d / best
    return None


def photo_mark(kit, row, src, listings=None):
    small = SIZES["s"]
    if src is not None:
        name = own_name(kit, row, small, src)
    else:
        older = earlier_copy(kit, row, small, listings)
        name = f"{row['n']:04d}-" + older.name.split("-", 1)[1] if older is not None else ""
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:8] if name else ""


def _older_copy(names, row, size):
    prefix = f"{row['n']:04d}-{size}-{_name6(photo_name(row))}-"
    best, best_t = None, -1
    for x in names:
        if x.startswith(prefix) and x.endswith(".jpg"):
            try:
                t = int(x[:-4].rsplit("-", 1)[1])
            except (ValueError, IndexError):
                t = 0
            if t > best_t:
                best, best_t = x, t
    return best


def copy_to_serve(kit, rec, row, size):
    src = photo_path(kit, rec, row)
    if src is not None:
        try:
            p = preview_file(kit, row, size, src)
            if p.is_file():
                return p
            if copy_home(kit, row)[0] != Path(kit):
                q = previews_dir(kit) / own_name(kit, row, size, src)
                return q if q.is_file() else None
            return None
        except OSError:
            pass
    return earlier_copy(kit, row, size)


def _is_jpeg(p):
    try:
        with open(p, "rb") as f:
            return f.read(2) == b"\xff\xd8"
    except OSError:
        return False


def _opens(src):
    try:
        return pictures.thumb_rows(src, 64) is not None
    except Exception:
        return False


def _jpeg_copy(src, dst, edge, size):
    if dst.is_file():
        return "there"
    try:
        make_folder(dst.parent)
    except OSError:
        return None
    later = False
    if pictures.use_sips():
        tmp = dst.with_name(f".part-{os.getpid()}-{threading.get_ident()}-{dst.name}")
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", QUALITY.get(size, "85"), "-Z", str(max(1, edge)), str(src), "--out", str(tmp)]
        try:
            r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=180)
            good = r.returncode == 0 and tmp.is_file() and tmp.stat().st_size > 100 and _is_jpeg(tmp)
        except (OSError, subprocess.SubprocessError):
            good = False
    else:
        tag = hashlib.sha1(f"{os.getpid()}-{threading.get_ident()}-{dst.name}".encode("utf-8")).hexdigest()[:10]
        tmp = dst.with_name(f".p-{tag}.jpg")
        made = None
        try:
            made = pictures.make_jpeg(src, tmp, max(1, edge), int(QUALITY.get(size, "85")))
            good = made and tmp.is_file() and tmp.stat().st_size > 100 and _is_jpeg(tmp)
        except Exception:
            good = False
        later = not good and not made and _opens(src)
    if not good:
        try:
            tmp.unlink()
        except OSError:
            pass
        return "later" if later else None
    try:
        placed = this_computer.rename_new(tmp, dst)
    except PermissionError:
        if not this_computer.WINDOWS:
            raise
        try:
            tmp.unlink()
        except OSError:
            pass
        return "there" if dst.is_file() else "later"
    if not placed:
        try:
            tmp.unlink()
        except OSError:
            pass
        return "there"
    return "made"


def needs_addon(src):
    return (not pictures.use_sips() and Path(src).suffix.lower() in pictures.HEIC
            and not pictures.heic_ok())


def _too_deep(kit, rows, rec=None):
    if not this_computer.WINDOWS:
        return False
    rec = rec if rec is not None else kit_mod.load_rec(kit)
    for row in rows:
        src = photo_path(kit, rec, row)
        if src is None:
            continue
        try:
            if this_computer.records_path_too_long(failed_mark(kit, row, SIZES["l"], src)):
                return True
        except OSError:
            continue
    return False


def too_deep_words():
    try:
        h = posts.home()
        where = f"your \"{h.name}\" folder" if h else "the folder your posts are kept in"
    except (Exception, SystemExit):
        where = "the folder your posts are kept in"
    pc = this_computer.COMPUTER
    return (f"This shoot's folder sits too deep in other folders for this {pc} to keep the small copies of its "
            f"photos that the page shows (on a {pc} a file's full address, counting the drive, every folder on the "
            f"way and its own name, can be at most 260 characters). Moving {where} nearer the top of the drive, or a "
            "shorter name for this shoot's folder, puts it right. Nothing was changed.")


def cant_make(kit, rows, rec=None):
    can, words = pictures.ready()
    if not can:
        return "addon", words
    if _too_deep(kit, rows, rec):
        return "deep", too_deep_words()
    return None


def make_one(kit, row, size, src=None, rec=None, retry=False):
    home, theirs = copy_home(kit, row)
    if home != Path(kit):
        return make_one(home, theirs, size, src=src, retry=retry)
    if src is None:
        src = photo_path(kit, rec or kit_mod.load_rec(kit), row)
    if src is None:
        return None
    try:
        dst = preview_file(kit, row, size, src)
        mark = failed_mark(kit, row, SIZES["l"], src)
    except OSError:
        return None
    if dst.is_file():
        return "there"
    if needs_addon(src):
        return None
    if mark.exists() and not retry:
        return None
    if pictures.use_sips():
        own = max(row.get("w") or 0, row.get("h") or 0)
        try:
            listed_before = (kit / ".kit" / "sheet.json").stat().st_mtime >= src.stat().st_mtime
        except OSError:
            listed_before = False
        if own <= 0 or not listed_before:
            got = kit_mod.size_of(src)
            own = max(got) if got else own
        edge = min(size, own) if own > 0 else size
    else:
        edge = size
    if size >= SIZES["l"]:
        got = _jpeg_copy(src, dst, edge, size)
        if got is None and size == SIZES["l"]:
            try:
                make_folder(mark.parent)
                mark.touch()
            except OSError:
                pass
        if got == "made" and dst.parent == opened_dir(kit):
            keep_opened_within(kit, keep=dst)
        return got
    if SIZES["l"] not in up_front(kit, row):
        got = _jpeg_copy(src, dst, edge, size)
        if got is None:
            try:
                make_folder(mark.parent)
                mark.touch()
            except OSError:
                pass
        return got
    big = preview_file(kit, row, SIZES["l"], src)
    if not big.is_file():
        first = make_one(kit, row, SIZES["l"], src, retry=retry)
        if first is None or first == "later":
            return first
    return _jpeg_copy(big, dst, edge, size)


def make_previews(kit, workers=4, retry=False):
    t0 = time.time()
    rec = kit_mod.load_rec(kit)
    rows = sheet_rows(kit)
    out = {"made": 0, "there": 0, "missing": 0, "failed": 0, "of": len(rows)}
    cant = cant_make(kit, rows, rec)
    if cant:
        kind, words = cant
        for row in rows:
            src = photo_path(kit, rec, row)
            try:
                have = src is not None and all(preview_file(kit, row, s, src).is_file() for s in up_front(kit, row))
            except OSError:
                have = False
            if src is None:
                out["missing"] += 1
            elif have:
                out["there"] += 1
            else:
                out["cant"], out["cant_kind"] = words, kind
        out["seconds"] = round(time.time() - t0, 2)
        return out

    def one(row):
        src = photo_path(kit, rec, row)
        if src is None:
            return "missing"
        if SIZES["l"] in up_front(kit, row):
            a = make_one(kit, row, SIZES["l"], src, retry=retry)
            b = make_one(kit, row, SIZES["s"], src, retry=retry) if a in ("made", "there") else None
        else:
            a = b = make_one(kit, row, SIZES["s"], src, retry=retry)
        if "later" in (a, b):
            return "later"
        if not a or not b:
            if not a and not pictures.use_sips() and ("why" not in out or needs_addon(src)):
                out["why"] = pictures.why_not(src)
            return "failed"
        return "made" if "made" in (a, b) else "there"

    if rows:
        try:
            make_folder(previews_dir(kit))
        except OSError:
            rows = []
            out["missing"] = out["of"]
    if rows:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            got = list(ex.map(one, rows))
            for pause in LATER_WAITS:
                again = [i for i, res in enumerate(got) if res == "later"]
                if not again:
                    break
                if _drive_full(kit):
                    out["full"] = True
                    break
                time.sleep(pause)
                for i, res in zip(again, ex.map(one, [rows[i] for i in again])):
                    got[i] = res
        for res in got:
            out[res] = out.get(res, 0) + 1
    out["seconds"] = round(time.time() - t0, 2)
    return out


def _drive_full(kit):
    try:
        free = this_computer.free_bytes(kit)
    except OSError:
        return False
    return free is not None and free < FULL_BYTES


def _child_env():
    if not this_computer.WINDOWS:
        return {}
    return {"env": dict(os.environ, **{CHILD_LOG: "1"})}


def _own_output():
    if not (this_computer.WINDOWS and os.environ.get(CHILD_LOG) == "1"):
        return
    os.environ.pop(CHILD_LOG, None)
    try:
        f = open(LOG, "a", encoding="utf-8", buffering=1)
    except OSError:
        return
    sys.stdout = sys.stderr = f


def start_previews(kit):
    if os.environ.get("STUDIO_NO_PREVIEWS_JOB_FOR_TESTS"):
        return False
    with _LOCK:
        old = _children.get(str(kit))
        if old is not None and old.poll() is None:
            return False
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as out:
                _children[str(kit)] = this_computer.popen_detached(
                    [sys.executable, str(HERE / "arrange.py"), "previews", str(kit), "--quiet-on-unreadable"],
                    stdout=out, stderr=subprocess.STDOUT, **_child_env())
            return True
        except OSError:
            return False


def _big_most():
    try:
        v = int(os.environ.get(LIBRARY_BIG_MOST_FOR_TESTS) or 0)
    except ValueError:
        v = 0
    return v if v > 0 else LIBRARY_BIG_MOST


def keep_opened_within(kit, keep=None):
    d = opened_dir(kit)
    cleared = 0
    try:
        if os.path.islink(d) or os.path.islink(d.parent) or not d.is_dir():
            return 0
        with _OPENED, open(d.parent / "opened.lock", "a", encoding="utf-8") as lock:
            if this_computer.try_lock(lock) is False:
                return 0
            try:
                found, total = [], 0
                with os.scandir(d) as it:
                    for e in it:
                        if not _OPENED_COPY.fullmatch(e.name) or e.is_symlink() or not e.is_file(follow_symlinks=False):
                            continue
                        st = e.stat(follow_symlinks=False)
                        total += st.st_size
                        found.append((st.st_mtime, e.name, st.st_size))
                most, now = _big_most(), time.time()
                for t, name, size in sorted(found):
                    if total <= most:
                        break
                    p = d / name
                    if (keep is not None and name == Path(keep).name) or _SERVING.get(str(p)) or now - t < OPENED_KEEP_FRESH:
                        continue
                    try:
                        st = os.lstat(p)
                        import stat as _stat
                        if not _stat.S_ISREG(st.st_mode):
                            continue
                        os.unlink(p)
                    except OSError:
                        continue
                    total -= size
                    cleared += 1
            finally:
                this_computer.unlock(lock)
    except OSError:
        return cleared
    if cleared:
        log(f"the library's big copies: {cleared} opened longest ago cleared to stay within {_big_most()} bytes")
    return cleared


def taking_up_opened(kit, f):
    if f is None or f.parent != opened_dir(kit):
        return True
    with _OPENED:
        try:
            st = os.lstat(f)
        except OSError:
            return False
        import stat as _stat
        if not _stat.S_ISREG(st.st_mode):
            return False
        _SERVING[str(f)] = _SERVING.get(str(f), 0) + 1
        now = time.time()
        if now - st.st_mtime >= OPENED_NOTE_EVERY and st.st_nlink == 1:
            try:
                os.utime(f, (now, now))
            except OSError:
                pass
    return True


def done_with_opened(kit, f):
    if f is None or f.parent != opened_dir(kit):
        return
    with _OPENED:
        left = _SERVING.get(str(f), 0) - 1
        if left > 0:
            _SERVING[str(f)] = left
        else:
            _SERVING.pop(str(f), None)


_BIG = threading.Lock()


def big_copy(kit, rec, row, size):
    own = max(row.get("w") or 0, row.get("h") or 0)
    while size > SIZES["l"]:
        below = max(v for v in SIZES.values() if v < size)
        if not 0 < own <= below:
            break
        size = below
    f = copy_to_serve(kit, rec, row, size)
    if f is None:
        with _BIG:
            got = make_one(kit, row, size, rec=rec)
            for pause in LATER_WAITS:
                if got != "later":
                    break
                time.sleep(pause)
                got = make_one(kit, row, size, rec=rec)
            if got is None:
                return None
        f = copy_to_serve(kit, rec, row, size)
    return f


def arrange_path(kit):
    return kit / ".kit" / "arrange.json"


def load(kit):
    p = arrange_path(kit)
    try:
        d, how = record_file.read(p, missing=None)
    except record_file.Busy:
        raise Unreadable(p) from None
    except record_file.Unreadable:
        log(f"{kit.name}: arrange.json is damaged and there is no version before; the order starts again from the pick")
        return {"v": 1}
    if how == "prev":
        log(f"{kit.name}: arrange.json could not be read; its version before was used")
    return d if isinstance(d, dict) else {"v": 1}


def save(kit, data):
    with _LOCK:
        data["v"] = 1
        p = arrange_path(kit)
        make_folder(p.parent)
        record_file.write_whole(p, data, prev=True, indent=1, ensure_ascii=False)


def pick_text(nums, marks=None):
    marks = list(marks or []) + [""] * len(nums)
    return ",".join(f"{n}{marks[i] if marks[i] in ('+', '-') else ''}" for i, n in enumerate(nums))


def kit_pick(rec, piece):
    picks = rec.get("picks") if isinstance(rec.get("picks"), dict) else {}
    got = picks.get(piece)
    nums = [n for n in (got if isinstance(got, list) else []) if type(n) is int]
    seen, clean = set(), []
    for n in nums:
        if n not in seen:
            seen.add(n)
            clean.append(n)
    rm = rec.get("reel_marks") if isinstance(rec.get("reel_marks"), dict) else {}
    marks = [(rm.get(str(n)) if rm.get(str(n)) in ("+", "-") else "") if piece == "reel" else "" for n in clean]
    return clean, marks


def _order(nums, marks, **more):
    d = {"nums": list(nums), "marks": list(marks), "at": now_iso()}
    d.update(more)
    return d


def _same(a, b):
    return list(a.get("nums") or []) == list(b.get("nums") or []) and list(a.get("marks") or []) == list(b.get("marks") or [])


def _keep_earlier(p, order, why, **more):
    e = {"nums": list(order["nums"]), "marks": list(order["marks"]), "at": order.get("at"), "by": order.get("by", "you"),
         "why": why, "replaced": now_iso()}
    e.update(more)
    p["earlier"] = (list(p.get("earlier") or []) + [e])[-KEEP_EARLIER:]


def _names_for(p, name_of):
    used = set(p["first"]["nums"]) | set(p["now"]["nums"])
    for e in p.get("earlier") or []:
        used |= set(e["nums"])
    old = p.get("names") or {}
    return {str(n): name_of.get(n) or old.get(str(n)) for n in sorted(used) if name_of.get(n) or old.get(str(n))}


def sync(kit, piece):
    with locked(kit_lock(kit)):
        data = load(kit)
        rows = sheet_rows(kit)
        stamp = sheet_stamp(kit)
        if not rows or not stamp:
            return data, None
        name_of = {x["n"]: photo_key(x) for x in rows}
        rec = kit_mod.load_rec(kit)
        nums, marks = kit_pick(rec, piece)
        text = pick_text(nums, marks)
        p = data.get(piece)
        changed = False
        ok_shape = (isinstance(p, dict) and isinstance(p.get("now"), dict) and isinstance(p.get("first"), dict)
                    and isinstance(p["now"].get("nums"), list) and isinstance(p["first"].get("nums"), list))
        if not ok_shape:
            keep = [(n, m) for n, m in zip(nums, marks) if n in name_of]
            ns, ms = [k[0] for k in keep], [k[1] for k in keep]
            p = {"stamp": stamp, "synced": text, "names": {},
                 "first": _order(ns, ms), "now": _order(ns, ms, rev=0, by="assistant"),
                 "happy": None, "earlier": [], "dropped": [], "dropped_nums": []}
            p["names"] = _names_for(p, name_of)
            data[piece] = p
            changed = True
        else:
            p.setdefault("earlier", [])
            p.setdefault("dropped", [])
            p.setdefault("dropped_nums", [])
            p.setdefault("names", {})
            p["now"].setdefault("marks", [""] * len(p["now"]["nums"]))
            p["first"].setdefault("marks", [""] * len(p["first"]["nums"]))
            p["now"].setdefault("rev", 0)
            if p.get("stamp") != stamp:
                n_of = {}
                for x in rows:
                    n_of.setdefault(photo_key(x), x["n"])
                old_names = p.get("names") or {}
                gone, gone_nums = [], []

                def refind(order, note=False):
                    ns, ms = [], []
                    for i, n in enumerate(order["nums"]):
                        nm = old_names.get(str(n))
                        new_n = n_of.get(nm) if nm else None
                        if new_n is None or new_n in ns:
                            if note and nm and nm not in gone:
                                gone.append(nm)
                                gone_nums.append(n)
                            elif note and not nm:
                                gone_nums.append(n)
                            continue
                        ns.append(new_n)
                        ms.append(order["marks"][i] if i < len(order["marks"]) else "")
                    order["nums"], order["marks"] = ns, ms

                was = {"nums": list(p["now"]["nums"]), "marks": list(p["now"]["marks"]), "at": p["now"].get("at"), "by": p["now"].get("by", "you")}
                was_files = [(old_names.get(str(n)) or "?") + (was["marks"][i] if i < len(was["marks"]) and was["marks"][i] in ("+", "-") else "")
                             for i, n in enumerate(was["nums"])]
                refind(p["first"])
                refind(p["now"], note=True)
                for e in p["earlier"]:
                    refind(e)
                if len(p["now"]["nums"]) != len(was["nums"]):
                    _keep_earlier(p, dict(was, nums=list(p["now"]["nums"]), marks=list(p["now"]["marks"])),
                                  "photos left the shoot", was=was_files)
                p["now"].pop("from", None)
                p["names"] = {}
                p["names"] = _names_for(p, name_of)
                p["stamp"] = stamp
                p["dropped"] = gone
                p["dropped_nums"] = gone_nums
                p["now"]["rev"] = int(p["now"].get("rev") or 0) + 1
                p["now"]["at"] = now_iso()
                changed = True
            if text != p.get("synced"):
                keep = [(n, m) for n, m in zip(nums, marks) if n in name_of]
                ns, ms = [k[0] for k in keep], [k[1] for k in keep]
                fresh_order = {"nums": ns, "marks": ms}
                if p["now"].get("by") == "you" and not _same(p["now"], fresh_order):
                    _keep_earlier(p, p["now"], "a fresh pick replaced it")
                rev = int(p["now"].get("rev") or 0) + 1
                p["first"] = _order(ns, ms)
                p["now"] = _order(ns, ms, rev=rev, by="assistant")
                p["happy"] = None
                p["synced"] = text
                p["dropped"], p["dropped_nums"] = [], []
                p["names"] = _names_for(p, name_of)
                changed = True
        if changed:
            save(kit, data)
        return data, p


def page_photos(kit, rec, rows):
    listings = {}
    photos, made = [], 0
    small = SIZES["s"]
    for row in rows:
        src = photo_path(kit, rec, row)
        have, v, unreadable = False, "", False
        if src is not None:
            try:
                have = _listed(preview_file(kit, row, small, src), listings)
                if not have and copy_home(kit, row)[0] != Path(kit):
                    have = _listed(previews_dir(kit) / own_name(kit, row, small, src), listings)
                v = photo_mark(kit, row, src)
                unreadable = not have and (_listed(failed_mark(kit, row, SIZES["l"], src), listings) or needs_addon(src))
            except OSError:
                src = None
        if src is None:
            have = earlier_copy(kit, row, small, listings) is not None
            v = photo_mark(kit, row, None, listings)
        made += 1 if have else 0
        missing = src is None or unreadable
        if have and isinstance(row.get("kp"), str):
            missing = False
        photos.append({"n": row["n"], "way": row.get("way") or "", "w": row.get("w") or 0, "h": row.get("h") or 0,
                       "v": v, "missing": missing, "have": have})
    return photos, made


def state_for_page(kit, piece):
    data, p = sync(kit, piece)
    if p is None:
        return None
    rec = kit_mod.load_rec(kit)
    rows = sheet_rows(kit)
    photos, made = page_photos(kit, rec, rows)
    happy = p.get("happy") if any(w["kit"] == kit.name and w["piece"] == piece for w in waiting()) else None
    return {
        "ok": True, "name": posts.shown_name(rec, rec.get("name") or kit.name), "piece": piece, "stamp": p["stamp"],
        "rev": int(p["now"].get("rev") or 0), "total": len(rows), "photos": photos,
        "first": {"nums": p["first"]["nums"], "marks": p["first"]["marks"]},
        "now": {"nums": p["now"]["nums"], "marks": p["now"]["marks"]},
        "happy": {"rev": happy["rev"]} if isinstance(happy, dict) and type(happy.get("rev")) is int else None,
        "dropped": list(p.get("dropped_nums") or []) or [0] * len(p.get("dropped") or []),
        "limits": LIMITS[piece], "previews": {"made": made, "of": len(rows)}, "job": job_for_page(kit, piece),
        "reel_made": bool(rec.get("reel")), "canva": kit_mod.canva_behind(rec),
        "kit_page": kit_mod.rec_path(kit).is_file(),
    }


def waiting():
    try:
        d = json.loads(WAITING.read_text(encoding="utf-8"))
        return [x for x in d if isinstance(x, dict) and x.get("kit") and x.get("piece")] if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def waiting_line(w):
    n = w.get("count") or 0
    if w["piece"] == "stories":
        return f"ARRANGED: {w['kit']} | stories | {n} {'story' if n == 1 else 'stories'}" + (f" | {w['base']}" if w.get("base") else "")
    return (f"ARRANGED: {w['kit']} | {w['piece']} | {n} {'slide' if w['piece'] == 'design' else 'photo'}{'s' if n != 1 else ''}"
            + (f" | {w['base']}" if w.get("base") else ""))


def add_waiting(kit_name, name, piece, count, base=None):
    with locked(WAITING_LOCK):
        rest = [x for x in waiting() if not (x["kit"] == kit_name and x["piece"] == piece)]
        rest.append({"kit": kit_name, "name": name, "piece": piece, "count": count, "at": now_iso()})
        if base:
            rest[-1]["base"] = str(base)
        write_whole(WAITING, rest[-KEEP_WAITING:])


def took(kit_name, piece=None):
    with locked(WAITING_LOCK):
        was = waiting()
        rest = [x for x in was if not (x["kit"] == kit_name and (piece is None or x["piece"] == piece))]
        if len(rest) != len(was):
            write_whole(WAITING, rest)
        return len(was) - len(rest)


def job_path(kit):
    return kit / ".kit" / "arrange-job.json"


def job_lock(kit):
    return kit / ".kit" / "arrange-job.lock"


def read_job(kit):
    try:
        j = json.loads(job_path(kit).read_text(encoding="utf-8"))
        return j if isinstance(j, dict) else None
    except (OSError, ValueError):
        return None


def write_job(kit, state, line, rev, count=0):
    write_whole(job_path(kit), {"state": state, "line": line, "rev": rev, "count": count, "pid": os.getpid(),
                                "at": now_iso(), "t": time.time()})


def _pid_alive(pid):
    if type(pid) is not int or pid <= 0:
        return False
    if this_computer.WINDOWS:
        alive = this_computer.still_running(pid)
        return True if alive is None else alive
    try:
        got, _ = os.waitpid(pid, os.WNOHANG)
        return got != pid
    except ChildProcessError:
        pass
    except OSError:
        return False
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def job_running(kit):
    with _LOCK:
        if fcntl is not None:
            try:
                with open(job_lock(kit), "a", encoding="utf-8") as f:
                    got = this_computer.try_lock(f, shared=True)
                    if got is False:
                        return True
                    if got:
                        this_computer.unlock(f)
                        return False
            except OSError:
                pass
        j = read_job(kit) or {}
        if j.get("state") not in ("queued", "running"):
            return False
        return time.time() - float(j.get("t") or 0) < JOB_OLD and (j.get("state") == "queued" or _pid_alive(j.get("pid")))


def job_for_page(kit, piece):
    if piece != "carousel":
        return None
    j, running = None, False
    for _ in range(4):
        j = read_job(kit)
        if not j or j.get("state") not in ("queued", "running"):
            break
        running = job_running(kit)
        if read_job(kit) == j:
            break
    if not j or j.get("state") not in ("queued", "running", "done", "same", "problem"):
        return None
    state, line = j["state"], j.get("line") or ""
    if state in ("queued", "running") and not running:
        if state == "running" or time.time() - float(j.get("t") or 0) > JOB_BOOT:
            state, line = "problem", JOB_STOPPED
    return {"state": state, "line": line, "rev": j.get("rev") if type(j.get("rev")) is int else -1, "count": j.get("count") or 0}


def start_job(kit):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as out:
            this_computer.popen_detached([sys.executable, str(HERE / "arrange.py"), "apply", str(kit), "--piece", "carousel", "--job"],
                                         stdout=out, stderr=subprocess.STDOUT, **_child_env())
        return True
    except OSError as e:
        log(f"the slide job could not be started: {e}")
        return False


def carousel_done(kit, rev, nums):
    if job_running(kit):
        return {"job": True, "same": False, "line": ALREADY_MAKING}
    j = read_job(kit) or {}
    if j.get("state") == "queued" and j.get("rev") == rev and time.time() - float(j.get("t") or 0) < JOB_BOOT:
        return {"job": True, "same": False, "line": MAKING}
    if kit_mod.carousel_in_order(kit, nums):
        write_job(kit, "same", IN_ORDER, rev, len(nums))
        return {"job": False, "same": True, "line": IN_ORDER}
    write_job(kit, "queued", MAKING, rev, len(nums))
    if not start_job(kit):
        write_job(kit, "problem", "Couldn't make the slides. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.", rev, len(nums))
        return {"job": False, "same": False, "line": "Couldn't make the slides. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out."}
    return {"job": True, "same": False, "line": MAKING}


def _send_json(handler, obj, code=200):
    out = json.dumps(obj).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(out)))
    handler.end_headers()
    handler.wfile.write(out)


def _send_page(handler, text):
    out = text.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(out)))
    handler.end_headers()
    handler.wfile.write(out)


def _one(q, key):
    v = q.get(key, [""])
    return v[0] if v else ""


def _get_photo(handler, q):
    if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
        return handler.send_error(403)
    kit = kit_by_name(_one(q, "kit"))
    n_txt, size = _one(q, "n"), SIZES.get(_one(q, "size"))
    if kit is None or size is None or not re.fullmatch(r"[0-9]{1,6}", n_txt):
        return handler.send_error(404)
    n = int(n_txt)
    row = next((x for x in sheet_rows(kit) if x["n"] == n), None)
    if row is None:
        return handler.send_error(404)
    f = copy_to_serve(kit, kit_mod.load_rec(kit), row, size)
    held = None
    for _again in range(2):
        if f is None and (size > SIZES["l"] or size not in up_front(kit, row)):
            f = big_copy(kit, kit_mod.load_rec(kit), row, size)
        if f is None or taking_up_opened(kit, f):
            break
        f = None
    if f is None:
        return handler.send_error(404)
    held = f
    try:
        data = f.read_bytes()
    except OSError:
        return handler.send_error(404)
    finally:
        done_with_opened(kit, held)
    if data[:2] != b"\xff\xd8":
        return handler.send_error(404)
    try:
        handler.send_response(200)
        handler.send_header("Content-Type", "image/jpeg")
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("Cache-Control", "private, max-age=604800")
        handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
        handler.end_headers()
        handler.wfile.write(data)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        log(f"GET /kit-photo: the page hung up before photo {n} was sent")


def _get_state(handler, q):
    kit = kit_by_name(_one(q, "kit"))
    if kit is None:
        return _send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    import kit_ready
    piece = _one(q, "page")
    if piece == "ready":
        if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return _send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
        return _send_json(handler, kit_ready.for_page(kit))
    if piece not in PIECES:
        return _send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 404)
    st = state_for_page(kit, piece) if sheet_rows(kit) else None
    if st is None:
        return _send_json(handler, {"ok": False, "words": kit_ready.words(kit)}, 404)
    _send_json(handler, st)


def _get_page(handler, q):
    import arrange_page
    kit = kit_by_name(_one(q, "kit"))
    if kit is None:
        return _send_page(handler, arrange_page.plain_page(CANT_FIND))
    import kit_ready
    piece = _one(q, "piece")
    if piece not in PIECES:
        return _send_page(handler, arrange_page.plain_page(NOT_UNDERSTOOD))
    cross = (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"
    instead = kit_ready.page_instead(kit, arrange_page.plain_page, cross_site=cross)
    if instead is not None:
        return _send_page(handler, instead)
    rows = sheet_rows(kit)
    st = state_for_page(kit, piece) if rows else None
    if st is None:
        return _send_page(handler, arrange_page.plain_page(kit_ready.words(kit, start=False)))
    to_make = any(not x["have"] and not x["missing"] for x in st["photos"])
    if to_make:
        cant = cant_make(kit, rows)
        if cant:
            return _send_page(handler, arrange_page.plain_page(cant[1] + " Tell the Assistant and it'll sort it out."))
    if st["previews"]["made"] < st["previews"]["of"] and to_make:
        start_previews(kit)
    page = arrange_page.page_html(kit.name, piece)
    if kit_mod.is_pointing(kit):
        import kit_points
        page = page.replace("<header class='head'>", kit_points.banner_tag(kit) + "<header class='head'>", 1)
    _send_page(handler, page)


def our_host(handler):
    port = handler.server.server_address[1]
    host = (handler.headers.get("Host") or "").strip().lower()
    return host in (f"127.0.0.1:{port}", f"localhost:{port}")


def handle_get(handler, path, query):
    try:
        if not our_host(handler):
            return handler.send_error(403)
        q = parse_qs(query or "", keep_blank_values=True)
        if path == "/kit-photo":
            return _get_photo(handler, q)
        if path == "/arrange-state":
            return _get_state(handler, q)
        if path == "/arrange.html":
            return _get_page(handler, q)
        return handler.send_error(404)
    except (Exception, SystemExit) as e:
        log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            if path == "/kit-photo":
                handler.send_error(404)
            elif path.endswith(".html"):
                import arrange_page
                _send_page(handler, arrange_page.plain_page(trouble_words(e, CANT_FIND)))
            else:
                _send_json(handler, {"ok": False, "words": trouble_words(e)}, 500)
        except (Exception, SystemExit):
            pass


def _log_origin(handler, path, would_pass):
    key = (path, handler.headers.get("Origin"), handler.headers.get("Sec-Fetch-Site"), would_pass)
    if key in _logged:
        return
    _logged.add(key)
    log(f"origin: POST {path} Origin={handler.headers.get('Origin')!r} Sec-Fetch-Site={handler.headers.get('Sec-Fetch-Site')!r} "
        f"Host={handler.headers.get('Host')!r} User-Agent={(handler.headers.get('User-Agent') or '')[:60]!r} "
        f"would-pass={'yes' if would_pass else 'NO'} enforced={'yes' if ORIGIN_ENFORCED else 'no'}")


def guard(handler, kind, cap, path=""):
    port = handler.server.server_address[1]
    hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
    if not our_host(handler):
        return 403, NOT_UNDERSTOOD
    origin = handler.headers.get("Origin")
    origin_ok = origin is None or origin.strip().lower() in tuple("http://" + h for h in hosts)
    _log_origin(handler, path, origin_ok)
    if ORIGIN_ENFORCED and not origin_ok:
        return 403, NOT_UNDERSTOOD
    ctype = (handler.headers.get("Content-Type") or "").strip().lower()
    if not ctype.startswith(kind):
        return 415, NOT_UNDERSTOOD
    raw = (handler.headers.get("Content-Length") or "").strip()
    if not re.fullmatch(r"[0-9]{1,12}", raw) or int(raw) <= 0:
        return 400, NOT_UNDERSTOOD
    if int(raw) > cap:
        return 413, NOT_UNDERSTOOD
    return None


def _drain(handler):
    raw = (handler.headers.get("Content-Length") or "").strip()
    if re.fullmatch(r"[0-9]{1,12}", raw) and 0 < int(raw) <= DRAIN_CAP:
        left = int(raw)
        try:
            while left > 0:
                got = handler.rfile.read(min(65536, left))
                if not got:
                    break
                left -= len(got)
        except OSError:
            pass


def _bad(words=NOT_UNDERSTOOD, code=400, **more):
    d = {"ok": False, "words": words}
    d.update(more)
    return code, d


def save_from_page(body):
    kit = kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    piece = body.get("piece")
    if piece not in PIECES:
        return _bad()
    import kit_ready
    rows = sheet_rows(kit)
    if not rows:
        return _bad(kit_ready.words(kit), 404)
    on_sheet = {x["n"]: x for x in rows}
    with locked(kit_lock(kit)):
        data, p = sync(kit, piece)
        if p is None:
            return _bad(kit_ready.words(kit), 404)
        if body.get("stamp") != p["stamp"]:
            return _bad(PHOTOS_CHANGED, 409, why="photos")
        nums = body.get("nums")
        lim = LIMITS[piece]
        if not isinstance(nums, list):
            return _bad()
        if len(nums) > lim["max"] and len(nums) > len(p["now"]["nums"]):
            return _bad()
        if any(type(n) is not int or n not in on_sheet for n in nums) or len(set(nums)) != len(nums):
            return _bad()
        marks = body.get("marks")
        if piece == "reel":
            if not isinstance(marks, list) or len(marks) != len(nums) or any(m not in MARKS or not isinstance(m, str) for m in marks):
                return _bad()
        else:
            marks = [""] * len(nums)
        base = body.get("base")
        if type(base) is not int or base < 0:
            return _bad()
        page = body.get("page")
        if not isinstance(page, str) or not PAGE_ID.fullmatch(page):
            return _bad()
        done = body.get("done", False)
        if type(done) is not bool:
            return _bad()
        if done and len(nums) < lim["min"]:
            return _bad()
        if done and len(nums) > lim["max"]:
            return _bad(TOO_MANY[piece], 400, why="many")
        stored = p["now"]
        stored_rev = int(stored.get("rev") or 0)
        same = stored["nums"] == nums and stored["marks"] == marks
        src = stored.get("from") if isinstance(stored.get("from"), dict) else {}
        own = src.get("page") == page and src.get("base") == base
        if not same and base != stored_rev and not own:
            return _bad(NEWER, 409, why="newer", state=state_for_page(kit, piece))
        rec_name = kit_mod.load_rec(kit).get("name") or kit.name
        answer = {"ok": True, "words": "Saved", "job": False}
        if same:
            if done:
                if (p.get("happy") or {}).get("rev") != stored_rev:
                    p["happy"] = {"rev": stored_rev, "at": now_iso(), "nums": list(nums), "stamp": p["stamp"]}
                    save(kit, data)
                add_waiting(kit.name, rec_name, piece, len(nums))
                if piece == "carousel":
                    answer.update(carousel_done(kit, stored_rev, nums))
            return 200, dict(answer, rev=stored_rev)
        rev = stored_rev + 1
        new = {"nums": nums, "marks": marks}
        is_first = _same(new, p["first"])
        if stored.get("by") == "you" and is_first:
            _keep_earlier(p, stored, "back to the first pick")
        p["now"] = _order(nums, marks, rev=rev, by="assistant" if is_first else "you", **{"from": {"page": page, "base": base}})
        if done:
            p["happy"] = {"rev": rev, "at": now_iso(), "nums": list(nums), "stamp": p["stamp"]}
        p["dropped"], p["dropped_nums"] = [], []
        p["names"] = _names_for(p, {n: photo_name(x) for n, x in on_sheet.items()})
        save(kit, data)
        if done:
            add_waiting(kit.name, rec_name, piece, len(nums))
            if piece == "carousel":
                answer.update(carousel_done(kit, rev, nums))
        return 200, dict(answer, rev=rev)


def _post_arrange(handler):
    try:
        handler.connection.settimeout(BODY_WAIT)
    except (OSError, AttributeError):
        pass
    bad = guard(handler, "application/json", POST_CAP, "/arrange")
    if bad:
        _drain(handler)
        return _send_json(handler, {"ok": False, "words": bad[1]}, bad[0])
    raw = handler.rfile.read(int(handler.headers.get("Content-Length").strip()))
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        body = None
    if not isinstance(body, dict):
        return _send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 400)
    code, out = save_from_page(body)
    _send_json(handler, out, code)


def trouble_words(e, other=None):
    return e.words if isinstance(e, kit_mod.RecordUnread) else other or CANT_REACH


def handle_post(handler, path, query):
    try:
        if path == "/arrange":
            return _post_arrange(handler)
        return handler.send_error(404)
    except (Exception, SystemExit) as e:
        log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _send_json(handler, {"ok": False, "words": trouble_words(e)}, 500)
        except (Exception, SystemExit):
            pass


def page_address(kit, piece):
    base = server_base()
    if not base:
        return None
    return f"{base}/arrange.html?kit={quote(kit.name)}&piece={piece}"


def server_base():
    import home
    u = home.url()
    if not u:
        return None
    base = u.rsplit("/", 1)[0]
    for _ in range(40):
        try:
            if b"<title>One moment</title>" not in this_computer.open_local(base + "/home", timeout=3).read(700):
                break
        except Exception:
            pass
        time.sleep(0.25)
    return base


def cmd_open(kit, piece):
    listed = kit_by_name(kit.name)
    if listed is None or listed.resolve() != kit.resolve():
        say(f"STOP: \"{kit.name}\" isn't in {posts.CONTENT_NAME}, so the page can't show it.")
        return 1
    if single_without_photos(kit) and not kit_mod.photo_files(kit_mod.photos_dir(kit)):
        say("STOP: " + SINGLE_NO_PHOTOS)
        return 1
    if not sheet_rows(kit):
        if kit_mod.sheet(kit) != 0 or not sheet_rows(kit):
            say("STOP: couldn't number this shoot's photos. Are they where the kit says they are?")
            return 1
    got = make_previews(kit)
    if got.get("cant"):
        say(f"STOP: {got['cant']} " + ("Run this again once it is added." if got.get("cant_kind") == "addon"
                                       else "Run this again once that is done."))
        return 1
    if got["missing"] or got["failed"]:
        say(f"({got['missing'] + got['failed']} of {got['of']} photos couldn't be read right now; the page will say so.)")
        if got.get("why"):
            say(f"({got['why']})")
    if got.get("later") and got.get("full"):
        say(f"({got['later']} of {got['of']} photos weren't ready yet: the drive this post kit is on is full. Once "
            "there's some room on it, opening the page again makes them.)")
    elif got.get("later"):
        say(f"({got['later']} of {got['of']} photos weren't ready yet: something on this {this_computer.COMPUTER} kept "
            "their copies busy, most often the virus checker. The page makes them when it opens.)")
    _, p = sync(kit, piece)
    if p is None:
        say("STOP: couldn't read this shoot's numbered list. Nothing was changed.")
        return 1
    addr = page_address(kit, piece)
    if not addr:
        say("STOP: couldn't start the page server.")
        return 2
    n = len(p["now"]["nums"])
    say(f"{n} photo{'s' if n != 1 else ''} in the {piece}, {got['of']} in the shoot.")
    say(addr)
    return 0


def apply_reel(kit, dry=False):
    with locked(kit_lock(kit)):
        data, p = sync(kit, "reel")
        if p is None:
            say("STOP: couldn't read this shoot's numbered list (kit.py sheet makes it). Nothing was changed.")
            return 2
        nums, marks = list(p["now"]["nums"]), list(p["now"]["marks"])
        if not nums:
            say("STOP: no photos are picked for this reel yet.")
            return 2
        text = pick_text(nums, marks)
        rec = kit_mod.load_rec(kit)
        picks = dict(rec.get("picks") or {})
        old = list(picks.get("reel") or [])
        new_marks = {str(n): m for n, m in zip(nums, marks) if m in ("+", "-")}
        if dry:
            say("Reel picks: " + text)
            return 0
        if old != nums or (rec.get("reel_marks") or {}) != new_marks:
            keep_cover = (not picks.get("cover") and (kit / "Covers" / "Reel cover.jpg").exists()
                          and old and type(old[0]) is int and old[0] != nums[0])

            def note(r):
                pk = dict(r.get("picks") or {})
                if keep_cover and not pk.get("cover"):
                    pk["cover"] = [old[0]]
                pk["reel"] = nums
                r["picks"] = pk
                r["reel_marks"] = new_marks

            kit_mod.update_rec(kit, note)
        if p.get("synced") != text:
            p["synced"] = text
            save(kit, data)
        took(kit.name, "reel")
    say("Reel picks: " + text)
    return 0


def _job_line(res, n):
    if res["state"] == "done":
        return "done", (f"Done. {n} slide{'s' if n != 1 else ''} {'are' if n != 1 else 'is'} in your Carousel folder."
                        + kit_mod.aside_words(None, res.get("theirs") or [], page=True))
    if res["state"] in ("same", "none"):
        return "same", IN_ORDER
    if res.get("why") in ("vault", "points") and res.get("detail"):
        return "problem", str(res["detail"])
    photos = res.get("photos") or []
    if res.get("why") in ("photo", "make") and photos:
        if res.get("detail"):
            return "problem", (f"Couldn't make the slides: photo {photos[0]} can't be opened on this {this_computer.COMPUTER} yet. "
                               + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.")
        return "problem", f"Couldn't make the slides: photo {photos[0]} can't be read. Is the drive plugged in? " + LEFT_AS_WAS
    if res.get("why") == "tools":
        return "problem", (f"Couldn't make the slides: this {this_computer.COMPUTER} needs one free add-on first. "
                           + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.")
    if res.get("why") == "long" and res.get("deep"):
        return "problem", (f"Couldn't make the slides: this post kit's folder sits too deep in other folders on this "
                           f"{this_computer.COMPUTER}. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.")
    if res.get("why") == "long":
        return "problem", (f"Couldn't make the slides: a slide's name would be too long for this {this_computer.COMPUTER} "
                           "to open. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.")
    if res.get("why") == "move" or res.get("left"):
        return "problem", NOT_FINISHED
    if res.get("why") == "clash":
        return "problem", IN_THE_WAY
    return "problem", "Couldn't make the slides. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out."


def _pressed(p):
    h = p.get("happy") if isinstance(p, dict) else None
    if not isinstance(h, dict) or type(h.get("rev")) is not int or not isinstance(h.get("nums"), list):
        return None
    if h.get("stamp") != p.get("stamp") or any(type(n) is not int for n in h["nums"]):
        return None
    return h


def _take_carousel(kit, nums):
    data, p = sync(kit, "carousel")
    if list((kit_mod.load_rec(kit).get("picks") or {}).get("carousel") or []) != list(nums):
        def note(rec):
            picks = dict(rec.get("picks") or {})
            picks["carousel"] = list(nums)
            rec["picks"] = picks
        kit_mod.update_rec(kit, note)
    if p is not None and p.get("synced") != pick_text(nums):
        p["synced"] = pick_text(nums)
        save(kit, data)
    return p


@contextlib.contextmanager
def _job_hold(kit, wait):
    f = None
    if fcntl is not None:
        try:
            make_folder(job_lock(kit).parent)
            f = open(job_lock(kit), "a", encoding="utf-8")
        except OSError:
            f = None
    got = True
    end = time.time() + wait
    while f is not None:
        held = this_computer.try_lock(f)
        if held:
            break
        if held is None:
            f.close()
            f = None
            break
        if time.time() > end:
            got = False
            break
        time.sleep(0.05)
    try:
        yield got
    finally:
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


def run_carousel_job(kit):
    with _job_hold(kit, 3.0) as mine:
        if not mine:
            log(f"slide job for {kit.name}: another job is at work; left to it")
            return 0
        was = read_job(kit) or {}
        queued = was.get("state") == "queued" and type(was.get("rev")) is int
        rev = was["rev"] if queued else -1
        n = was.get("count") if queued and type(was.get("count")) is int else 0
        loops = 0
        try:
            while True:
                loops += 1
                with locked(kit_lock(kit)):
                    data, p = sync(kit, "carousel")
                    if p is None:
                        write_job(kit, "problem", "Couldn't make the slides. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.", rev, n)
                        return 1
                    happy = _pressed(p)
                    if happy:
                        nums, rev = list(happy["nums"]), happy["rev"]
                    else:
                        nums, rev = list(p["now"]["nums"]), int(p["now"].get("rev") or 0)
                    n = len(nums)
                    was = read_job(kit) or {}
                    if loops == 1 and was.get("state") in ("done", "same") and was.get("rev") == rev and kit_mod.carousel_in_order(kit, nums):
                        return 0
                    write_job(kit, "running", MAKING, rev, n)

                def take(nums=nums):
                    with locked(kit_lock(kit)):
                        _take_carousel(kit, nums)

                res = kit_mod.rebuild_carousel(kit, nums, take=take)
                state, line = _job_line(res, n)
                with locked(kit_lock(kit)):
                    p = sync(kit, "carousel")[1]
                    newer = _pressed(p)
                    if newer and newer["rev"] != rev and loops < JOB_LOOPS:
                        continue
                    write_job(kit, state, line, rev, n)
                    log(f"slide job for {kit.name}: {state} (counter {rev}, {n} slides; {res.get('made', 0)} made, {res.get('aside', 0)} set aside"
                        + (f"; {res.get('why')}: {res.get('detail') or res.get('files') or res.get('photos')}" if state == "problem" else "") + ")")
                    return 0 if state != "problem" else 1
        except (Exception, SystemExit) as e:
            log(f"slide job for {kit.name} failed: {e.__class__.__name__}: {str(e)[:200]}")
            try:
                moving = bool(kit_mod._moving(kit)) or not (kit / ".kit").is_dir()
            except (Exception, SystemExit):
                moving = True
            try:
                write_job(kit, "problem", NOT_FINISHED if moving else "Couldn't make the slides. " + LEFT_AS_WAS + " Tell the Assistant and it'll sort it out.", rev, n)
            except OSError as e2:
                log(f"slide job for {kit.name}: its state could not be written down ({e2.__class__.__name__})")
            return 1


def apply_carousel(kit, dry=False, as_it_is=False):
    with locked(kit_lock(kit)):
        data, p = sync(kit, "carousel")
        if p is None:
            say("STOP: couldn't read this shoot's numbered list (kit.py sheet makes it). Nothing was changed.")
            return 2
        pressed = None if as_it_is else _pressed(p)
        if pressed and any(w["kit"] == kit.name and w["piece"] == "carousel" for w in waiting()):
            nums, rev = list(pressed["nums"]), pressed["rev"]
        else:
            nums, rev = list(p["now"]["nums"]), int(p["now"].get("rev") or 0)
        moved_since = nums != list(p["now"]["nums"])
    lim = LIMITS["carousel"]
    if len(nums) < lim["min"]:
        say("STOP: a carousel needs at least 2 photos, and this one has " + str(len(nums)) + ". Nothing was changed.")
        return 2
    if len(nums) > lim["max"]:
        say(f"STOP: Instagram allows up to {lim['max']} photos in a carousel, and this one has {len(nums)}. Nothing was changed.")
        return 2
    if dry:
        plan = kit_mod.carousel_plan(kit, kit_mod.load_rec(kit), nums)
        say("Carousel picks: " + pick_text(nums))
        if plan.get("ok"):
            say(f"Would make {len(plan['make'])} new slide{'s' if len(plan['make']) != 1 else ''} and set {len(plan['aside'])} earlier one{'s' if len(plan['aside']) != 1 else ''} aside. Nothing was changed.")
        return 0
    with _job_hold(kit, 120.0) as mine:
        if not mine:
            say("STOP: this shoot's slides are being made by the page right now. Nothing was changed. Try again in a moment.")
            return 2

        def take():
            with locked(kit_lock(kit)):
                _take_carousel(kit, nums)

        res = kit_mod.rebuild_carousel(kit, nums, take=take)
        state, line = _job_line(res, len(nums))
        if state == "problem":
            say("Carousel picks: " + pick_text(nums))
            say("STOP: " + kit_mod.carousel_trouble(res).strip("()"))
            return 1
        with locked(kit_lock(kit)):
            p = sync(kit, "carousel")[1]
            write_job(kit, state, line, rev, len(nums))
            newer = _pressed(p)
            again = bool(newer) and newer["rev"] > rev and list(newer["nums"]) != nums
            if again:
                write_job(kit, "queued", MAKING, newer["rev"], len(newer["nums"]))
            else:
                took(kit.name, "carousel")
    if again:
        start_job(kit)
    say("Carousel picks: " + pick_text(nums))
    if state == "same":
        say(f"Carousel: the {len(nums)} slides were already in this order. Nothing was changed.")
    else:
        say(f"Carousel: {len(nums)} slides are in the Carousel folder, in this order ({res.get('made', 0)} new; "
            f"{res.get('aside', 0)} earlier one{'s' if res.get('aside', 0) != 1 else ''} set aside in the kit's hidden folder, not deleted).")
    aside = res.get("theirs") or kit_mod.theirs_last_time(kit)
    if aside:
        say(kit_mod.aside_words(kit, aside))
    if moved_since and not again:
        say("Page: they have moved photos on the page since they pressed the button, and have not pressed it again. "
            "These slides are the order the button was pressed on; what they moved since is still on the page, not made.")
    if kit_mod.canva_behind(kit_mod.load_rec(kit)):
        say("Canva: this kit's Canva slides were made from the earlier photos and still show them.")
    return 0


def say_damaged(kit, since=False):
    p = arrange_path(kit)
    kept = sorted(p.parent.glob("arrange.damaged-*.json")) if since else []
    if kept:
        say(OUR_WORDS["order_damaged"].format(file=kept[-1]))
    elif record_file.look(p)[0] == "damaged" and record_file.look(record_file.prev_path(p))[0] != "ok":
        say(OUR_WORDS["order_damaged"].format(file=p))


def cmd_earlier(kit, piece):
    p = load(kit).get(piece) or {}
    say_damaged(kit, since=True)
    es = p.get("earlier") or []
    if not es:
        say("Nothing has been replaced.")
        return 0
    for e in es:
        was = ("; it was: " + ", ".join(str(x) for x in e["was"])) if isinstance(e.get("was"), list) else ""
        say(f"{e.get('replaced') or e.get('at')}: {pick_text(e['nums'], e.get('marks'))}   (by {e.get('by', 'you')}; {e.get('why', '')}{was})")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show").add_argument("words")
    pv = sub.add_parser("previews"); pv.add_argument("words"); pv.add_argument("--quiet-on-unreadable", action="store_true", help="the page's own background run: do not try again a photo that could not be read last time")
    o = sub.add_parser("open"); o.add_argument("words"); o.add_argument("--piece", default="reel")
    a_ = sub.add_parser("apply"); a_.add_argument("words"); a_.add_argument("--piece", default="reel"); a_.add_argument("--dry", action="store_true")
    a_.add_argument("--job", action="store_true", help="how the carousel page's own button runs it: on its own, writing its state for the page")
    a_.add_argument("--as-it-is", action="store_true", help="the carousel: make the order as it is on the page right now, even if the button was pressed on an earlier one")
    sub.add_parser("waiting")
    t = sub.add_parser("took"); t.add_argument("words"); t.add_argument("--piece")
    e = sub.add_parser("earlier"); e.add_argument("words"); e.add_argument("--piece", default="reel")
    a = ap.parse_args()
    _own_output()
    import fresh
    fresh.announce()

    if a.cmd == "waiting":
        ws = waiting()
        for w in ws:
            say(waiting_line(w))
        if not ws:
            say("Nothing is waiting.")
        return 0
    if getattr(a, "piece", None) and a.piece not in PIECES and a.cmd in ("open", "apply", "earlier"):
        say(f"STOP: only the reel and the carousel have a page so far (asked for: {a.piece}).")
        return 1
    kit = kit_mod.find_kit(a.words)
    if a.cmd == "show":
        rec = kit_mod.load_rec(kit)
        rows = sheet_rows(kit)
        say(f"{rec.get('name') or kit.name}  ({kit.name})")
        say(f"  Photos on the numbered list: {len(rows)}" + ("" if rows else "  (none yet: kit.py sheet)"))
        say(f"  Stamp: {sheet_stamp(kit) or '(no list)'}")
        return 0
    if a.cmd == "apply":
        say_damaged(kit)
    if a.cmd == "previews":
        got = make_previews(kit, retry=not a.quiet_on_unreadable)
        if got.get("cant"):
            say(got["cant"])
            return 1
        if got["made"]:
            say(f"made {got['made']}" + (f", already there {got['there']}" if got["there"] else "") + f" in {got['seconds']} s")
        else:
            say(f"already there {got['there']} in {got['seconds']} s")
        if got["missing"]:
            say(f"can't be reached right now: {got['missing']}")
        if got["failed"]:
            say(f"couldn't be read: {got['failed']}")
            if got.get("why"):
                say(f"  {got['why']}")
        if got.get("later"):
            say(f"not made yet: {got['later']}")
            if got.get("full"):
                say("  The drive this post kit is on is full. None of them was marked as unreadable; once there's "
                    "some room on it, running this again makes them.")
            else:
                say(f"  Something on this {this_computer.COMPUTER} kept their copies busy, most often the virus checker. "
                    "None of them was marked as unreadable; running this again makes them.")
        return 0 if not got["failed"] and not got.get("later") else 1
    try:
        if a.cmd == "open":
            return cmd_open(kit, a.piece)
        if a.cmd == "apply":
            if a.piece == "carousel":
                return run_carousel_job(kit) if a.job else apply_carousel(kit, a.dry, a.as_it_is)
            return apply_reel(kit, a.dry)
        if a.cmd == "took":
            n = took(kit.name, a.piece)
            say("Cleared." if n else "Nothing was waiting for that one.")
            return 0
    except Unreadable as e:
        say(OUR_WORDS["order_unread"].format(file=e.path))
        return 2
    except Busy:
        say("STOP: this shoot's order is being written by something else right now. Nothing was changed. Try again in a moment.")
        return 2
    except kit_mod.RecordUnread:
        raise
    except OSError as e:
        say(f"STOP: {kit_mod._plain_os(e)}. Nothing was lost. Run this again once that is put right.")
        return 1
    if a.cmd == "earlier":
        try:
            return cmd_earlier(kit, a.piece)
        except Unreadable as e:
            say(OUR_WORDS["order_unread"].format(file=e.path))
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
