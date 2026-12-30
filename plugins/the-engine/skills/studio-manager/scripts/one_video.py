#!/usr/bin/env python3
"""A single post made from one video."""
import argparse
import json
import os
import secrets
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import new_shoot
import posts
import addons
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
JOB = HOME / "one-video-job.json"
LOCK = HOME / "one-video.lock"
LOG_NAME = "one-videos.json"
LOG_PREV = "one-videos.prev.json"
MARK = "single"
MAKING = "single-post"
KINDS = ("talking", "clip")
FOLDER_FOR = {"talking": "Talking", "clip": "Footage"}
VIDEO_EXTS = (".mov", ".mp4", ".m4v")
FOLDERS = ("Photos", "Footage", "Talking")
NAME_MOST = 60
NAMES_MOST = 200
ROOM_SPARE = 1 << 30
CLIP_KIND = "broll"

WORDS = {
    "starting": "Looking at your video…",
    "working": "Copying your video in and checking it. A long video takes a minute…",
    "done": "Done. Opening it now…",
    "no_file": "I can't see that video right now. Nothing was copied.",
    "not_video": "That isn't a video I can use: pick a .mov, .mp4 or .m4v file. Nothing was copied.",
    "empty": "That video file is empty. Nothing was copied.",
    "inside": "That video is already in your Assistant folder. Open its shoot or its single post instead.",
    "unplugged": new_shoot.WORDS["unplugged"],
    "no_place": new_shoot.WORDS["no_place"],
    "room": "There isn't room for this video on the drive your Assistant folder is on: it needs about {need}, and {free} is free. Nothing was copied.",
    "held": "Something stopped the copy part way: {why}. Nothing is lost and your video wasn't moved; pick the same video again to finish.",
    "mismatch": "The copy did not match your video, so it is not in. Your video wasn't moved. Pick it again to try again, or tell the Assistant.",
    "too_many_names": "\"{name}\" couldn't be given a name of its own. Nothing was written over. Tell the Assistant.",
    "too_deep": "That single post's folder would sit too deep in folders for this PC. Tell the Assistant.",
    "busy": "A video is being copied in right now. One moment.",
    "stopped": "The copy stopped before it finished. Nothing is lost; pick the same video again to finish.",
    "unread": "I can't read that single post's record right now, so nothing was changed. Try again in a moment.",
    "log_unread": "I can't read my own notes about your single posts right now, so nothing was copied. Try again in a moment.",
}


class Trouble(Exception):
    pass


def _ours(t):
    got = Trouble(str(t))
    got.chat = getattr(t, "chat", str(t))
    return got


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError, ValueError):
        pass


_json = new_shoot._json
_write_whole = new_shoot._write_whole
_fold = new_shoot._fold
_listing = new_shoot._listing
_listed = new_shoot._listed


def go(kit_folder):
    q = quote(kit_folder, safe="")
    return {"talking": "/talking.html?kit=" + q,
            "clip": "/reel.html?kit=" + q + ("&kind=" + CLIP_KIND if CLIP_KIND else "")}


def is_single(rec):
    return isinstance(rec, dict) and rec.get(MARK) is True


def is_single_kit(kit):
    return is_single(_json(Path(kit) / ".kit" / "kit.json"))


def refusal(h, src, kind):
    try:
        src = Path(src).expanduser().resolve()
        if not src.is_file():
            return "no_file"
    except (OSError, RuntimeError):
        return "no_file"
    if src.suffix.lower() not in VIDEO_EXTS or src.name.startswith("."):
        return "not_video"
    try:
        if src.stat().st_size <= 0:
            return "empty"
    except OSError:
        return "no_file"
    if new_shoot._inside(src.parent, h / posts.CONTENT_NAME) or new_shoot._inside(src.parent, h / ".studio"):
        return "inside"
    if kind == "talking" and not addons.talking_possible():
        return this_computer.NO_TALKING_PC
    return None


def _size(n):
    return new_shoot._size(n)


def _room(where, need):
    free = this_computer.free_bytes(where)
    if free is not None and need + ROOM_SPARE > free:
        raise Trouble(WORDS["room"].format(need=_size(need), free=_size(free)))


def video_name(src):
    return this_computer.safe_name(posts.clean_name(Path(src).stem), limit=NAME_MOST, fallback="Video") or "Video"


def video_date(src):
    try:
        import clips
        when, _how = clips.recorded(src)
    except Exception:
        when = None
    return when or datetime.now().isoformat(timespec="seconds")


def free_folder(name, taken):
    taken = {_fold(n) for n in taken}
    for i in range(1, NAMES_MOST + 1):
        cand = name if i == 1 else f"{name} {i}"
        if cand and not cand.startswith(".") and _fold(cand) not in taken:
            return cand, cand
    raise Trouble(WORDS["too_many_names"].format(name=name))


