#!/usr/bin/env python3
"""Just one video (Nicole's v33, section 1): a reel from ONE video, with no folder to make and no post kit to name.

Nicole: "It should allow me to just select one video, you know, rather than forcing me to make a folder... we should
have post kits, but we should also have just singular content." Beside "+ A new shoot" in the home page's Create a
reel box there is "Just one video": they say what kind of video it is (talking to camera, or a clip), pick the file
in the computer's own file window, and land on the page for it (the talking reel page, or the reel page's B-roll).

Where it lives (her words: "out of sight ... a 'Single posts' place they can find again from home"): the Assistant
makes the home itself, a SINGLE POST. It is a real post kit folder in Your Content (so every page that works on a kit
works on it: the cut, the CapCut project, the queue), named for the video's file name, with
`"single": true` in its record. They never name it and never manage it. A single post is not a shoot: every list of
shoots leaves it out (posts.kits), My vault leaves it out, and it is found again under "Single posts" in the
Create a reel box.

    one video is COPIED, never moved: the file they picked is only read;
    checked: posts.copy_checked, the backup's way (a hash while writing to a partial name, put in place, read back
    and compared); a copy that does not match is never left as the video;
    into the folder its page reads: Talking for a talking reel, Footage for a clip;
    never over a file: a name already there is compared, never replaced; a different file under that name leaves it
    alone and the new one comes in under a free name;
    the log first: <the Assistant folder>/.studio/one-videos.json says what will be copied where before the first
    byte is written, and its hash afterwards;
    room first: the drive must hold the video with ROOM_SPARE left over, or nothing is written;
    safe to run twice: the same file picked again goes back to the single post it made (nothing copied again; asked
    for the other kind, the same single post gets the video in that page's folder too); a run cut off part way is
    finished by the next;
    a run is tied to ITS folder, never to a folder of the same name: each run has an id, written into the folder's
    own mark (.kit/single-post) from its first moment and into its record; a folder of that name that does not
    carry the run's id (theirs was put in the Trash and another video of the same file name took the name) is
    another video's single post, and this video gets one of its own. "Already in" also needs the copy there to be
    the size the log noted, not only a file of that name;
    the file is followed first: a link is resolved before any check, so what is checked is what would be copied;
    a log that can't be read is never taken for an empty one: one that is there and can't be read right now stops
    the run; a damaged one is kept aside (one-videos.damaged-<date>.json) and the version before
    (one-videos.prev.json, kept at every write) is carried on from;
    a name that is taken (a shoot, or another video of the same name) never asks anything: the single post takes
    the name with a number after it;
    the record last: a folder without .kit/kit.json is not a post kit, so a run cut off leaves nothing a page opens.

Commands (the page server runs `make --job` detached; the chat runs `make`):
    one_video.py make "<video file>" --as talking|clip [--job]
    one_video.py list                       the single posts, newest first
    one_video.py status                     what the page follows, as JSON

What the page follows is ~/.studio/one-video-job.json: {state: working | done | stopped, words, kit, as, go}. Never
a path: `kit` is the single post's folder name, `go` the page addresses for it.
"""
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
import new_shoot  # noqa: E402
import posts  # noqa: E402
import addons  # noqa: E402
import this_computer  # noqa: E402

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
JOB = HOME / "one-video-job.json"
LOCK = HOME / "one-video.lock"
LOG_NAME = "one-videos.json"            # in the Assistant folder's hidden .studio, beside new-shoots.json
LOG_PREV = "one-videos.prev.json"       # the log as it was before the newest write
MARK = "single"                         # the kit record's mark: {"single": true}
MAKING = "single-post"                  # an empty file in the folder's .kit, from its first moment (posts.kits reads it)
KINDS = ("talking", "clip")
# The folder each page reads its videos from (talking_rec.TALKING, reel_page.FOOTAGE; a test holds them equal).
FOLDER_FOR = {"talking": "Talking", "clip": "Footage"}
# The videos the two pages play (reel_page.VIDEO_EXTS; a test holds them equal).
VIDEO_EXTS = (".mov", ".mp4", ".m4v")
FOLDERS = ("Photos", "Footage", "Talking")   # made in every single post, so each page finds the folder it looks in
NAME_MOST = 60
NAMES_MOST = 200                        # "Announcement 200": past that it is a problem, not a name
ROOM_SPARE = 1 << 30                    # 1 GB left free on the drive after the copy
# Where a clip lands: the reel page's B-roll (only video clips, no photos), the one kind of reel a single video
# with no photos can make. One constant, theirs to confirm: "" would land on the chooser of the four kinds.
CLIP_KIND = "broll"