def free_file(name, listing):
    taken = {_fold(n) for n in listing}
    stem, ext = os.path.splitext(name)
    cand, i = name, 2
    while _fold(cand) in taken:
        if i > NAMES_MOST:
            raise Trouble(WORDS["too_many_names"].format(name=name))
        cand, i = f"{stem} ({i}){ext}", i + 1
    return cand


def log_path(h):
    return h / ".studio" / LOG_NAME


def _log_file(p):
    p = Path(p)
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return "none", None
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        return "damaged", None
    if not isinstance(d, dict) or not isinstance(d.get("runs"), list):
        return "damaged", None
    return "ok", d


def _keep_damaged(p):
    p = Path(p)
    stamp = datetime.now().strftime("%Y-%m-%d %H%M%S")
    names = _listing(p.parent)
    base = f"{Path(LOG_NAME).stem}.damaged-{stamp}"
    cand, i = base + ".json", 2
    while _listed(names, cand) is not None:
        cand, i = f"{base} ({i}).json", i + 1
    try:
        raw = p.read_bytes()
        with open(p.parent / cand, "xb") as f:
            f.write(raw)
    except OSError:
        raise Trouble(WORDS["log_unread"])


def read_log(h):
    try:
        state, d = _log_file(log_path(h))
        if state == "ok":
            pass
        else:
            if state == "damaged":
                _keep_damaged(log_path(h))
            pstate, d = _log_file(log_path(h).with_name(LOG_PREV))
            if pstate != "ok":
                d = {"runs": []}
            if state == "damaged":
                _write_whole(log_path(h), d)
    except OSError:
        raise Trouble(WORDS["log_unread"])
    return {"runs": [r for r in d["runs"] if isinstance(r, dict) and isinstance(r.get("kit"), str) and isinstance(r.get("copies"), list)]}


def write_log(h, log):
    p = log_path(h)
    try:
        state, was = _log_file(p)
    except OSError:
        raise Trouble(WORDS["log_unread"])
    if state == "ok" and was != log:
        _write_whole(p.with_name(LOG_PREV), was)
    _write_whole(p, log)
    try:
        posts.hide(h / ".studio")
    except Exception:
        pass


def folder_run(kit):
    try:
        got = (Path(kit) / ".kit" / MAKING).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        got = ""
    if not got:
        got = _json(Path(kit) / ".kit" / "kit.json").get("run")
    return got if isinstance(got, str) else ""


def earlier_run(h, src, log):
    content = h / posts.CONTENT_NAME
    names = _listing(content)
    where = str(Path(src).resolve())
    for run in reversed(log["runs"]):
        if not this_computer.same_place(run.get("from", ""), where):
            continue
        spelled = _listed(names, run["kit"])
        if spelled is None or not (content / spelled).is_dir() or (content / spelled).is_symlink():
            continue
        if not isinstance(run.get("id"), str) or not run["id"] or folder_run(content / spelled) != run["id"]:
            continue
        run["kit"] = spelled
        return run
    return None


def _copy_there(into, entry):
    if not isinstance(entry.get("dst"), str):
        return None
    spelled = _listed(_listing(into), entry["dst"])
    if spelled is None:
        return None
    try:
        f = Path(into) / spelled
        if f.is_symlink() or not f.is_file() or f.stat().st_size != entry.get("size"):
            return None
    except OSError:
        return None
    return spelled


def _same_file(entry, st):
    return entry.get("size") == st.st_size and entry.get("mtime_ns") == st.st_mtime_ns


_HOLDS_LOCK = False


def _running(d):
    if new_shoot._alive(d.get("pid")) is False:
        return False
    if d.get("lock") is not True:
        return True
    try:
        with open(LOCK, "ab") as f:
            if this_computer.try_lock(f):
                this_computer.unlock(f)
                return False
    except OSError:
        pass
    return True


def job_write(**facts):
    if _HOLDS_LOCK:
        facts["lock"] = True
    try:
        _write_whole(JOB, dict(facts, pid=os.getpid(), when=datetime.now().isoformat(timespec="seconds")))
    except OSError:
        pass


def job_write_pid(pid):
    d = _json(JOB)
    if d.get("state") == "working" and not d.get("kit"):
        try:
            _write_whole(JOB, dict(d, pid=pid))
        except OSError:
            pass


def job():
    d = _json(JOB)
    gone = d.get("state") == "working" and not _running(d)
    if gone:
        now = _json(JOB)
        if now and now != d:
            d, gone = now, now.get("state") == "working" and not _running(now)
    state = d.get("state") if d.get("state") in ("working", "done", "stopped") else "none"
    out = {"state": state, "words": str(d.get("words") or "")}
    if gone:
        out.update(state="stopped", words=WORDS["stopped"])
    if state == "done" and isinstance(d.get("kit"), str) and d.get("as") in KINDS:
        out["kit"] = d["kit"]
        out["as"] = d["as"]
        out["go"] = go(d["kit"])
    return out