# Ours, every one a draft for Dustin and Nicole. The page shows `words`; never a path.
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
    """A stop in plain words (the page shows them as they are)."""


def _ours(t):
    """new_shoot's own stop as one of ours: str() is the page's line, and `chat` (T16: an Assistant folder from before
    was found) the chat's, with the ways on."""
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


# ---------- where a single post lands ----------

def go(kit_folder):
    """The page each kind lands on: the talking reel page, or the reel page (its B-roll: CLIP_KIND)."""
    q = quote(kit_folder, safe="")
    return {"talking": "/talking.html?kit=" + q,
            "clip": "/reel.html?kit=" + q + ("&kind=" + CLIP_KIND if CLIP_KIND else "")}


def is_single(rec):
    """Is this kit record a single post's? By the mark, never by the folder's name."""
    return isinstance(rec, dict) and rec.get(MARK) is True


def is_single_kit(kit):
    return is_single(_json(Path(kit) / ".kit" / "kit.json"))


# ---------- the checks before anything is read ----------

def refusal(h, src, kind):
    """Why this file can't be a single post, as a key of WORDS (or the words themselves), or None when it can.
    Checked before anything is written: not a file that is there; not a video the pages play; empty; one of the
    Assistant's own (in Your Content or its records: it already has a home). On a 32-bit PC a talking reel can't be
    made, so nothing is copied for one."""
    try:
        # followed first (review, Nov 30): a link named holiday.mov that points at a pdf, or at a video already in
        # Your Content, was checked by the link's own name and place and then copied from what it points at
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
    """Stop before the first byte when the drive can't hold the video with ROOM_SPARE left over. A drive that
    can't say is let be."""
    free = this_computer.free_bytes(where)
    if free is not None and need + ROOM_SPARE > free:
        raise Trouble(WORDS["room"].format(need=_size(need), free=_size(free)))


def video_name(src):
    """The single post's name: the video's file name without its ending, made safe for a folder on any drive."""
    return this_computer.safe_name(posts.clean_name(Path(src).stem), limit=NAME_MOST, fallback="Video") or "Video"


def video_date(src):
    """When the video was recorded (its own header, else the file's time), as ISO text; now when neither is there."""
    try:
        import clips
        when, _how = clips.recorded(src)
    except Exception:  # noqa: BLE001  (one odd video never stops the single post)
        when = None
    return when or datetime.now().isoformat(timespec="seconds")


def free_folder(name, taken):
    """(the single post's name, its folder name) not yet in Your Content (any capitals, any accent spelling): the
    video's own name, else with " 2", " 3" after it. Never a question. The folder is the name alone, with no
    date in it: every page's title is made from the folder's name ("My announcement talking reel"), and a single
    post is found by its video's name, not by a day."""
    taken = {_fold(n) for n in taken}
    for i in range(1, NAMES_MOST + 1):
        cand = name if i == 1 else f"{name} {i}"
        if cand and not cand.startswith(".") and _fold(cand) not in taken:
            return cand, cand
    raise Trouble(WORDS["too_many_names"].format(name=name))


def free_file(name, listing):
    """A file name not yet in the folder: the name itself, else " (2)" and on before its ending."""
    taken = {_fold(n) for n in listing}
    stem, ext = os.path.splitext(name)
    cand, i = name, 2
    while _fold(cand) in taken:
        if i > NAMES_MOST:
            raise Trouble(WORDS["too_many_names"].format(name=name))
        cand, i = f"{stem} ({i}){ext}", i + 1
    return cand


# ---------- the log ----------

def log_path(h):
    return h / ".studio" / LOG_NAME


def _log_file(p):
    """One log file read strictly: ("ok", the log) | ("none", None) when it is not there | ("damaged", None) when it
    is there and is not a log (empty, cut short, not ours). Raises OSError when it is there and can't be READ right
    now: that is never "empty" (the vault's lesson)."""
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
    """A damaged log is kept beside the log under a dated name (a checked copy, never over a file), so nothing of
    it is lost when the log is next written."""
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
    """The log of every run. Not there yet: no runs. There and can't be read right now: the run stops, nothing is
    written (review, Nov 30: it was taken for an empty log and written over, so every earlier run was forgotten
    and a video picked again made a second single post). Damaged: kept aside under a dated name, and the version
    before carries on (it is at most one write behind)."""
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
                _write_whole(log_path(h), d)        # the damaged one is kept aside; the log is a log again
    except OSError:
        raise Trouble(WORDS["log_unread"])
    return {"runs": [r for r in d["runs"] if isinstance(r, dict) and isinstance(r.get("kit"), str) and isinstance(r.get("copies"), list)]}


def write_log(h, log):
    """Whole or not at all, and the log as it was is kept beside it (one-videos.prev.json) when it was a good one."""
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
    except Exception:  # noqa: BLE001
        pass


def folder_run(kit):
    """The id of the run that made this folder: its own mark (.kit/single-post, written before anything else is in
    the folder), else its record. "" when it carries none."""
    try:
        got = (Path(kit) / ".kit" / MAKING).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        got = ""
    if not got:
        got = _json(Path(kit) / ".kit" / "kit.json").get("run")
    return got if isinstance(got, str) else ""


def earlier_run(h, src, log):
    """The run that made a single post from this very file before, when ITS single post is still in Your Content:
    the exact name in the listing, a real folder, and the folder carries this run's id (review, Nov 30: a folder
    of the same name was enough, so after theirs went to the Trash and another IMG_7.MOV took the name, picking the
    first again "went back" to the other video's single post). Newest first."""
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
            continue                    # a folder of that name, and not the one this run made
        run["kit"] = spelled
        return run
    return None


def _copy_there(into, entry):
    """Is this entry's copy in the folder: a file of that exact name, and the size the log noted for it?"""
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
    """Is the file they picked still the one this entry copied (its size and its time, as noted then)?"""
    return entry.get("size") == st.st_size and entry.get("mtime_ns") == st.st_mtime_ns


# ---------- the job record the page follows ----------

_HOLDS_LOCK = False                     # this program is the page's job, and holds LOCK until its last line is written (T51)


def _running(d):
    """T51 (v26 drive safety), as new_shoot._running: is the job of this record still running? One that says it holds the
    lock is asked for by the lock, which the computer lets go of when a program dies (after a restart its number can
    belong to some other program, and the job read as "Copying..." for ever). A record with no such word (an older
    version's job, the page's own first line) goes by its number, as before. False only when it is surely gone."""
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
        pass                        # the page's progress line is a courtesy; the copy itself never waits on it


def job_write_pid(pid):
    """The page server's own, right after it starts the job (new_shoot.job_write_pid's reason)."""
    d = _json(JOB)
    if d.get("state") == "working" and not d.get("kit"):
        try:
            _write_whole(JOB, dict(d, pid=pid))
        except OSError:
            pass


def job():
    """What the page follows: {state: none | working | done | stopped, words, kit, as, go}. A job whose process is
    gone while its record still says working is "stopped" (picking the same video again finishes it)."""
    d = _json(JOB)
    gone = d.get("state") == "working" and not _running(d)
    if gone:
        now = _json(JOB)                # it ended between the two looks: its own last line, never "stopped" over a finished one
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


# ---------- the single posts, for the Create a reel box ----------

def singles():
    """Every single post in Your Content, newest first: {folder, name, date, as, go}. Only a real folder (never a
    link) whose record carries the mark. Names and page addresses, never a path."""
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
            continue                    # (the standing Single posts kit of v35, single_posts.py, is no single post itself)
        kind = rec.get("single_as") if rec.get("single_as") in KINDS else "clip"
        made = rec.get("made") if isinstance(rec.get("made"), str) else ""
        out.append({"folder": name, "name": str(rec.get("name") or name), "date": rec.get("date") if isinstance(rec.get("date"), str) else "",
                    "as": kind, "go": go(name), "_made": made})
    out.sort(key=lambda s: (s["_made"], s["date"], s["folder"]), reverse=True)
    for s in out:
        s.pop("_made")
    return out


# ---------- making it ----------