def singles():
    h = posts.home()
    if not h:
        return []
    content = h / posts.CONTENT_NAME
    out = []
    for name in sorted(_listing(content)):
        if name.startswith("."):
            continue
        d = content / name
        try:
            if d.is_symlink() or not d.is_dir():
                continue
        except OSError:
            continue
        rec = _json(d / ".kit" / "kit.json")
        if not is_single(rec) or rec.get("singles") is True:
            continue
        kind = rec.get("single_as") if rec.get("single_as") in KINDS else "clip"
        made = rec.get("made") if isinstance(rec.get("made"), str) else ""
        out.append({"folder": name, "name": str(rec.get("name") or name), "date": rec.get("date") if isinstance(rec.get("date"), str) else "",
                    "as": kind, "go": go(name), "_made": made})
    out.sort(key=lambda s: (s["_made"], s["date"], s["folder"]), reverse=True)
    for s in out:
        s.pop("_made")
    return out


def make(file, kind, progress=None):
    import kit as kit_mod
    if kind not in KINDS:
        raise Trouble(WORDS["not_video"])
    progress = progress or (lambda **k: None)
    h, there = new_shoot_home()
    src = Path(file).expanduser()
    no = refusal(h, src, kind)
    if no:
        raise Trouble(WORDS.get(no, no))
    src = src.resolve()
    st = src.stat()
    folder = FOLDER_FOR[kind]
    old = earlier_run(h, src, read_log(h)) if there else None
    in_already = False
    if old:
        e = next((c for c in old["copies"] if isinstance(c, dict) and c.get("as") == kind), None)
        in_already = bool(e and e.get("done") and _same_file(e, st)
                          and _copy_there(h / posts.CONTENT_NAME / old["kit"] / folder, e) is not None)
    if not in_already:
        _room(h if there else h.parent, st.st_size)
    h, made_home = new_shoot.ensure_home()
    if made_home:
        say(f"Made \"{posts.HOME_NAME}\" at {h} for their posts.")
    content = h / posts.CONTENT_NAME
    content.mkdir(parents=True, exist_ok=True)
    log = read_log(h)
    run = earlier_run(h, src, log)
    if run is None:
        when = video_date(src)
        name, folder_name = free_folder(video_name(src), _listing(content))
        kit = content / folder_name
        if this_computer.WINDOWS and kit_mod._kit_too_long(kit):
            raise Trouble(WORDS["too_deep"])
        run = {"id": secrets.token_hex(8), "from": str(src), "picked": src.name, "kit": folder_name, "name": name, "date": when[:10],
               "started": datetime.now().isoformat(timespec="seconds"), "status": "copying", "copies": []}
        log["runs"].append(run)
        say(f"A single post: \"{folder_name}\" from {src.name}.")
    else:
        run["status"] = "copying"
        run["again"] = datetime.now().isoformat(timespec="seconds")
        say(f"This video made \"{run['kit']}\" before: going back to it.")
    kit = content / run["kit"]
    rec_file = kit / ".kit" / "kit.json"
    if rec_file.exists() and not is_single(_json(rec_file)):
        raise Trouble(WORDS["unread"])
    into = kit / folder
    entry = next((c for c in run["copies"] if isinstance(c, dict) and c.get("as") == kind), None)
    if entry is None:
        entry = {"as": kind, "folder": folder, "dst": free_file(src.name, _listing(into))}
        run["copies"].append(entry)
    elif not (entry.get("done") and _same_file(entry, st)):
        entry["done"] = False
    if not entry.get("done"):
        entry.update(size=st.st_size, mtime_ns=st.st_mtime_ns)
    write_log(h, log)
    if not kit.exists():
        making = content / f".single-post-{run['id']}"
        try:
            (making / ".kit").mkdir(parents=True, exist_ok=True)
            (making / ".kit" / MAKING).write_text(run["id"], encoding="utf-8")
            if _listed(_listing(content), run["kit"]) is not None:
                raise FileExistsError(run["kit"])
            os.rename(making, kit)
        except OSError as ex:
            raise Trouble(WORDS["held"].format(why=posts.could_not(ex)))
    elif folder_run(kit) != run["id"]:
        raise Trouble(WORDS["unread"])
    (kit / ".kit").mkdir(parents=True, exist_ok=True)
    try:
        posts.hide(kit / ".kit")
    except OSError:
        pass
    for sub in FOLDERS:
        (kit / sub).mkdir(parents=True, exist_ok=True)
    aside = kit / ".kit" / "copies-set-aside"
    spelled = _listed(_listing(into), entry["dst"])
    if entry.get("done") and _copy_there(into, entry) is not None:
        pass
    else:
        progress(state="working", words=WORDS["working"])
        try:
            got = posts.copy_checked(src, into / (spelled or entry["dst"]), aside=aside)
            if got is None and spelled is not None:
                entry["dst"] = free_file(src.name, _listing(into))
                write_log(h, log)
                got = posts.copy_checked(src, into / entry["dst"], aside=aside)
        except OSError as ex:
            write_log(h, log)
            raise Trouble(WORDS["held"].format(why=posts.could_not(ex)))
        entry["done"] = got is not None
        if got:
            entry["sha256"] = got
        else:
            run["status"] = "problems"
            write_log(h, log)
            raise Trouble(WORDS["mismatch"])
        write_log(h, log)
    hid = kit / ".kit"
    hid.mkdir(parents=True, exist_ok=True)
    if not (hid / "sheet.json").exists():
        _write_whole(hid / "sheet.json", {MARK: True, "folder": str(kit / "Photos"), "photos": [], "retired": []})
    try:
        posts.hide(hid)
    except Exception:
        pass
    if rec_file.is_file():
        def note(rec):
            rec["single_as"] = kind
        kit_mod.update_rec(kit, note)
    else:
        kit_mod.save_rec(kit, {"name": run["name"], "date": run["date"], "folder": run["kit"], MARK: True, "source": "one-video", "run": run["id"],
                               "picked_from": run["picked"], "single_as": kind, "photos": [],
                               "made": datetime.now().isoformat(timespec="seconds")})
    run["status"] = "done"
    run["finished"] = datetime.now().isoformat(timespec="seconds")
    write_log(h, log)
    return kit, kind