def make(file, kind, progress=None):
    """One video becomes a single post (see the top of this file). Returns (the kit folder, the kind). Raises
    Trouble with plain words for every stop."""
    import kit as kit_mod
    if kind not in KINDS:
        raise Trouble(WORDS["not_video"])
    progress = progress or (lambda **k: None)
    h, there = new_shoot_home()                     # nothing is made until the file is known to be a video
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
        # the folder this video made before now holds a record that can't be read, or is not a single post's: nothing
        # is written into a kit we can't be sure is ours
        raise Trouble(WORDS["unread"])
    into = kit / folder
    entry = next((c for c in run["copies"] if isinstance(c, dict) and c.get("as") == kind), None)
    if entry is None:
        entry = {"as": kind, "folder": folder, "dst": free_file(src.name, _listing(into))}
        run["copies"].append(entry)
    elif not (entry.get("done") and _same_file(entry, st)):
        entry["done"] = False                       # cut off before, or the video was saved again since: copied (again)
    if not entry.get("done"):
        entry.update(size=st.st_size, mtime_ns=st.st_mtime_ns)
    write_log(h, log)                               # the plan first, before a byte is copied
    if not kit.exists():
        # the folder is made HERE, by this run: under a hidden name of the run's own first, with its mark (the run's
        # id) inside, then given its name in one step. So a folder of this name never exists without its mark: until
        # its record is written (last) no list of shoots takes it for a shoot, and no other run takes it for its own.
        # The name was read free from the exact listing under the lock; a rename onto a folder with anything in it
        # is refused by the computer itself.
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
        raise Trouble(WORDS["unread"])              # never into a folder this run did not make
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
        pass                                        # copied and checked before, and the video has not changed: left as it is
    else:
        progress(state="working", words=WORDS["working"])
        try:
            got = posts.copy_checked(src, into / (spelled or entry["dst"]), aside=aside)
            if got is None and spelled is not None:
                # the name is taken by a different file (the video saved again under the same name, or one they put
                # there by hand): compared, never replaced, and this one comes in under a free name
                entry["dst"] = free_file(src.name, _listing(into))
                write_log(h, log)
                got = posts.copy_checked(src, into / entry["dst"], aside=aside)
        except OSError as ex:
            write_log(h, log)                       # still "copying": the next run finishes it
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
        # the numbered list of a single post: a real list with no photo on it yet (reel_page.has_list takes it as a
        # list, as the vault's), so its pages open with nothing to number. Never written over one that is there.
        _write_whole(hid / "sheet.json", {MARK: True, "folder": str(kit / "Photos"), "photos": [], "retired": []})
    try:
        posts.hide(hid)
    except Exception:  # noqa: BLE001
        pass
    if rec_file.is_file():
        def note(rec):
            rec["single_as"] = kind
        kit_mod.update_rec(kit, note)
    else:                                           # the record last: without it the folder is no post kit at all
        kit_mod.save_rec(kit, {"name": run["name"], "date": run["date"], "folder": run["kit"], MARK: True, "source": "one-video", "run": run["id"],
                               "picked_from": run["picked"], "single_as": kind, "photos": [],
                               "made": datetime.now().isoformat(timespec="seconds")})
    run["status"] = "done"
    run["finished"] = datetime.now().isoformat(timespec="seconds")
    write_log(h, log)
    return kit, kind


def new_shoot_home():
    """The Assistant folder, or where it will be made, WITHOUT making anything (new_shoot.where_home), in this
    file's own words when it can't be."""
    try:
        return new_shoot.where_home()
    except new_shoot.Trouble as t:
        raise _ours(t)


def _locked_make(file, kind, progress):
    import kit as kit_mod
    HOME.mkdir(parents=True, exist_ok=True)
    with kit_mod._held(LOCK, 2.0) as got:           # one at a time, the page's job and the chat's alike
        if got is False:
            return None
        try:
            return make(file, kind, progress)
        except new_shoot.Trouble as t:              # ensure_home's own stops, in its words
            raise _ours(t)


def run_job(file, kind):
    """`make --job`: the page server's detached run; every line the page sees is in the job record. The lock is held
    from before the first line to after the last one (T51), so "is it still running?" can be asked of it."""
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
    """The job itself, with the lock held (run_job)."""
    job_write(state="working", words=WORDS["starting"])
    try:
        try:
            kit, kind = make(file, kind, lambda **k: job_write(**k))
        except new_shoot.Trouble as t:              # ensure_home's own stops, in its words
            raise _ours(t)
    except Trouble as t:
        job_write(state="stopped", words=str(t))
        say("STOP: " + str(t))
        return 1
    except (Exception, SystemExit) as e:  # noqa: BLE001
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