def new_shoot_home():
    try:
        return new_shoot.where_home()
    except new_shoot.Trouble as t:
        raise _ours(t)


def _locked_make(file, kind, progress):
    import kit as kit_mod
    HOME.mkdir(parents=True, exist_ok=True)
    with kit_mod._held(LOCK, 2.0) as got:
        if got is False:
            return None
        try:
            return make(file, kind, progress)
        except new_shoot.Trouble as t:
            raise _ours(t)


def run_job(file, kind):
    import kit as kit_mod
    global _HOLDS_LOCK
    HOME.mkdir(parents=True, exist_ok=True)
    with kit_mod._held(LOCK, 2.0) as got:
        if got is False:
            say("Another video is being copied in right now.")
            return 3
        _HOLDS_LOCK = got == "held"
        try:
            return _run_job(file, kind)
        finally:
            _HOLDS_LOCK = False


def _run_job(file, kind):
    job_write(state="working", words=WORDS["starting"])
    try:
        try:
            kit, kind = make(file, kind, lambda **k: job_write(**k))
        except new_shoot.Trouble as t:
            raise _ours(t)
    except Trouble as t:
        job_write(state="stopped", words=str(t))
        say("STOP: " + str(t))
        return 1
    except (Exception, SystemExit) as e:
        job_write(state="stopped", words=WORDS["stopped"])
        say(f"STOP: {e.__class__.__name__}: {str(e)[:200]}")
        return 1
    job_write(state="done", words=WORDS["done"], kit=kit.name, **{"as": kind})
    say(f"Done: {kit.name}")
    return 0


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="make a single post from one video (copied and checked, never moved)")
    mk.add_argument("file")
    mk.add_argument("--as", dest="kind", choices=KINDS, required=True,
                    help="talking: they talk to the camera in it (the talking reel page); clip: a clip with no talking (the reel page's B-roll)")
    mk.add_argument("--job", action="store_true", help="the page server's run: follow it in one-video-job.json")
    sub.add_parser("list", help="the single posts, newest first")
    sub.add_parser("status", help="what the page follows, as JSON")
    a = ap.parse_args()
    if a.cmd == "status":
        say(json.dumps(job(), ensure_ascii=False))
        return 0
    if a.cmd == "list":
        got = singles()
        if not got:
            say("No single posts yet.")
        for s in got:
            say(f"{s['folder']}  ({'talking to camera' if s['as'] == 'talking' else 'a clip'})  {s['go'][s['as']]}")
        return 0
    if a.job:
        return run_job(a.file, a.kind)
    try:
        got = _locked_make(a.file, a.kind, None)
    except Trouble as t:
        say("STOP: " + getattr(t, "chat", str(t)))
        return 1
    if got is None:
        say("STOP: " + WORDS["busy"])
        return 3
    kit, kind = got
    say(f"Single post: {kit.name}. Its page: {go(kit.name)[kind]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
