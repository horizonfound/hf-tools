#!/usr/bin/env python3
"""Single posts (Nicole's v35, section 3; screenshots 03 and 04). It replaces her v33 "Just one video" (one_video.py).

Nicole: "Want to make a single post without building a whole post kit? You can do that here." For one thing that
isn't from a shoot: a talking video, a few clips just taken, a handful of photos. They add the files in the box
(new_kit_box.py, mode "single"), say what they want to make (a reel of one of the reel page's own four kinds, a
carousel or stories), and the page for it opens with the files in it.

UNDER THE HOOD it is ONE standing post kit, like the vault (her words: "so the list of shoots doesn't fill up with
one-off videos"): a real post kit folder in Your Content called "Single posts", made by the Assistant the first
time it is needed, found by its MARK in its record ("singles": true), never by its name. Its record also carries
version 11's "single": true, so everything that already leaves a single post out of the lists of shoots (posts.kits,
My vault, the designers' shoot menu, the recap) and already lets a kit open with no photo in it leaves this one
out and lets it open, with nothing new to learn.

HOW SEVERAL SINGLE POSTS LIVE IN THE ONE KIT. Each single post is its own piece of that kit:
    a reel (Just photos, Behind the scenes, B-roll)   its own reel on the kit's reel page (reels.py: "Your reels"),
                                                      started with its kind and, for photos, its own photos in order
    Talking to camera                                 its own talking reel (talking_rec.py), on its own video
    a carousel, stories                               its own design (design.py), one photo to a slide or a story
Its photos go into the kit's one Photos folder and are numbered into the kit's one list by reel.py, the one writer,
so a number, once given, never means another photo; its videos go into Footage (a talking video into Talking). The
record of which files and which piece belong to which single post is <kit>/.kit/single-posts.json (the version
before beside it): {posts: [{id, name, made, kind, photos: [file names], videos: [file names], reel | talk |
design: the piece's id}]}. Names, never paths, never numbers (a number is looked up by the file's name each time).
So each single post's pages show ITS files: scope() tells the reel page and the designers which photos and videos
are the open piece's, and they draw only those (every other check still goes by the whole list).
A kit holds at most 99 reels (reels.MOST) and 200 designs: a standing kit that is full is left as it is and the
next one, "Single posts 2", is made; the Single posts page lists them all as one.

Version 11's single posts (one video each, each in a post kit folder of its own, "single": true and no "singles")
stay exactly where they are and open exactly as they did: they are only ever read here, and listed on the Single
posts page beside the new ones.

Routes (handed over by new_kit_box.py, which checks who is asking):
    GET  /single-posts            the Single posts page (screenshot 04)
    GET  /single-posts-data       {ok, posts: [{id, name, date, files, what, cover, video}], count}
    GET  /single-cover?id=        a small JPEG of that single post's first photo
    POST /single-rename {id, name}    the ✎ on a card: the name the Assistant shows (no folder or file is renamed)
    POST /single-open {id}        open that single post's own page: {ok, url}

Commands:
    single_posts.py list          the single posts, newest first
"""
import argparse
import html
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import new_shoot  # noqa: E402
import posts  # noqa: E402
import studio_file  # noqa: E402
import this_computer  # noqa: E402

MARK = "singles"                        # the standing kit's own mark in its record: {"singles": true, "single": true}
MAKING = "single-post"                  # one_video.MAKING: an empty kit folder carrying it is not a shoot (posts.kits)
NAME = "Single posts"                   # hers: the kit's name and its folder's (a number after it when the name is taken)
RECORD = "single-posts.json"
RECORD_PREV = "single-posts.prev.json"
LOCK = "single-posts.lock"
FOLDERS = ("Photos", "Footage", "Talking", "Music")
NAME_MOST = 60                          # hers: the rename box's maxlength
NAMES_MOST = 500
REEL_KINDS = ("photos", "bts", "broll")
KINDS = ("photos", "bts", "talking", "broll", "carousel", "stories")
ROW_COVERS = 3                          # hers: up to the three newest on the post kits page's row
OLD = "old:"                            # the id of a version 11 single post on the page: "old:<its folder's name>"

# Hers (UPDATE-v35 section 3, mock-ups/post-kits.html), whole.
WORDS = {
    # (v36 section 13, her approved mock-up, Dec 1: the heading's full stop, the new lede, + New single post, the search)
    "h1": "Your <em>single posts</em>",            # v42 (Nicole, Dec 15): named and laid out like Your post kits
    "h1_plain": "Single posts",
    "lede": "One reel, carousel or stories, without a whole post kit.",
    "new": "+ New single post",
    "find": "Find a single post",
    "back": "Your post kits",
    "home": "Home",
    "row_small": "When you just want to make one post, not a whole post kit",
    "row_posts": "{n} posts",
    "row_post": "1 post",
    "files": "{n} files",
    "file": "1 file",
    "rename": "Rename",
    "what_photos": "Photo reel", "what_bts": "Behind the scenes reel", "what_talking": "Talking reel",
    "what_broll": "B-roll reel", "what_carousel": "Carousel", "what_stories": "Stories",
    "library_link": "Your library →",                    # hers: the link under + New single post (her single_posts.py page, "libcard")
    # v42 (Nicole, Dec 15: "there's no way for me to find any of that stuff"): the ideas page, right beside Your library
    "ideas_link": "Ideas for a single post →",
    # v42 (Nicole, Dec 15, her approved mock-up): the ideas as a row like the post kits page's, not a button
    "ideas_title": "Your single post ideas",
    "ideas_small": "Stuck on what to post? I'll help you come up with ideas, and every idea I give you is saved here.",
    "ideas_go": "Open my ideas",
}

# Ours, every one a draft for Dustin and Nicole.
OUR_WORDS = {
    "none": "No single posts yet. Press + New single post to make your first.",
    "no_match": "No single post called “{q}”.",                                   # the search found none (hers has no line)
    "from_vault": "Made in your old vault",                                      # a migrated piece's card line (the old My vault post kit's reels, carousels and stories)
    "bring_vault_log": "brought-to-singles.json",                                # the migration's own log, in the vault's hidden folder
    "cant_list": "Couldn't load your single posts. Try again in a moment.",
    "cant_open": "I can't open that one right now. Check that the drive your Assistant folder is on is plugged in, then try again.",
    "gone": "That single post isn't there anymore.",
    "name_empty": "Type a name first.",
    "renamed": "Renamed to {name}.",
    "didnt": "That didn't work. Try again in a moment.",
    "unread": "I can't read my notes about your single posts right now, so nothing was changed. Try again in a moment.",
    # N26 (v26 drive safety): the standing kit's own record is there and can't be read, so no new single post is started
    # (and no second "Single posts" folder is made beside it)
    "kit_unread": ("I can't read my notes about your single posts right now, so I haven't made a new one. "
                   "Try again in a moment. If it keeps happening, tell the Assistant."),
    "no_place": "There's no room left for another one of those here. Tell the Assistant.",
    "needs_photo_first": "{what} start from a photo. Tap Add photos and videos first.",   # Choose from your library on an empty carousel or stories: the designer cannot open on no photo at all today (design.py, another lane's file; see the lane's report)
    "old_talk": "Talking reel",
    "old_clip": "B-roll reel",
    "one_piece": "A single post is one piece. To make another, go back to Single posts and press + Single post.",
    "rename_aria": "Rename {name}",
    "open_aria": "Open {name}",
    # round 35 (Nicole, Dec 7: "an archive tab that goes under the single posts... keep it clean"): her approved mock-up
    "tab_all": "Your single posts", "tab_arch": "Archived", "more": "More",
    "archive": "Archive", "unarchive": "Move back to Single posts",
    "archived": "Archived. It’s under See archived at the bottom.", "unarchived": "Moved back to your single posts.",
    # v42 (Nicole, Dec 15): her approved mock-up, the post kits page's own words for the count, archived and the calendar
    "count": "{n} single posts, newest first", "count_one": "1 single post",
    "see_arch": "See archived ({n})", "hide_arch": "Hide archived ({n})",
    # v42 (Nicole, Dec 15: "if someone were to open this the first time... a blank page with nothing"): the post kits
    # page's own first-time how-to, for single posts
    "first_p": "When you want to post one thing, not a whole shoot, start here.",
    "first_1": "Pick what you want to make.", "first_1s": "A reel, a carousel or stories.",
    "first_2": "Add your photos and videos.", "first_2s": "From your computer or phone, or choose them from your library. It opens right away, ready to make.",
    "first_go": "+ Make my first single post",
    "put_cal": "Put on my calendar", "cal_already": "That one is on your calendar already.",
    "cal_cant": "I can't put that one on the calendar from here. Open it and use Put it on my calendar there.",
    "all_arch": "All your single posts are archived. They’re under See archived at the bottom.",   # ours (v42), a draft
    "none_arch": "Nothing archived yet. Archive a post from its ⋯ menu once it’s posted, and it moves here.",
}

ARCHIVE = "single-archive.json"          # round 35: {"ids": [...]}, in the Assistant's own folder; nothing else moves


def _archive_path():
    return Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio")) / ARCHIVE


def _archive():
    """ours (v39 fix): the archive list as ideas.py keeps a record (a damaged one set aside, the version before used).
    Trouble when it is there and can't be read right now: never taken for an empty list."""
    import ideas
    try:
        d = ideas._read(_archive_path(), {"ids": []})
    except (ideas.Unreadable, OSError):
        raise Trouble(OUR_WORDS["unread"])
    return {i for i in d.get("ids") or [] if isinstance(i, str)}


def archived_ids():
    try:
        return _archive()
    except Trouble:
        return set()


def set_archived(pid, on):
    """Round 35: put one single post in the Archived tab (on) or back (off). Only its id is kept; its files, record and
    calendar day are untouched. False when no single post has that id."""
    if not any(p["id"] == pid for p in all_posts(with_cal=False)):
        return False
    import arrange
    import ideas
    with arrange.locked(_archive_path().with_suffix(".lock")):     # ours (v39 fix): one press at a time, the version before kept
        ids = _archive()
        (ids.add if on else ids.discard)(pid)
        ideas._write(_archive_path(), {"ids": sorted(ids)})
    return True


class Trouble(new_shoot.Trouble):
    """A stop in plain words. (v26 drive safety: one of new_shoot's own, so the box's job, new_kit_box.run_job, which makes
    the standing kit through standing_kit, shows this line and not its own "stopped" one: N26.)"""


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


def _now():
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- the standing kit

def is_standing(rec):
    """Is this kit record the standing Single posts kit's? By the mark, never by the folder's name."""
    return isinstance(rec, dict) and rec.get(MARK) is True


def is_standing_kit(kit):
    return is_standing(posts.kit_rec(kit)[0])       # one damaged or gone beside a good version before: that one says it


# N26 (v26 drive safety). The standing kit is known by the mark in its record. When that record is there and can't
# be read (a drive hiccup; on a PC a file in use for an instant; a damaged file), the folder is still the standing
# kit when it carries the kit's own mark file (.kit/single-post holding "singles", written when the kit was made)
# or is named for it ("Single posts", "Single posts 2"): "can't read it" is never "there is none", or a second
# "Single posts 2" was made beside it and the next single post went there. The record is read again for about a
# second first; a new single post is then stopped in plain words (standing_kit), and nothing is made.
READ_AGAIN = 1.0                        # seconds the record is read again for before it is called unreadable
WAITED_FOR = 10.0                       # ... and that wait is not paid again for the same record within this long
_WAITED = {}                            # a record's path -> when reading it again last came to nothing (this run)


def _number_of(name):
    """Which of the standing kits this folder name is: "Single posts" is 1, "Single posts 2" is 2; None for any other
    name, and for a number the Assistant never gives ("Single posts 2024" is somebody's own shoot)."""
    if _fold(name) == _fold(NAME):
        return 1
    base, _, n = _fold(name).rpartition(" ")
    return int(n) if base == _fold(NAME) and n.isascii() and n.isdigit() and 2 <= int(n) <= NAMES_MOST else None


def _marked(d):
    """Does this folder carry the standing kit's own mark file?"""
    try:
        return (Path(d) / ".kit" / MAKING).read_text(encoding="utf-8").strip() == MARK
    except (OSError, ValueError):
        return False


def _unread_standing(d):
    """A folder whose kit record did not read as a record just now: (True, None) when it is the standing kit and its
    record is there and still can't be read after reading it again, or is GONE (the Assistant never takes it away)
    beside its own mark file or a version before that says so; (True, the record) when the second read got the
    standing kit's record (it was only a moment); (False, None) for every other folder (no record at all, another
    kit's, or neither marked nor named for the standing kit)."""
    d = Path(d)
    if not (_marked(d) or _number_of(d.name)):
        return False, None
    import record_file
    p = d / ".kit" / "kit.json"
    last = _WAITED.get(str(p))
    wait = 0.0 if last is not None and time.monotonic() - last < WAITED_FOR else READ_AGAIN
    state, rec = record_file.look(p, want=dict, wait=wait)
    if state == "ok":
        _WAITED.pop(str(p), None)
        return (True, rec) if is_standing(rec) else (False, None)
    if state == "missing":
        return _marked(d) or is_standing(record_file.look(record_file.prev_path(p), want=dict, wait=0.0)[1]), None
    if wait:
        if len(_WAITED) > 50:
            _WAITED.clear()
        _WAITED[str(p)] = time.monotonic()
    return True, None


def _standing_found():
    """Every standing Single posts kit in Your Content, oldest first: [(folder, can its record be read)]."""
    try:
        h = posts.home()
    except OSError:
        h = None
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
        if is_standing(rec):
            out.append((str(rec.get("made") or ""), name, d, True))
        elif not rec:
            # N26: no record read. Not there, another kit's, or the standing kit's own that can't be read right now?
            is_it, again = _unread_standing(d)
            if is_it:
                out.append((str((again or {}).get("made") or ""), name, d, again is not None))
    out.sort()
    if any(not made for made, *_ in out):
        # one whose record can't be read has no date: the numbers in the names keep the order they were made in
        out.sort(key=lambda x: _number_of(x[1]) or 0)
    return [(d, ok) for _, _, d, ok in out]


def _mended(kit):
    """N26: the standing kit's record is DAMAGED for good (cut short, not merely in use) or gone, so without this every
    new single post would be refused for ever. Only for a folder that carries the kit's own mark file (or, its record
    gone, whose version before says it is the standing kit), and only after the
    record has been read again under its lock: the damaged bytes are kept beside it under a ".damaged-" name, and
    the version before (when there is a good one) or the small record the kit was made with is written. The single
    posts themselves are in a record of their own (single-posts.json), which this never touches. True when the
    record reads again; a record that is only busy, or that can't be written, is left as it is: False."""
    import record_file
    kit = Path(kit)
    p = kit / ".kit" / "kit.json"
    marked = _marked(kit)
    if not marked and p.exists():
        return False
    try:
        with record_file.held(kit / ".kit" / "kit.lock", 10.0) as got:
            if got is False:
                return False
            state, rec = record_file.look(p, want=dict, wait=READ_AGAIN)
            if state == "ok":
                return is_standing(rec)
            if state not in ("damaged", "missing"):
                return False
            _state, rec = record_file.look(record_file.prev_path(p), want=dict, wait=0.0)
            if not marked and (state != "missing" or not is_standing(rec)):
                return False
            if not is_standing(rec):
                rec = {"name": kit.name, "date": _now()[:10], "folder": kit.name, "single": True, MARK: True,
                       "source": "single-posts", "photos": [], "made": _now()}
            # (the damaged bytes are kept aside by write_whole before the new record goes in; it never moves them away)
            record_file.write_whole(p, rec, prev=True, ensure_ascii=False)
    except OSError:
        return False
    _WAITED.pop(str(p), None)
    say(f"The record of \"{kit.name}\" was missing, so it was written again." if state == "missing" else
        f"The record of \"{kit.name}\" was damaged. The damaged one is kept beside it, and a fresh one was written.")
    return True


def standing_kits():
    """Every standing Single posts kit in Your Content (one, until one is full), oldest first. Real folders only.
    One whose record is there and can't be read right now is still listed (N26: it is the standing kit; what a page
    shows of it comes from its other records); standing_kit() is what stops a new post from being started in it."""
    return [d for d, _ok in _standing_found()]


def _full(kit, kind):
    """Has this standing kit no room for one more piece of this kind (99 reels, 99 talking reels, 200 designs)?"""
    try:
        if kind in REEL_KINDS:
            import reel_page
            import reels
            return len(reels.listed(reel_page.load(kit), reel_page.REEL_FIRST)) >= reels.MOST
        if kind == "talking":
            import reels
            import talking_rec as TR
            return len(TR.reel_info(kit)["versions"]) >= reels.MOST
        import design
        k = design.STORIES if kind == "stories" else design.CAROUSEL
        return design.count_designs(kit, k) >= design.DESIGNS_MAX
    except (Exception, SystemExit):  # noqa: BLE001  (a count that can't be had is not "full")
        return False


def _home_there():
    """posts.need_home, and before it the stops that have a line of their own (T20, T48, v26 drive safety): it only prints
    them and ends the program, so a page that asked was told "that didn't work" with no reason."""
    h = posts.home()
    if h is None and posts.settings_unread():
        raise Trouble(studio_file.CANT_READ)
    if h is not None:
        if not h.is_dir():
            raise Trouble(new_shoot.WORDS["unplugged"])
        gone = posts.home_other() or posts.content_gone(h)
        if gone:
            raise Trouble(gone)
    return posts.need_home()


def standing_kit(kind=None, make=True):
    """The standing kit a new single post of this kind goes into: the newest that has room, made when there is none
    (or every one is full). The Assistant folder must be there (new_kit_box.py made it). None when make is False
    and there is none.

    N26: when that kit's own record is there and can't be read right now (after reading it again), nothing new is
    started: Trouble in plain words, and no second "Single posts" folder is made. One that is damaged for good is
    written again first (_mended). With make False the kit is still
    the answer (a reader's question: which folder is it)."""
    import kit as kit_mod
    if make:
        other = posts.home_other()      # another drive's folder is there: nothing new goes in the Single posts kit on it either
        if other:
            raise Trouble(other)
    have = _standing_found()
    for kit, ok in reversed(have):
        if kind is None or not _full(kit, kind):
            if make and not ok and not _mended(kit):
                raise Trouble(OUR_WORDS["kit_unread"])
            return kit
    if not make:
        return None
    h = _home_there()
    content = h / posts.CONTENT_NAME
    content.mkdir(parents=True, exist_ok=True)
    taken = {_fold(n) for n in _listing(content)}
    folder = None
    for i in range(1, NAMES_MOST + 1):
        cand = NAME if i == 1 else f"{NAME} {i}"
        if _fold(cand) not in taken:
            folder = cand
            break
    if folder is None:
        raise Trouble(OUR_WORDS["no_place"])
    kit = content / folder
    if this_computer.WINDOWS and kit_mod._kit_too_long(kit):
        raise Trouble(OUR_WORDS["no_place"])
    # made under a hidden name with its mark inside, then given its name in one step (one_video.py's way), so a
    # folder of this name never exists without the mark that keeps it out of every list of shoots
    making = content / f".single-posts-{os.getpid()}"
    try:
        (making / ".kit").mkdir(parents=True, exist_ok=True)
        (making / ".kit" / MAKING).write_text(MARK, encoding="utf-8")
        for sub in FOLDERS:
            (making / sub).mkdir(exist_ok=True)
        _write_whole(making / ".kit" / "sheet.json", {"single": True, "folder": str(kit / "Photos"), "photos": [], "retired": []})
        # its record goes in BEFORE it is given its name, so a folder of this name never exists without the record
        # that says what it is: a stop at any moment leaves either nothing, or a whole, empty standing kit that the
        # next single post simply uses (it is never "being made", so there is nothing to finish)
        kit_mod.save_rec(making, {"name": folder, "date": _now()[:10], "folder": folder, "single": True, MARK: True,
                                  "source": "single-posts", "photos": [], "made": _now()})
        if _listed(_listing(content), folder) is not None:
            raise FileExistsError(folder)
        os.rename(making, kit)
    except OSError as ex:
        raise Trouble(posts.could_not(ex))
    try:
        posts.hide(kit / ".kit")
    except Exception:  # noqa: BLE001
        pass
    say(f"Made the standing post kit \"{folder}\" for single posts.")
    return kit


def is_standing_name(name):
    """Is the post kit of this folder name the standing Single posts kit? (For a route that is given a kit's name.)"""
    try:
        import arrange
        kit = arrange.kit_by_name(name)
        return kit is not None and is_standing_kit(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        return False


# ---------------------------------------------------------------- the record of single posts

def record_path(kit):
    return Path(kit) / ".kit" / RECORD


def load_posts(kit):
    """This standing kit's single posts, oldest first. Not there yet: none. There and unreadable right now, or not
    a record: Trouble (never taken for empty: a write would then forget every single post)."""
    p = record_path(kit)
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return {"v": 1, "posts": []}
    except OSError:
        raise Trouble(OUR_WORDS["unread"])
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("posts"), list):
        prev = _json(p.with_name(RECORD_PREV))          # the version before, at most one write behind
        if isinstance(prev.get("posts"), list):
            d = prev
        else:
            raise Trouble(OUR_WORDS["unread"])
    d["posts"] = [x for x in d["posts"] if isinstance(x, dict) and isinstance(x.get("id"), str) and x.get("kind") in KINDS]
    return d


def save_posts(kit, d):
    p = record_path(kit)
    try:
        before = p.read_bytes()
    except OSError:
        before = None
    if before is not None:
        try:
            json.loads(before.decode("utf-8"))
            tmp = p.with_name(f".{RECORD_PREV}.{os.getpid()}.tmp")
            tmp.write_bytes(before)
            this_computer.replace(tmp, p.with_name(RECORD_PREV))
        except (ValueError, OSError):
            pass                                        # a damaged record is never kept as "the version before"
    _write_whole(p, d)


def _locked(kit):
    import kit as kit_mod
    return kit_mod._held(Path(kit) / ".kit" / LOCK, 10.0)


def clean_name(name):
    if not isinstance(name, str):
        return ""
    return " ".join(name.replace("\x00", " ").split())[:NAME_MOST].strip()


def _free_post_name(base, taken):
    taken = {_fold(n) for n in taken}
    cand, i = base, 2
    while _fold(cand) in taken:
        cand, i = f"{base} {i}", i + 1
    return cand


# ---------------------------------------------------------------- making a single post's piece

def _numbers(kit, names):
    """The numbers the kit's list gives these photo file names, in the order given."""
    import arrange
    by = {}
    for row in arrange.sheet_rows(kit):
        by.setdefault(_fold(Path(row["file"]).name), row["n"])
    return [by[_fold(n)] for n in names if _fold(n) in by]


_CLIP_OF = {}


def _clip_moments(rec, clips, own_videos):
    """Clips chosen in Your library (v36 section 13): each becomes a clip of this reel, with the shoot's start, end
    and name, "theirs" ("by": "you"), on the video as it is in this kit's Footage (a link to the shoot's own file:
    new_kit_box._link). A clip already there (same video, start and end) is not added twice."""
    import secrets
    import reel_page
    moms = rec.get("moments") if isinstance(rec.get("moments"), list) else []
    rec["moments"] = moms
    have = {m.get("id") for m in moms if isinstance(m, dict)}
    for c in clips or ():
        video = "Footage/" + str(c["dst"])
        if Path(video).name not in own_videos:
            continue
        if any(isinstance(m, dict) and m.get("video") == video and m.get("start") == c["start"] and m.get("end") == c["end"] for m in moms):
            continue
        mid = ""
        while not mid or mid in have:
            mid = "u1-" + secrets.token_hex(3)
        have.add(mid)
        if not reel_page.MOMENT_ID.fullmatch(mid):
            continue
        label = str(c.get("label") or "")[:200]
        if c.get("lib"):
            _CLIP_OF[str(c["lib"])] = mid          # v40: the library clip this new clip is, for the idea's text
        moms.append({"id": mid, "video": video, "start": float(c["start"]), "end": float(c["end"]), "photo": None, "label": label,
                     "keep": True, "named": bool(c.get("named")) and bool(label), "by": "you", "set": True})


def _start_reel(kit, name, kind, nums, videos=(), clips=(), marks=None, texts=None):
    """A reel of the standing kit for this single post: started with its kind and, in order, its own photos (theirs:
    "I'll drag them in myself", so nothing is picked for them). The kit's first reel is used when nobody has
    touched it; otherwise a new one is started and the one that was open is kept as it is. Returns its id."""
    import arrange
    import bring_older
    import reel_page
    import reels
    with arrange.locked(reel_page.lock_path(kit)):
        try:
            rec, rows, stamp = reel_page.sync(kit)
        except reel_page.RecordUnreadable as ex:        # (v26 drive safety) its own plain line; nothing was written
            raise Trouble(ex.words)
        if not stamp:
            raise Trouble(OUR_WORDS["cant_open"])
        have = reels.listed(rec, reel_page.REEL_FIRST)
        taken = {v["name"] for v in have}
        short = reels.clean_name(name) or name[:reels.NAME_MAX]
        rname, i = short, 2
        while rname.casefold() in {t.casefold() for t in taken}:
            tail = f" {i}"
            rname, i = short[:reels.NAME_MAX - len(tail)].rstrip() + tail, i + 1
        first_unused = (not reels.several(rec) and not rec.get("made")
                        and bring_older.reel_blank({k: rec[k] for k in ("saved", "moments", "claude_bts", "claude", "removed") if k in rec}))
        try:
            if first_unused:
                if not isinstance(rec.get("saved"), dict):
                    rec.update(reel_page.reel_fresh(rec))
                reels.rename(rec, reels.FIRST_ID, rname, reel_page.REEL_FIRST)
            else:
                reels.new(rec, reel_page.REEL_LIVE, reel_page.reel_fresh, reel_page.REEL_FIRST, reel_page.REEL_WORD, rname)
        except reels.Wrong as e:
            raise Trouble(str(e) or OUR_WORDS["no_place"])
        saved = rec.get("saved") if isinstance(rec.get("saved"), dict) else {}
        rec["saved"] = saved
        # a new reel starts with every clip found for the "shoot" (hers); here the shoot is every single post there
        # is, so this reel keeps only the clips of its own videos (none, until a footage look of its own)
        own = {str(v) for v in videos}
        if isinstance(rec.get("moments"), list):
            rec["moments"] = [m for m in rec["moments"] if isinstance(m, dict) and Path(str(m.get("video") or "")).name in own]
        if clips:
            _clip_moments(rec, clips, own)
        reel_page.start_as(saved, kind)
        on_sheet = {x["n"] for x in rows}
        marks = marks or {}                # round 9: an idea's Longer (+) and Quicker (-), by the kit's number
        picks = [{"n": n, "h": marks.get(n, "") if marks.get(n) in ("+", "-") else ""} for n in nums if n in on_sheet][:reel_page.MAX_PICKS]
        if kind != "broll":
            saved["picks"] = picks
            saved["mine"] = True
            saved["mine_picks"] = [dict(x) for x in picks]
        # v40: a single post idea's text on screen, each line on its photos or clips in this reel
        if texts:
            lines, spans = [], []
            for t in texts:
                def key(i):
                    if isinstance(i, int):
                        return f"p:{i}" if i in on_sheet else None
                    return f"c:{_CLIP_OF[i]}" if i in _CLIP_OF else None
                a, b = key(t.get("on")), key(t.get("to"))
                if a:
                    lines.append({"t": str(t.get("text") or "")[:80], "from": a, "to": b or a, "r": 0})
                    ta, tb = t.get("a"), t.get("b")
                    spans.append((ta, tb if b else ta) if type(ta) is int and type(tb) is int and ta <= tb else None)
            # ours (v40 fix): lines that overlap anywhere (one over photos 1 to 3, one on photo 2) go on rows of their
            # own, by their places in the idea's order; hers only moved a line that STARTED on the same piece, so
            # the two sat on one row, on top of each other. A plan with no places: her rule.
            for j, ln in enumerate(lines):
                if spans[j] is None:
                    ln["r"] = sum(1 for o in lines[:j] if o["from"] == ln["from"])
                    continue
                r = 0
                while any(o["r"] == r and (spans[k] is None and o["from"] == ln["from"] or spans[k] is not None
                                           and spans[k][0] <= spans[j][1] and spans[j][0] <= spans[k][1])
                          for k, o in enumerate(lines[:j])):
                    r += 1
                ln["r"] = r
            if lines:
                saved["texts"] = {"lines": lines, "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}
        saved["updated"] = datetime.now().timestamp()
        rec["rev"] = int(rec.get("rev") or 0) + 1
        rec.pop("from", None)
        reel_page._stamp_names(rec, rows, stamp)
        reel_page.save(kit, rec)
        return reels.current(rec, reel_page.REEL_FIRST)


def _start_talk(kit, name, video):
    """A talking reel of the standing kit for this single post, on its own video. Returns its id."""
    import reels
    import talking_rec as TR
    info = TR.reel_info(kit)
    taken = {v["name"].casefold() for v in info["versions"]}
    short = reels.clean_name(name) or name[:reels.NAME_MAX]
    rname, i = short, 2
    while rname.casefold() in taken:
        tail = f" {i}"
        rname, i = short[:reels.NAME_MAX - len(tail)].rstrip() + tail, i + 1
    try:
        first_unused = len(info["versions"]) == 1 and not TR.load(kit).get("video")
    except (Exception, SystemExit):  # noqa: BLE001
        first_unused = False
    ask = {"op": "rename", "id": info["versions"][0]["id"], "name": rname} if first_unused else {"op": "new", "name": rname}
    code, out = TR.version_op(kit, ask)
    if code != 200:
        raise Trouble(str(out.get("words") or OUR_WORDS["cant_open"]))
    try:
        TR.use_video(kit, video)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        raise Trouble(OUR_WORDS["cant_open"]) from e
    return out.get("current") or TR.reel_info(kit)["current"]


def _story_state(nums):
    """One photo to a story, filling it, in the order they were added (the stories designer's own sizes)."""
    import design
    k = design.K(design.STORIES)
    w, h = k["w"], k["h"]
    nums = nums[:k["slides"][1]]
    blocks = [{"id": i + 1, "n": n, "x": i * w, "y": 0, "w": w, "h": h, "ox": 0.5, "oy": 0.5, "zoom": 1, "slot": i + 1}
              for i, n in enumerate(nums)]
    return {"slides": max(1, len(nums)), "bg": "#ffffff", "blocks": blocks}


def _start_design(kit, name, kind, nums, token, layout=None):
    """A carousel design or a set of stories of the standing kit for this single post, its photos one to a slide.
    The same token gives the same design back (design.new_design), so a second try never leaves two.
    Round 9 (Nicole, Dec 3): when the Assistant chose the photos (a single post idea's Make this), `layout` is its plan:
    a list of layouts with the kit's numbers (the idea's own design), or "auto" (the designer's sets and single slides
    by rule, design.auto_layout): never one flat photo after another. Photos they dropped in themselves (no layout)
    open one to a slide, as they always did."""
    import arrange
    import design
    import kit as kit_mod
    k = design.STORIES if kind == "stories" else design.CAROUSEL
    rows = arrange.sheet_rows(kit)
    rec = kit_mod.load_rec(kit)
    state = None
    if layout is not None:
        parts = layout if isinstance(layout, list) else design.auto_layout(k, nums)
        try:
            state = design.layout_state(k, parts, rows) if parts else None
        except ValueError as e:
            arrange.log(f"single posts: the idea's layouts didn't fit ({e}); laid out by rule")
            parts = design.auto_layout(k, nums)
            state = design.layout_state(k, parts, rows) if parts else None
        if state is not None and kind != "stories":
            state["bg"] = design.kit_bg(rec) or state.get("bg")
    if state is None:
        state = _story_state(nums) if kind == "stories" else design.seed_state(rec, nums, rows)
    if design.validate_state(state, {x["n"] for x in rows}, kind=k)[0] is None:
        state = design.blank_story() if kind == "stories" else {"slides": design.SLIDES_MIN, "bg": design.kit_bg(rec), "blocks": []}
    dname = name if design.clean_name(name) == name else None
    if dname and any(kit_mod._fold(d["name"]) == kit_mod._fold(dname) for d in design.list_designs(kit, k)):
        dname = design.next_name(name, design.list_designs(kit, k), stem=name, kind=k)
    code, out = design.new_design(kit, state=state, name=dname, token=token, kind=k)
    if code != 200:
        raise Trouble(str(out.get("words") or OUR_WORDS["cant_open"]))
    return out["design"]["id"]


_PLAN_TEXTS = []


def _plan_for(kit, run, done, nums, kind):
    """Round 9: the plan a single post idea's Make this carried (tray ask "plan": {"order": [library ids], "marks":
    {library id: "+"|"-"}, "design": [{"layout", "photos": [library ids]}] or "auto": true}), in the kit's own
    numbers: (numbers in the idea's order, the layouts or "auto" or None, {number: mark}). No plan: as it was."""
    plan = (run.get("ask") or {}).get("plan")
    if not isinstance(plan, dict):
        return nums, None, {}
    num_of = {}
    for m in done:
        if m.get("into") != "Photos":
            continue
        got = _numbers(kit, [m["dst"]])
        for i in m.get("lib") or []:
            if got:
                num_of[str(i)] = got[0]
    order = [num_of[i] for i in (plan.get("order") or []) if i in num_of]
    # v40: the idea's text on screen, each line on a photo (its number here) or a clip (its library id, found later)
    _PLAN_TEXTS[:] = [{"text": w.get("text"), "on": num_of.get(str(w.get("on")), w.get("on")),
                       "to": num_of.get(str(w.get("to")), w.get("to")), "a": w.get("a"), "b": w.get("b")}      # ours (v40 fix): a, b: its places in the idea's order (for the rows)
                      for w in (plan.get("words") or []) if isinstance(w, dict)]
    order = [n for k_, n in enumerate(order) if n in nums and n not in order[:k_]]
    nums = order + [n for n in nums if n not in order]
    marks = {num_of[i]: v for i, v in (plan.get("marks") or {}).items() if i in num_of and v in ("+", "-")}
    layout = None
    if kind in ("carousel", "stories"):
        layout = "auto"
        parts = plan.get("design")
        if isinstance(parts, list) and parts:
            mapped = []
            for p_ in parts:
                ph = [num_of.get(str(i)) for i in (p_.get("photos") or [])] if isinstance(p_, dict) else [None]
                if None in ph:
                    mapped = None
                    break
                mapped.append({"layout": p_.get("layout"), "photos": ph})
            if mapped:
                layout = mapped
                flat = [n for p_ in mapped for n in p_["photos"]]
                nums = flat + [n for n in nums if n not in flat]
    return nums, layout, marks


def finish(kit, run):
    """The last step of the box's copy for a single post (new_kit_box.finish_run): note the single post and start
    its piece, once (a second run of the same tray goes back to the one it made), and return the page it opens."""
    kind = (run.get("ask") or {}).get("kind")
    if kind not in KINDS:
        raise Trouble(OUR_WORDS["cant_open"])
    kit = Path(kit)
    with _locked(kit) as got:
        if got is False:
            raise Trouble(OUR_WORDS["unread"])
        d = load_posts(kit)
        post = next((p for p in d["posts"] if p["id"] == run["id"]), None)
        if post is None:
            done = [m for m in run["moves"] if m.get("done")]
            photos = [m["dst"] for m in done if m["into"] == "Photos"]
            videos = [m["dst"] for m in done if m["into"] != "Photos"]
            # v36 section 13: only what this kind holds is this post's (her lines: the rest waits in the library);
            # a talking reel's video is the first one, a library clip's when there is one
            if kind in ("photos", "carousel", "stories"):
                videos = []
            elif kind == "broll":
                photos = []
            clips = [dict(c, dst=m["dst"]) for m in done if m["into"] == "Footage" and m["dst"] in videos for c in (m.get("clips") or [])]
            if kind == "talking":
                lib_first = next((m["dst"] for m in done if m["into"] != "Photos" and m.get("from") == "library"), None)
                if lib_first:
                    videos = [lib_first] + [v for v in videos if v != lib_first]
            name = _free_post_name(WORDS["what_" + kind], [p.get("name") or "" for p in d["posts"]])
            post = {"id": run["id"], "name": name, "made": _now(), "kind": kind, "photos": photos, "videos": videos}
            if any(m.get("from") == "library" for m in done):
                post["from_library"] = sorted({i for m in done for i in (m.get("lib") or [])})
            nums = _numbers(kit, photos)
            _PLAN_TEXTS[:] = []
            nums, layout, marks = _plan_for(kit, run, done, nums, kind)     # round 9: an idea's order, layouts and marks
            if kind in REEL_KINDS:
                post["reel"] = _start_reel(kit, name, kind, nums, videos, clips, marks, texts=list(_PLAN_TEXTS))
            elif kind == "talking":
                if not videos:
                    raise Trouble(OUR_WORDS["cant_open"])
                post["talk"] = _start_talk(kit, name, videos[0])
            else:
                post["design"] = _start_design(kit, name, kind, nums, "single-" + run["id"], layout)
            d["posts"].append(post)
            save_posts(kit, d)
            _claim_day(kit, post)          # Dec 3, round 2: started from a day on the posting calendar
        elif _join(post, run):
            # the button pressed again (a file that could not be reached the first time has come in since): what is
            # in now joins THIS single post, so its pages show it; nothing of the piece it started is changed
            save_posts(kit, d)
    return page_for(kit, post)


def _designer_opens_empty():
    """Does the carousel and stories designer open the standing Single posts kit on an empty list (her v36 section 13;
    design._waits_for_library, Lane D's, joined in v36)? False only when the designer can't be loaded at all."""
    try:
        import design
        return callable(design._waits_for_library)
    except Exception:  # noqa: BLE001  (a designer that cannot be loaded cannot open anything)
        return False


def make_empty(kind):
    """A new single post with nothing in it yet (v36 section 13, second round: + New single post › Choose from your
    library opens the post's own page, where the library is beside it). A reel of its kind or a design; Talking to
    camera needs its video first, so it is never made empty. Returns the page it opens on."""
    import secrets
    if kind not in KINDS or kind == "talking":
        raise Trouble(OUR_WORDS["cant_open"])
    kit = standing_kit(kind)
    if kind not in REEL_KINDS and not _designer_opens_empty():
        import arrange
        if not arrange.sheet_rows(kit):
            # a designer that does not yet open the standing kit on an empty list (Lane D's design._waits_for_library,
            # her v36 section 13): an empty carousel or set of stories cannot be made, said plainly, nothing written
            # (the reel kinds can). Once design.py has the hook, the empty post is made as hers is.
            raise Trouble(OUR_WORDS["needs_photo_first"].format(what={"carousel": "Carousels", "stories": "Stories"}.get(kind, WORDS["what_" + kind])))
    with _locked(kit) as got:
        if got is False:
            raise Trouble(OUR_WORDS["unread"])
        d = load_posts(kit)
        pid = secrets.token_hex(8)
        name = _free_post_name(WORDS["what_" + kind], [p.get("name") or "" for p in d["posts"]])
        post = {"id": pid, "name": name, "made": _now(), "kind": kind, "photos": [], "videos": []}
        if kind in REEL_KINDS:
            post["reel"] = _start_reel(kit, name, kind, [], [])
        else:
            post["design"] = _start_design(kit, name, kind, [], "single-" + pid)
        d["posts"].append(post)
        save_posts(kit, d)
        _claim_day(kit, post)              # Dec 3, round 2: started from a day on the posting calendar
    return page_for(kit, post)


def _claim_day(kit, post):
    """Dec 3, round 2 (Nicole's approved mock-up, add a post on an empty day): a single post started from the
    calendar's "Add a post on <day>" goes on the calendar on that day (ideas.claim_single). Never raises."""
    try:
        import ideas
        ideas.claim_single(kit, post)
    except (Exception, SystemExit):  # noqa: BLE001
        pass


def post_of_piece(kit, piece):
    """The single post whose piece this is ("reel:<id>", "design:<id>", "talk:<id>"), or None."""
    what, _, ref = str(piece or "").partition(":")
    if what not in PIECE or not ref:
        return None
    try:
        return own_post(load_posts(kit)["posts"], what, ref)
    except Trouble:
        return None


def own_posts(posts):
    """(v36 fix round) The standing kit's own single posts: never one brought over from the old My vault post kit
    (bring_vault, "home"). Its reel and talking reel ids are numbered v1, v2... in the vault's kit, the very ids the
    standing kit's own reels have, so a brought post must never answer for a piece of the standing kit."""
    return [p for p in posts if isinstance(p, dict) and not p.get("home")]


def own_post(posts, what, ref):
    """The standing kit's own single post whose piece is `what` ("reel" | "talk" | "design") `ref`, or None."""
    if what not in ("reel", "talk", "design") or not ref:
        return None
    return next((p for p in own_posts(posts) if p.get(what) == ref), None)


def _join(post, run):
    """Put every file of this run that is in (and not yet noted) on the single post's own lists. True when anything
    was added. Names only; run twice it adds nothing twice."""
    changed = False
    for m in run["moves"]:
        if not m.get("done") or m.get("skip"):
            continue
        key = "photos" if m["into"] == "Photos" else "videos"
        have = post.setdefault(key, [])
        if _fold(m["dst"]) not in {_fold(n) for n in have}:
            have.append(m["dst"])
            changed = True
    return changed


PIECE = {"reel": "reel", "talk": "talk", "design": "design"}


def piece_now(kit, asked=None):
    """Which piece of the standing kit a page's + Add photos is for, as "<what>:<id>", settled when the box opens:
    "design:<id>" from the designer (the id it names must be a design's), "talk" from the talking page (the talking
    reel that is open), else the reel that is open on the reel page. None for anything else a page sends."""
    import re
    try:
        if asked is None or asked == "reel":
            import reel_page
            import reels
            return "reel:" + str(reels.current(reel_page.load(kit), reel_page.REEL_FIRST))
        if asked == "talk":
            import talking_rec as TR
            return "talk:" + str(TR.reel_info(kit)["current"])
        if isinstance(asked, str) and re.fullmatch(r"design:[A-Za-z0-9_-]{1,64}", asked):
            return asked
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    return None


def _run_piece(kit, run):
    """Whose files a run of the box on the standing kit holds, as "<what>:<id>": the piece noted when it started
    (run["ask"]["piece"]). A library link run (library_page.link_into, ask "library") with no piece noted is nobody's:
    its caller joins it, and a run of it finished later (cut off, or a file that could not be reached) never guesses.
    Any other run with no piece noted: the reel that is open now, as before."""
    ask = run.get("ask") or {}
    if ask.get("piece"):
        return str(ask["piece"])
    if ask.get("library"):
        return ""                               # never the reel that happens to be open when the run is finished
    return piece_now(kit) or ""


def added(kit, run, join_reel=True):
    """Photos and videos added from a single post's own page (the box, mode "add", on the standing kit) join the
    single post whose page it was, so that page shows them: the piece noted when the box opened (run["ask"]["piece"],
    piece_now), else the reel that is open now (never for a library link run with no piece: _run_piece). Nothing
    else changes; run twice it adds nothing twice. A piece that is no single post's: nothing to note.
    join_reel=False notes the post's own lists only; the box then calls join_reel once the kit's list is made again,
    so a photo new to the kit has its number and goes at the end of the reel's order."""
    kit = Path(kit)
    with _locked(kit) as got:
        if got is False:
            raise Trouble(OUR_WORDS["unread"])
        d = load_posts(kit)
        what, _, ref = _run_piece(kit, run).partition(":")
        post = own_post(d["posts"], what, ref)
        if post is None:
            return False
        changed = _join(post, run)
        if changed:
            save_posts(kit, d)
    if join_reel:
        join_reel_of(kit, run)
    return changed


def join_reel_of(kit, run):
    """The second half of added(): the clips chosen become clips of the post's reel, and the library's photos go at
    the end of its order. Run after the kit's numbered list is made again (a photo new to the kit has no number
    before), so the reel's order really gets it. Safe twice. Never raises."""
    kit = Path(kit)
    try:
        what, _, ref = _run_piece(kit, run).partition(":")
        if what != "reel" or not ref:
            return
        post = own_post(load_posts(kit)["posts"], "reel", ref)
        if post is None:
            return
    except Trouble:
        return
    clips = [dict(c, dst=m["dst"]) for m in run["moves"] if m.get("done") and m["into"] == "Footage" for c in (m.get("clips") or [])]
    lib_photos = [m["dst"] for m in run["moves"] if m.get("done") and m["into"] == "Photos" and m.get("from") == "library"]
    if clips or lib_photos:
        _clips_join_reel(kit, ref, clips, {str(v) for v in post.get("videos") or []}, lib_photos if post["kind"] != "broll" else [])


def _clips_join_reel(kit, reel_id, clips, own, photos=()):
    """From your library on a single post's reel page (v36 section 13): the clips chosen become clips of that reel,
    and the photos chosen go at the end of its own order ("I'll drag them in myself"), when it is the reel that is
    open (it is: they were added from its page). Never stops the add: whatever can't join is said and left."""
    try:
        import arrange
        import reel_page
        import reels
        with arrange.locked(reel_page.lock_path(kit)):
            rec, rows, stamp = reel_page.sync(kit)
            if not stamp or reels.current(rec, reel_page.REEL_FIRST) != reel_id:
                return
            _clip_moments(rec, clips, own)
            if photos:
                saved = rec.get("saved") if isinstance(rec.get("saved"), dict) else {}
                rec["saved"] = saved
                on_sheet = {x["n"] for x in rows}
                picks = [x for x in (saved.get("picks") or []) if isinstance(x, dict) and x.get("n") in on_sheet]
                have = {x["n"] for x in picks}
                for n in _numbers(kit, photos):
                    if n in on_sheet and n not in have and len(picks) < reel_page.MAX_PICKS:
                        picks.append({"n": n, "h": ""})
                        have.add(n)
                saved["picks"] = picks
                saved["mine"] = True
                saved["mine_picks"] = [dict(x) for x in picks]
                saved["updated"] = datetime.now().timestamp()
            rec["rev"] = int(rec.get("rev") or 0) + 1
            reel_page._stamp_names(rec, rows, stamp)
            reel_page.save(kit, rec)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"single posts: the library's clips couldn't join the reel ({e.__class__.__name__})")


def _home_kit(kit, post):
    """The kit a single post's piece lives in: the standing kit, or for a piece brought over from the old My vault
    post kit (bring_vault) that kit, which stays as the library's store. A brought piece's kit is found by the vault's
    own mark (vault.find), never by the folder name noted when it was brought, so a vault folder renamed by hand is
    still found. None when a post's home cannot be found: it is NEVER the standing kit then (reel ids are v1, v2... in
    both kits, so the standing kit's would name another single post's reel)."""
    home = post.get("home")
    if not home:
        return Path(kit)
    if post.get("from_vault"):
        try:
            import vault
            return vault.find()
        except (Exception, SystemExit):  # noqa: BLE001  (a vault that can't be looked for can't be opened)
            return None
    import arrange
    return arrange.kit_by_name(str(home))


def page_for(kit, post, home=None):
    """The page a single post opens on: the reel page as its kind, the talking page, or the designer on its design.
    Raises Trouble when the post's home kit cannot be found (never falls back to the standing kit)."""
    if home is None:
        home = _home_kit(kit, post)
    if home is None:
        raise Trouble(OUR_WORDS["cant_open"])
    q = quote(Path(home).name, safe="")
    kind = post["kind"]
    if kind in REEL_KINDS:
        if post.get("reel") and not post.get("home"):
            # (v36 fix round) the post's own reel named in its address, so the page lands on THIS post even when
            # another single post was made or opened since (reel_page._standing_page settles on &reel)
            return f"/reel.html?kit={q}&kind={kind}&reel={quote(str(post['reel']), safe='')}"
        return f"/reel.html?kit={q}&kind={kind}"
    if kind == "talking":
        return f"/talking.html?kit={q}"
    return f"/design.html?kit={q}" + ("&kind=stories" if kind == "stories" else "") + f"&design={quote(str(post.get('design') or ''), safe='')}"


def open_post(pid):
    """POST /single-open: make this single post's piece the one its page shows (the reel or the talking reel that
    is open is switched, exactly as the "Your reels" bar does it), and say where to go. (ok, url or words)."""
    if isinstance(pid, str) and pid.startswith(OLD):
        import one_video
        s = next((x for x in one_video.singles() if x["folder"] == pid[len(OLD):]), None)
        return (True, s["go"][s["as"]]) if s else (False, OUR_WORDS["gone"])
    for kit in standing_kits():
        try:
            post = next((p for p in load_posts(kit)["posts"] if p["id"] == pid), None)
        except Trouble as t:
            return False, str(t)
        if post is None:
            continue
        home = _home_kit(kit, post)
        if home is None:
            return False, OUR_WORDS["cant_open"]          # a brought post whose vault can't be found: never another post's reel
        try:
            if post["kind"] in REEL_KINDS and post.get("reel"):
                import reel_page
                code, out = reel_page.version_from_page({"kit": home.name, "op": "switch", "id": post["reel"]})
                if code != 200:
                    return False, str(out.get("words") or OUR_WORDS["cant_open"])
            elif post["kind"] == "talking" and post.get("talk"):
                import talking_rec as TR
                code, out = TR.version_op(home, {"op": "switch", "id": post["talk"]})
                if code != 200:
                    return False, str(out.get("words") or OUR_WORDS["cant_open"])
        except (Exception, SystemExit):  # noqa: BLE001
            return False, OUR_WORDS["cant_open"]
        return True, page_for(kit, post, home)
    return False, OUR_WORDS["gone"]


def rename_post(pid, name):
    """POST /single-rename: the name the Assistant shows for a single post. Nothing on the drive is renamed. For a
    version 11 single post it is its own kit record's name. (ok, words, name)."""
    name = clean_name(name)
    if not name:
        return False, OUR_WORDS["name_empty"], ""
    if isinstance(pid, str) and pid.startswith(OLD):
        import arrange
        import kit as kit_mod
        import one_video
        kit = arrange.kit_by_name(pid[len(OLD):])
        if kit is None or not one_video.is_single_kit(kit) or is_standing_kit(kit):
            return False, OUR_WORDS["gone"], ""

        def note(rec):
            rec["name"] = name
        kit_mod.update_rec(kit, note)
        return True, OUR_WORDS["renamed"].format(name=name), name
    for kit in standing_kits():
        with _locked(kit) as got:
            if got is False:
                return False, OUR_WORDS["unread"], ""
            try:
                d = load_posts(kit)
            except Trouble as t:
                return False, str(t), ""
            post = next((p for p in d["posts"] if p["id"] == pid), None)
            if post is None:
                continue
            home = _home_kit(kit, post)
            if home is None:
                return False, OUR_WORDS["cant_open"], ""   # nothing renamed: never another post's reel
            if post.get("name") != name:
                post["name"] = name
                save_posts(kit, d)
            _rename_piece(home, post, name)
            return True, OUR_WORDS["renamed"].format(name=name), name
    return False, OUR_WORDS["gone"], ""


def _rename_piece(kit, post, name):
    """A single post's new name reaches its own reel (or talking reel), so the posting queue shows the name they
    gave it and not the one it started with. The name is the single post's; the reel's follows it as nearly as a
    reel's name can (its own length; a number after it when another reel has the name). Never stops the rename:
    whatever can't follow stays as it was."""
    try:
        import reels
        base = reels.clean_name(name) or ""
        if not base:
            return
        if post["kind"] in REEL_KINDS and post.get("reel"):
            import reel_page
            taken = {v["name"].casefold() for v in reels.listed(reel_page.load(kit), reel_page.REEL_FIRST) if v["id"] != post["reel"]}
            rname, i = base, 2
            while rname.casefold() in taken:
                tail = f" {i}"
                rname, i = base[:reels.NAME_MAX - len(tail)].rstrip() + tail, i + 1
            reel_page.version_from_page({"kit": Path(kit).name, "op": "rename", "id": post["reel"], "name": rname})
            _queue_follows(kit)
        elif post["kind"] == "talking" and post.get("talk"):
            import talking_rec as TR
            taken = {v["name"].casefold() for v in TR.reel_info(kit)["versions"] if v["id"] != post["talk"]}
            rname, i = base, 2
            while rname.casefold() in taken:
                tail = f" {i}"
                rname, i = base[:reels.NAME_MAX - len(tail)].rstrip() + tail, i + 1
            TR.version_op(kit, {"op": "rename", "id": post["talk"], "name": rname})
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"single posts: the piece's own name couldn't follow the rename ({e.__class__.__name__})")


def _queue_follows(kit):
    """The standing kit's pieces in the posting queue are brought up to date (each reel's piece carries its reel's
    name: posting_queue.add_for_kit), only when it has any there. Under the lock every press on the posting page takes."""
    import words_page
    pq = words_page._pq()
    with pq.queue_lock():                  # (v38 fix) across programs too
        p = pq.load()
        if not any(pq.same_kit(x, kit) for x in p.get("pieces", [])):
            return
        pq.add_for_kit(p, kit)
        pq.save(p)
        pq.write_page(p)


# ---------------------------------------------------------------- what the pages draw

def scope(kit, what, ref):
    """For the reel page and the designers, in the standing kit only: which of the kit's photos and videos belong to
    the single post whose piece is open. `what`: "reel" | "design"; `ref`: the open reel's id, or the design's.
    {"photos": set of numbers, "videos": set of file names}, or None when this is not a standing kit, the piece is
    no single post's, or anything at all can't be read (then the page shows everything, as before)."""
    try:
        kit = Path(kit)
        if not is_standing_kit(kit):
            return None
        post = own_post(load_posts(kit)["posts"], what, ref)
        if post is None:
            return None
        return {"photos": set(_numbers(kit, post.get("photos") or [])), "videos": {str(v) for v in post.get("videos") or []}}
    except (Exception, SystemExit):  # noqa: BLE001
        return None


COVER = 520                             # the long edge of a card's cover
COVERS = "single-covers"                # <standing kit>/.kit/single-covers/<post id>.jpg: small copies of ours


def _cover(kit, post):
    """The address of a single post's cover, small, or None when it has nothing to show (v38, Nicole: "If it's a
    video, there should be the one still from the first part of that or something from the video so people know
    what it is"). Only cheap reads here: cover_bytes makes the picture when the page asks for it. The address
    carries a short mark of where the cover comes from, so a changed video is never shown from the browser's
    memory."""
    try:
        src = _cover_source(kit, post)
    except (Exception, SystemExit):  # noqa: BLE001  (a picture is a nicety, never a stop)
        src = None
    if src is None:
        return None
    import hashlib
    extra = ()
    if src[0] in ("video", "clip"):
        # (v38 fix) the video as it is now (its size and time) is in the mark too, so a re-recorded video shows its new still
        try:
            # ours (v38 fix): a library clip (no quick path) is found the way _video_cover_bytes finds it, so its mark follows it too
            vp = src[1] if src[0] == "video" else (_clip_path(src[1], src[2]) or Path(str(src[1]) + "/" + src[2]))
            sig = _clip_sig(src[1], src[2]) if src[0] == "clip" else None
            if sig is not None:                         # ours (kit points): from the shoot's record, the same with its drive unplugged
                extra = sig
            elif vp is not None and vp.is_file():
                st = vp.stat()
                extra = (st.st_size, int(st.st_mtime))
        except OSError:
            extra = ()
    mark = hashlib.sha1(repr(("start",) + tuple(src[:3]) + extra).encode("utf-8")).hexdigest()[:8]   # how it is made, too
    return "/single-cover?id=" + quote(post["id"], safe="") + "&s=" + mark


def _reel_fields(home, ref):
    """That reel's own fields in a kit's reel record (the open one or another), or None. Only reads."""
    import reel_page
    import reels
    if not reel_page.readable(home):
        return None
    rec = reel_page.load(home)
    return next((d for vid, d in reels.each(rec, reel_page.REEL_LIVE, reel_page.REEL_FIRST) if str(vid) == str(ref)), None)


def _clip_point(home, name):
    """ours (kit points): for a clip of a post kit that POINTS at its videos, or of the library's from such a shoot:
    (that kit's folder, its record's item for the video or None). None for every other clip."""
    import vault
    rest = str(name or "")
    rest = rest[len("Footage/"):] if rest.startswith("Footage/") else rest
    parts = [x for x in rest.split("/") if x]
    if not parts or len(parts) > 2 or any(x.startswith(".") for x in parts):
        return None
    kit = Path(home) if len(parts) == 1 else Path(home).parent / parts[0]
    if not vault.points_at(kit):
        return None
    return kit, vault.video_point(kit, parts[-1])


def _clip_sig(home, name):
    """ours (kit points): (size, time) of such a clip's video as its record holds them: they don't change because a
    drive is out, so neither does the cover. None for every other clip."""
    got = _clip_point(home, name)
    return (got[1]["size"], int(got[1].get("mtime") or 0)) if got and got[1] else None


def _clip_path(home, name):
    """Where a reel's clip is ("Footage/<file>", or in the library "Footage/<shoot's folder>/<file>"), found the
    quick way, or None (cover_bytes then asks the reel page, which knows the library's pointed videos)."""
    name = str(name or "")
    rest = name[len("Footage/"):] if name.startswith("Footage/") else name
    parts = [x for x in rest.split("/") if x]
    if not parts or any(x.startswith(".") or x == ".." for x in parts) or len(parts) > 2:
        return None
    got = _clip_point(home, name)
    if got is not None:
        # ours (kit points): where the shoot's record says it is, or the small copy that kit keeps while it can't be used
        import kit_points
        if got[1] is None:
            return None
        return kit_points.where(got[0], got[1])["path"] or kit_points.kept_video(got[0], got[1].get("vkey"))
    p = home / "Footage" / parts[0] if len(parts) == 1 else home.parent / parts[0] / "Footage" / parts[1]
    return p if p.is_file() and not p.is_symlink() else None


def _pointed_row(home, row):
    """ours (kit points): is this photo of a kit's (or the library's) list one that a post kit points at?"""
    import vault
    if isinstance(row.get("kp"), str):
        return vault.points_at(home)
    return isinstance(row.get("kit"), str) and bool(row["kit"]) and vault.points_at(Path(home).parent / row["kit"])


def _cover_source(kit, post):
    """Where a single post's cover comes from, cheapest reads only:
      ("photo", path)                 the post's first photo (as before v38)
      ("video", path)                 a whole video: a good, upright moment of it (clips.still)
      ("clip", home, name, start, end)  a reel's clip: its middle
    or None. In order: a talking reel's own talking video (the post is them talking); the post's first photo; its
    first video; else the reel's record (first photo, else first clip), for the reels brought over from My vault
    and a reel made from library clips, whose files are listed there and not on the post."""
    home = kit
    if post.get("home"):
        try:
            h = posts.home()
            home = h / posts.CONTENT_NAME / str(post["home"]) if h else None
        except OSError:
            home = None
        if home is None or "/" in str(post["home"]) or str(post["home"]).startswith(".") or not home.is_dir():
            return None
    if post.get("talk"):
        try:
            import talking_rec as TR
            v = str(TR.load(home, post["talk"]).get("video") or "")
        except (Exception, SystemExit):  # noqa: BLE001
            v = ""
        name = _listed(_listing(home / "Talking"), v) if v else None
        if name and not (home / "Talking" / name).is_symlink():
            return ("video", home / "Talking" / name)
    if post.get("photos") and not post.get("home"):
        name = _listed(_listing(kit / "Photos"), str(post["photos"][0]))
        if name is not None:
            return ("photo", kit / "Photos" / name)
    for v in post.get("videos") or []:
        for folder in ("Footage", "Talking"):
            name = _listed(_listing(home / folder), str(v))
            if name is not None and not (home / folder / name).is_symlink():
                return ("video", home / folder / name)
    if post.get("reel"):
        d = _reel_fields(home, post["reel"])
        if isinstance(d, dict):
            s = d.get("saved") if isinstance(d.get("saved"), dict) else {}
            picks = (s.get("mine_picks") if s.get("mine") else s.get("picks")) or s.get("picks") or s.get("mine_picks") or []
            first = next((x.get("n") if isinstance(x, dict) else x for x in picks if type(x.get("n") if isinstance(x, dict) else x) is int), None)
            if first is not None:
                import arrange
                import kit as kit_mod
                row = next((r for r in arrange.sheet_rows(home) if r["n"] == first), None)
                p = arrange.photo_path(home, kit_mod.load_rec(home), row) if row else None
                if p is None and row is not None and _pointed_row(home, row):
                    # ours (kit points): its drive is out: the picture the Assistant already made of it
                    p = arrange.copy_to_serve(home, kit_mod.load_rec(home), row, arrange.SIZES["s"])
                if p is not None:
                    return ("photo", p)
            removed = {str(x) for x in (d.get("removed") or []) if isinstance(x, str)}
            for m in d.get("moments") or []:
                if isinstance(m, dict) and m.get("video") and str(m.get("id")) not in removed:
                    try:
                        a, b = float(m.get("start") or 0), float(m.get("end") or 0)
                    except (TypeError, ValueError):
                        continue
                    return ("clip", home, str(m["video"]), a, max(a, b))
    return None


def _video_cover(src, out):
    """A cover of a video, made as `out` (a JPEG, COVER on its long side). src is ("video", path) or ("clip",
    home, name, start, end). The video is only read. True when made."""
    import shutil
    import reel_page
    scratch = out.parent / ".stills"
    vm = reel_page._video()
    if src[0] == "video":
        # (Nicole, v38: "whatever is in the beginning of the video") its start, half a second in so it is never the
        # very first frame (often still dark or blurred as the camera starts); a video shorter than a second, its middle
        path, f = src[1], vm.facts(src[1])
        at = START_AT if (f.get("length") or 0) >= 2 * START_AT else (f.get("length") or 0) / 2
    else:
        _k, home, name, a, b = src
        path, f = _clip_path(home, name), None
        at = min(a + START_AT, b) if b > a else a      # a reel clip: its own start
    if path is None:
        v = reel_page.video_by_name(src[1], src[2])
        if not v or v.get("away"):
            return False
        path, f = Path(v["path"]), v.get("facts")
    r = {}
    try:
        r = vm.stills(path, [at], scratch, name=out.stem[:40], edge=COVER, f=f, wait=60)
        if not r.get("ok"):
            return False
        folder = Path(r["folder"])
        got = [x for x in r.get("stills") or [] if x.get("file")]
        if not got:
            return False
        q = Path(got[0]["file"])
        q = q if q.is_absolute() else folder / q
        if not q.is_file():
            return False
        this_computer.replace(q, out)
        return True
    finally:
        # (v38 fix) our own scratch folder, made a moment ago, is taken away whether the still came or not
        if isinstance(r, dict) and r.get("folder"):
            shutil.rmtree(Path(r["folder"]), ignore_errors=True)
        try:
            scratch.rmdir()
        except OSError:
            pass


def _is_video(kit, post):
    """True when the card stands for a video, so it carries the play mark (v38, Nicole: "These are all reels. If
    it's a carousel, then it wouldn't get a play button, but if it's a photo reel, it should"): every reel, photo
    reels included; never a carousel or stories."""
    return post.get("kind") in REEL_KINDS + ("talking",)


def cover_bytes(pid):
    """GET /single-cover?id=: a small JPEG of a single post's first photo, made once in the standing kit's own
    hidden folder (the photo is only read). None when there is none to show. The id is looked up in the records;
    nothing a page sends is ever part of a path."""
    if not isinstance(pid, str) or not pid or len(pid) > 64:
        return None
    for kit in standing_kits():
        try:
            post = next((p for p in load_posts(kit)["posts"] if p["id"] == pid), None)
        except Trouble:
            continue
        if post is None:
            continue
        try:
            got = _cover_source(kit, post)
        except (Exception, SystemExit):  # noqa: BLE001  (a picture is a nicety, never a stop)
            return None
        if got is None:
            return None
        if got[0] != "photo":
            return _video_cover_bytes(kit, post, got)
        src = got[1]
        out = kit / ".kit" / COVERS / (post["id"] + ".jpg")
        if post.get("home") or src.parent != kit / "Photos":
            import hashlib
            out = out.with_name("p-" + hashlib.sha1((post["id"] + "|" + str(src)).encode("utf-8")).hexdigest()[:16] + ".jpg")
        try:
            if src.is_symlink() or not src.is_file():
                return None
            if not out.is_file() or out.stat().st_mtime < src.stat().st_mtime:
                import pictures
                out.parent.mkdir(parents=True, exist_ok=True)
                tmp = out.with_name(f".{post['id']}.{os.getpid()}.jpg")
                if not pictures.make_jpeg(src, tmp, COVER):
                    try:
                        tmp.unlink()            # our own scratch picture
                    except OSError:
                        pass
                    return None
                this_computer.replace(tmp, out)
            data = out.read_bytes()
        except (OSError, Exception):  # noqa: BLE001  (a picture is a nicety, never a stop)
            return None
        return data if data[:2] == b"\xff\xd8" else None
    return None


START_AT = 0.5                         # v38: a video's cover is its start, this many seconds in
_COVER_TRIED = {}                      # (post id, source) -> when a video cover last couldn't be made (this run)


def _video_cover_bytes(kit, post, src):
    """cover_bytes for a video or a clip (v38): made once, named by the post and by the video as it is now (its
    size and time), so a re-recorded video gets a new cover and none is ever written over; this post's earlier
    video covers are tidied away (our own small pictures). One that couldn't be made is not tried again for ten
    minutes (a video the Mac can't read would otherwise be tried on every page load)."""
    import hashlib
    import time
    try:
        p = src[1] if src[0] == "video" else (_clip_path(src[1], src[2]) or Path(str(src[1]) + "/" + src[2]))
        st = p.stat() if p.is_file() else None
        ident = repr(("start", src, st.st_size, int(st.st_mtime)) if st else ("start", src))
        sig = _clip_sig(src[1], src[2]) if src[0] == "clip" else None
        if sig is not None:
            ident = repr(("start", src) + sig)          # ours (kit points): the same cover with the drive out and back
        stem = "v-" + hashlib.sha1(post["id"].encode("utf-8")).hexdigest()[:12]
        out = kit / ".kit" / COVERS / (stem + "-" + hashlib.sha1(ident.encode("utf-8")).hexdigest()[:10] + ".jpg")
        if not out.is_file():
            key = (post["id"], ident)
            if time.time() - _COVER_TRIED.get(key, 0) < 600:
                return None
            out.parent.mkdir(parents=True, exist_ok=True)
            try:
                made = _video_cover(src, out)
            except (Exception, SystemExit):  # noqa: BLE001  (v38 fix: a video that raised is not tried again on every page load either)
                made = False
            if not made:
                if sig is None or _clip_path(src[1], src[2]) is not None:     # ours (kit points): only away: tried again once it is back
                    _COVER_TRIED[key] = time.time()
                return None
            for old in _listing(out.parent):
                if old.startswith(stem + "-") and old.endswith(".jpg") and old != out.name:
                    try:
                        (out.parent / old).unlink()     # this post's own earlier cover, ours
                    except OSError:
                        pass
        data = out.read_bytes()
    except (OSError, Exception):  # noqa: BLE001  (a picture is a nicety, never a stop)
        return None
    return data if data[:2] == b"\xff\xd8" else None


def _old_shown(s):
    """A version 11 single post's name as the Assistant shows it: the name they gave it with Rename on its own
    page (posts.shown_name, the one function that reads a kit's shown name), else the name it was made under."""
    try:
        h = posts.home()
        rec = json.loads((h / posts.CONTENT_NAME / s["folder"] / ".kit" / "kit.json").read_text(encoding="utf-8"))
        return posts.shown_name(rec, s["name"]) or s["name"]
    except (Exception, SystemExit):  # noqa: BLE001
        return s["name"]


def _cal_of(kit, p):
    """v42 (Nicole, Dec 15: "if you're in the single posts, how do you add it to your calendar?"): what the
    "Put it on your calendar?" pop-up (put-day.js) needs for this single post, the same as its own page passes:
    {kit, reel} | {kit, talk} | {kit, design, what: 'design'|'stories'}. None when its piece or kit can't be found."""
    try:
        home = _home_kit(kit, p)
    except (Exception, SystemExit):  # noqa: BLE001
        home = None
    if home is None:
        return None
    k = p.get("kind")
    if k in REEL_KINDS and p.get("reel"):
        return {"kit": Path(home).name, "reel": str(p["reel"])}
    if k == "talking" and p.get("talk"):
        return {"kit": Path(home).name, "talk": str(p["talk"])}
    if k in ("carousel", "stories") and p.get("design"):
        return {"kit": Path(home).name, "design": str(p["design"]), "what": "stories" if k == "stories" else "design"}
    return None


def all_posts(with_cal=True):
    """Every single post, newest first, as the page draws it: {id, name, date, files, what, cover, video}. The new
    ones from every standing kit, and version 11's (each in its own kit) beside them. Names and page addresses
    only, never a path."""
    out = []
    for kit in standing_kits():
        try:
            d = load_posts(kit)
        except Trouble:
            continue
        for p in d["posts"]:
            n = len(p.get("photos") or []) + len(p.get("videos") or [])
            one = {"id": p["id"], "name": str(p.get("name") or WORDS["what_" + p["kind"]]), "date": str(p.get("made") or "")[:10],
                   "files": n, "what": WORDS["what_" + p["kind"]], "cover": _cover(kit, p), "video": _is_video(kit, p),
                   "_made": (str(p.get("made") or ""), len(out))}
            if p.get("home"):
                # brought over from the old My vault post kit (bring_vault): its files are the library's, not this kit's
                one["files"] = None
                one["note"] = OUR_WORDS["from_vault"]
            one["cal"] = _cal_of(kit, p) if with_cal else None          # ours (v42): only where it is drawn; v42: Put on my calendar from the card's ⋯ (None when it can't be found)
            out.append(one)
    try:
        import one_video
        old = one_video.singles()
    except (Exception, SystemExit):  # noqa: BLE001
        old = []
    for s in old:
        out.append({"id": OLD + s["folder"], "name": _old_shown(s), "date": s.get("date") or "", "files": 1,
                    "what": OUR_WORDS["old_talk"] if s["as"] == "talking" else OUR_WORDS["old_clip"], "cover": None, "video": True,
                    "_made": (s.get("date") or "", -1)})
    out.sort(key=lambda x: x["_made"], reverse=True)
    arch = archived_ids()
    for x in out:
        x.pop("_made")
        x["archived"] = x["id"] in arch          # round 35: the Archived tab
    return out


def row_facts():
    """For the post kits page's Single posts row (lane P draws it): how many, the line that says so in her words,
    up to three covers (None where a single post has no photo: the page draws its play mark), and the page."""
    got = [x for x in all_posts(with_cal=False) if not x.get("archived")]     # ours (v42): no calendar look-up for the row; round 35: archived ones stay off the row
    n = len(got)
    count = "" if not n else (WORDS["row_post"] if n == 1 else WORDS["row_posts"].format(n=n))
    return {"count": n, "title": WORDS["h1_plain"], "small": WORDS["row_small"] + (" · " + count if count else ""),
            "button": WORDS["new"], "covers": [{"url": x["cover"], "video": x["video"]} for x in got[:ROW_COVERS]],
            "page": "/single-posts"}


# ---------------------------------------------------------------- the Single posts page (screenshot 04)

# The page's look, in ONE block: the home look (home.HOME_LOOK's own names: Helvetica, #EDEAE4, #F5F3EF, #111,
# #6E6A64, #D9603A), laid out as her mock-up's Single posts view.
LOOK = r"""
/* v42 (Nicole, Dec 15, her approved mock-up "single posts page (Dec 15)"): laid out like Your post kits
   (post_kits.py's own sizes): title left and + New single post right, the ideas as a row, search and count,
   the cards, See archived at the bottom. Taller pictures (4:5, set a little high) so heads aren't cut off. */
*{box-sizing:border-box}
html,body{background:var(--cream)}
body{margin:0;color:var(--ink);font:400 15px/1.45 var(--sans);letter-spacing:-.01em;-webkit-font-smoothing:antialiased}
button,input{font:inherit;letter-spacing:inherit;color:inherit}
[hidden]{display:none!important}
.wrap{max-width:1100px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 64px}
.bar{display:flex;align-items:center;gap:14px;min-height:52px;border-bottom:1px solid var(--ink)}
.bar .brand b{font:700 12px/1 var(--sans);color:var(--accent);letter-spacing:.02em;text-transform:uppercase}
.bar .brand small{font:400 12px/1 var(--sans);color:var(--ink-2);margin-left:8px;letter-spacing:0}
.bar .home{margin-left:auto;font:400 12px/1 var(--sans);color:var(--ink);text-decoration:underline;text-underline-offset:3px}
.bar .when{font:400 12px/1 var(--sans);color:var(--ink-2)}
.crumbs{margin-top:22px;font-size:13px;color:var(--ink-2)}
.crumbs a{color:var(--ink);text-decoration:underline;text-underline-offset:3px}
.head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:34px 0 6px}
.head>div{min-width:0}
h1{margin:0;font:700 clamp(28px,3vw,40px)/1.05 var(--sans);letter-spacing:-.01em}
h1 em{font-style:normal;color:var(--accent)}
.sub{margin:6px 0 0;color:var(--ink-2);font-size:15px}
.new{display:inline-flex;align-items:center;gap:6px;background:var(--accent);color:#fff;border:0;padding:13px 18px;font:700 15px/1 var(--sans);cursor:pointer}
.new:hover{background:#c4532f}
.say{min-height:0;margin:6px 0 0;font-size:13px;color:var(--ink-2)}
.say:empty{margin:0}
/* the ideas row: the post kits page's cream row */
.rowc{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px;align-items:center;background:var(--paper);padding:10px 14px 10px 10px;cursor:pointer;margin:24px 0 10px;outline:2px solid transparent;outline-offset:-2px}
.rowc:hover,.rowc:focus-visible{outline-color:var(--ink)}
.rowc .ims{display:flex;gap:3px}
.rowc .ims span{display:block;width:54px;height:54px;background:var(--placeholder);overflow:hidden}
.rowc .ims span img{display:block;width:100%;height:100%;object-fit:cover}
.rowc b{font:700 17px/1.1 var(--sans);display:block}
.rowc small{color:var(--ink-2);font-size:13px;overflow-wrap:anywhere}
.rowc .go{border:1px solid var(--ink);background:#fff;padding:9px 12px;font:700 13px/1 var(--sans);width:150px;text-align:center;cursor:pointer}
.rowc .go:hover{background:var(--ink);color:#fff}
.tools{display:flex;gap:10px;align-items:center;margin:22px 0 14px}
.find{flex:1;max-width:340px;font:400 15px/1 var(--sans);padding:11px 13px;border:1px solid #d8d3cb;background:#fff;border-radius:0}
.find:focus{outline:0;border-color:var(--ink)}
.count{margin-left:auto;font-size:13px;color:var(--ink-2)}
.grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-top:4px}
@media(max-width:1000px){.grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:780px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:520px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.grid>p{grid-column:1/-1;margin:0;color:var(--ink-2)}
.kit{position:relative;background:var(--paper);cursor:pointer;outline:2px solid transparent;outline-offset:-2px;transition:outline-color .15s;min-width:0}
.kit:hover,.kit:focus-visible{outline-color:var(--ink)}
.kit .pic{aspect-ratio:4/5;background:var(--placeholder) 50% 22%/cover no-repeat;position:relative}
.kit .pic.novid{background:var(--ink-2)}
.kit .pic .play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:38px;height:38px;border-radius:50%;background:rgba(255,255,255,.9);display:grid;place-items:center;font-size:14px;color:var(--ink);padding-left:3px}
.kit .tx{padding:9px 10px 11px}
.kit .kind{font:700 10.5px/1 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);margin:0 0 5px}
.kit .nm{display:flex;align-items:center;gap:6px;min-height:24px}
.kit .nm b{font:700 14px/1.2 var(--sans);overflow-wrap:anywhere;min-width:0}
.kit .pen{opacity:0;border:0;background:none;padding:2px 4px;cursor:pointer;color:var(--ink-2);font-size:14px;line-height:1}
.kit:hover .pen,.kit .pen:focus{opacity:1}
@media(hover:none),(max-width:600px){.kit .pen{opacity:1}}
.kit .pen:hover{color:var(--ink)}
.kit input.rn{flex:1;min-width:0;width:100%;font:700 14px/1.2 var(--sans);padding:3px 6px;border:1.5px solid var(--accent);background:#fff;border-radius:0;outline:0}
.kit .meta{margin-top:2px;font-size:12px;color:var(--ink-2)}
.kit .from{margin-top:2px;font-size:12px;color:var(--ink-2)}
.kit .note{margin:6px 0 0;font-size:12px;color:var(--late,#B3402A)}
.kit .note:empty{display:none}
.kit .more{position:absolute;top:8px;right:8px;width:26px;height:26px;border:0;background:rgba(255,255,255,.92);cursor:pointer;font:700 14px/1 var(--sans);padding:0;z-index:2}
.kit .menu{position:absolute;top:38px;right:8px;z-index:3;background:#fff;border:1px solid var(--ink);min-width:170px}
.kit .menu button{display:block;width:100%;text-align:left;border:0;background:none;padding:10px 12px;cursor:pointer;font-size:14px}
.kit .menu button:hover,.kit .menu button:focus-visible{background:var(--cream)}
.kit .menu button.cal{font-weight:700}
.archived{margin-top:26px;font-size:14px}
.lnk{background:none;border:0;padding:0;color:var(--ink);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.archlist{margin-top:12px}
.archlist .kit{opacity:.75}
.empty{margin-top:14px;color:var(--ink-2)}
/* v42: first time, no single posts yet (the post kits page's own how-to) */
.first{max-width:680px;margin:22px 0 0}
.first p{margin:0 0 14px;font-size:16px}
.steps{display:grid;gap:10px;margin:18px 0 22px}
.step{display:grid;grid-template-columns:34px minmax(0,1fr);gap:12px;align-items:start;background:var(--paper);padding:14px}
.step i{font:700 15px/34px var(--sans);font-style:normal;text-align:center;background:var(--ink);color:#fff;width:34px;height:34px}
.step b{display:block;font-size:16px}
.step small{color:var(--ink-2);font-size:13.5px}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:11px 16px;font-size:14px;opacity:0;transition:.25s;z-index:30;pointer-events:none;max-width:calc(100% - 32px)}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
@media(max-width:600px){.head{margin-top:22px}.new{width:100%;justify-content:center}.count{display:none}
 .rowc{grid-template-columns:auto minmax(0,1fr)}.rowc .go{grid-column:1/-1;width:100%}}
"""

PAGE_JS = r"""
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fill = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
const niceDay = d => { const t = new Date(String(d).slice(0, 10) + 'T12:00'); return isNaN(t) ? '' : t.toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'}); };
let POSTS = [], archOn = false, editing = 0;
async function post(path, body){
  try { const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}); return await r.json(); }
  catch (e) { return {ok: false, words: W.didnt}; }
}
const say = t => { const e = $('toast'); e.textContent = t; e.classList.add('on'); clearTimeout(say.t); say.t = setTimeout(() => e.classList.remove('on'), 2800); };
function card(p){
  const el = document.createElement('div'); el.className = 'kit'; el.tabIndex = 0; el.dataset.id = p.id;
  el.setAttribute('role', 'link'); el.setAttribute('aria-label', fill(W.open_aria, {name: p.name}));
  const play = (p.video || !p.cover) ? '<span class="play" aria-hidden="true">▶</span>' : '';     // v38: a video keeps its play mark on its still
  const pic = p.cover ? `<div class="pic" style="background-image:url('${esc(p.cover.replace(/'/g, '%27'))}')">${play}</div>` : `<div class="pic novid">${play}</div>`;
  const meta = [niceDay(p.date), p.files == null ? '' : (p.files === 1 ? W.file : fill(W.files, {n: p.files}))].filter(Boolean).join(' · ');
  const cal = p.cal ? `<button type="button" role="menuitem" class="cal" data-a="cal">${esc(W.put_cal)}</button>` : '';
  el.innerHTML = `${pic}
    <button class="more" type="button" aria-haspopup="menu" aria-expanded="false" aria-label="${esc(W.more)}">⋯</button>
    <div class="menu" role="menu" hidden>${cal}<button type="button" role="menuitem" data-a="rename">${esc(W.rename)}</button><button type="button" role="menuitem" data-a="arch">${esc(p.archived ? W.unarchive : W.archive)}</button></div>
    <div class="tx"><p class="kind">${esc(p.what)}</p><div class="nm"><b>${esc(p.name)}</b><button class="pen" type="button" title="${esc(W.rename)}" aria-label="${esc(fill(W.rename_aria, {name: p.name}))}">✎</button></div>
    <div class="meta">${esc(meta)}</div>${p.note ? `<div class="from">${esc(p.note)}</div>` : ''}<p class="note" role="status"></p></div>`;
  const menu = el.querySelector('.menu'), more = el.querySelector('.more');
  const open = async () => { const d = await post('/single-open', {id: p.id});
    if (d && d.ok && d.url) { location.href = d.url; return; } el.querySelector('.note').textContent = (d && d.words) || W.didnt; };
  el.onclick = e => {
    if (e.target.closest('.more')) { e.stopPropagation(); const was = menu.hidden; closeMenus(); menu.hidden = !was; more.setAttribute('aria-expanded', was ? 'true' : 'false'); return; }
    const a = e.target.closest('.menu button');
    if (a) { e.stopPropagation(); closeMenus();
      if (a.dataset.a === 'cal') putOn(el, p); else if (a.dataset.a === 'rename') rename(el, p); else archive(el, p);
      return; }
    if (e.target.closest('.pen')) { e.stopPropagation(); rename(el, p); return; }
    if (e.target.closest('input') || e.target.closest('.menu')) return;
    open();
  };
  el.onkeydown = e => { if (e.key === 'Enter' && e.target === el) open(); if (e.key === 'Escape') closeMenus(); };
  return el;
}
function closeMenus(){ document.querySelectorAll('.kit .menu').forEach(m => m.hidden = true); document.querySelectorAll('.kit .more').forEach(b => b.setAttribute('aria-expanded', 'false')); }
document.addEventListener('click', e => { if (!e.target.closest('.kit')) closeMenus(); });
// v42 (Nicole, Dec 15): the same "Put it on your calendar?" pop-up a post kit's pieces use (put-day.js), with the
// calendar's own photos on the days that have a post
function putOn(el, p){
  if (!p.cal || typeof window.putOnCalendar !== 'function') { el.querySelector('.note').textContent = W.cal_cant; return; }
  let got = null;
  const o = Object.assign({}, p.cal, {single: true, onDone: r => { got = r; if (r && r.already) say(W.cal_already); }});
  // ours (v42): the pop-up couldn't be loaded (its post or kit can't be found right now, a drive unplugged): said on
  // the card, never a press that does nothing
  Promise.resolve(window.putOnCalendar(o)).then(shown => { if (!shown && !(got && got.already)) el.querySelector('.note').textContent = W.didnt; },
    () => { el.querySelector('.note').textContent = W.didnt; });
}
function rename(el, p){
  const nm = el.querySelector('.nm'); const old = p.name;
  nm.innerHTML = '<input class="rn" type="text" maxlength="60">'; const inp = nm.querySelector('input');
  inp.setAttribute('aria-label', W.rename); inp.value = old; inp.focus(); inp.select();
  editing++; let done = false;
  const fin = async keep => { if (done) return; done = true; const v = inp.value.trim(); let words = '';
    if (keep && v && v !== old) { const d = await post('/single-rename', {id: p.id, name: v});
      if (d && d.ok) p.name = d.name || v; words = (d && d.words) || (d && d.ok ? '' : W.didnt); }
    editing--; draw();
    if (words) { const c = document.querySelector('.kit[data-id="' + CSS.escape(p.id) + '"] .note'); if (c) c.textContent = words; } };
  inp.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') fin(true); if (e.key === 'Escape') fin(false); }; inp.onblur = () => fin(true); inp.onclick = e => e.stopPropagation();
}
async function archive(el, p){
  const on = !p.archived, d = await post('/single-archive', {id: p.id, on});
  if (d && d.ok) { p.archived = on; draw(); say(on ? W.archived : W.unarchived); }
  else { const c = el.querySelector('.note'); if (c) c.textContent = (d && d.words) || W.didnt; }
}
function draw(){
  if (editing) return;
  const q = $('find').value.trim().toLowerCase();
  const match = p => !q || String(p.name).toLowerCase().includes(q) || String(p.what).toLowerCase().includes(q);
  const live = POSTS.filter(p => !p.archived), arch = POSTS.filter(p => p.archived);
  const g = $('grid'); g.innerHTML = '';
  const list = live.filter(match); list.forEach(p => g.append(card(p)));
  if (q && !list.length) { const m = document.createElement('p'); m.textContent = fill(W.no_match, {q}); g.append(m); }
  // ours (v42): every single post archived: one line says where they are, never an empty grid with no word
  if (!q && !live.length && arch.length) { const m = document.createElement('p'); m.className = 'allarch'; m.textContent = W.all_arch; g.append(m); }
  $('empty').hidden = POSTS.length > 0;
  $('tools').hidden = !POSTS.length;            // v42: no search or count before the first single post
  $('count').textContent = live.length === 1 ? W.count_one : fill(W.count, {n: live.length});
  $('archBox').hidden = !arch.length && !archOn;
  $('archBtn').textContent = fill(archOn ? W.hide_arch : W.see_arch, {n: arch.length});
  $('archBtn').setAttribute('aria-expanded', archOn ? 'true' : 'false');
  const a = $('arch'); a.innerHTML = ''; a.hidden = !archOn; arch.filter(match).forEach(p => a.append(card(p)));
}
$('find').oninput = () => draw();
$('archBtn').onclick = () => { archOn = !archOn; draw(); };
async function load(){
  try { const d = await (await fetch('/single-posts-data', {cache: 'no-store'})).json(); if (!d || !d.ok) throw 0; POSTS = d.posts || []; $('pageSay').textContent = ''; draw(); }
  catch (e) { $('pageSay').textContent = W.cant_list; }
}
// the ideas row: the first photo of each of the newest ideas (the ideas page's own record)
async function ideasRow(){
  try {
    const d = await (await fetch('/single-ideas-state', {cache: 'no-store'})).json();
    const sets = [d.newest].concat(d.older || []).filter(Boolean);
    const pics = [].concat(...sets.map(s => s.ideas || [])).map(i => (i.thumbs || [])[0]).filter(Boolean).slice(0, 3);
    $('iIms').innerHTML = pics.map(u => `<span><img src="${esc(u)}" alt="" loading="lazy" onerror="this.parentNode.remove()"></span>`).join('');
  } catch (e) {}
}
$('ideas').onclick = () => { location.href = '/single-ideas'; };
$('ideas').onkeydown = e => { if (e.key === 'Enter' && e.target === $('ideas')) location.href = '/single-ideas'; };
$('new').onclick = () => { if (window.open_new_kit_box) open_new_kit_box({mode: 'single'}); };
$('firstBtn').onclick = () => $('new').click();
load(); ideasRow();
if (/[?&]new=1(&|$)/.test(location.search)) setTimeout(() => $('new').click(), 60);
"""


def page_html():
    import brand
    import home
    import home_base
    import ideas_page
    e = html.escape
    words = {k: WORDS[k] for k in ("files", "file", "rename")}
    words.update({k: OUR_WORDS[k] for k in ("cant_list", "didnt", "rename_aria", "open_aria", "no_match", "more", "archive", "unarchive",
                                             "archived", "unarchived", "count", "count_one", "see_arch", "hide_arch", "put_cal", "cal_already", "cal_cant", "all_arch")})
    import new_kit_box
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title(WORDS['h1_plain']))}</title><style>{home.HOME_LOOK}{LOOK}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}<a class='home' href='/home'>&larr; {e(WORDS['home'])}</a>"
            f"<span class='when'>{e(home_base.today_words())}</span></div>"
            f"<nav class='crumbs' aria-label='Where you are'><a href='/home'>{e(WORDS['home'])}</a> › <a href='/make-posts'>{e(WORDS['back'])}</a> › <span aria-current='page'>{e(WORDS['h1_plain'])}</span></nav>"
            f"<div class='head'><div><h1>{WORDS['h1']}</h1><p class='sub'>{e(WORDS['lede'])}</p></div>"
            f"<button class='new' type='button' id='new'>{e(WORDS['new'])}</button></div>"
            f"<p class='say' id='pageSay' role='status'></p>"
            f"<div class='rowc' id='ideas' tabindex='0' role='link'><div class='ims' id='iIms'></div>"
            f"<div><b>{e(WORDS['ideas_title'])}</b><small>{e(WORDS['ideas_small'])}</small></div>"
            f"<button class='go' type='button'>{e(WORDS['ideas_go'])}</button></div>"
            f"<div class='tools' id='tools' hidden><input class='find' id='find' type='search' placeholder='{e(WORDS['find'], quote=True)}' aria-label='{e(WORDS['find'], quote=True)}'>"
            f"<span class='count' id='count'></span></div>"
            f"<div class='grid' id='grid'></div>"
            f"<div class='first' id='empty' hidden><p>{e(OUR_WORDS['first_p'])}</p><div class='steps'>"
            f"<div class='step'><i>1</i><div><b>{e(OUR_WORDS['first_1'])}</b><small>{e(OUR_WORDS['first_1s'])}</small></div></div>"
            f"<div class='step'><i>2</i><div><b>{e(OUR_WORDS['first_2'])}</b><small>{e(OUR_WORDS['first_2s'])}</small></div></div></div>"
            f"<button class='new' type='button' id='firstBtn'>{e(OUR_WORDS['first_go'])}</button></div>"
            f"<div class='archived' id='archBox' hidden><button class='lnk' type='button' id='archBtn' aria-expanded='false' aria-controls='arch'></button>"
            f"<div class='grid archlist' id='arch' hidden></div></div>"
            f"<div class='toast' id='toast' role='status' aria-live='polite'></div></div>"
            f"{new_kit_box.script_tag()}{ideas_page.putday_tag()}"
            f"<script>const W = {home._json_for_script(words)};{PAGE_JS}</script></body></html>")


def _send(handler, obj, code=200):
    import new_kit_box
    return new_kit_box._send(handler, obj, code)


def talk_cover_bytes(kit_name, vid):
    """Round 30 (Dec 6, Nicole: talking to camera posts show on the calendar): GET /talk-cover?kit=&talk=, a small
    JPEG of the start of one of a kit's talking reels' video (half a second in, as every video single post's cover),
    made once in that kit's own hidden folder (.kit/single-covers; the video is only read). The kit is found by its
    exact name in Your Content and the video through the talking reel's own record; nothing a page sends is ever
    part of a path. None when there is no video yet (the tile keeps its plain look)."""
    import arrange
    import talking_rec
    try:
        kit = arrange.kit_by_name(kit_name)
        if kit is None or not isinstance(vid, str) or not 1 <= len(vid) <= 40:
            return None
        if vid not in {v["id"] for v in talking_rec.reel_info(kit)["versions"]}:
            return None
        name = talking_rec.load(kit, reel=vid).get("video")
        talk = talking_rec.talk_by_name(kit, name) if isinstance(name, str) and name else None
        import vault
        if vault.points_at(kit):
            # ours (kit points): the kit points at its talking video: found and named by its record (the picture stays
            # the same with the drive out), the small copy standing in while it can't be used
            return _video_cover_bytes(kit, {"id": "talk-" + vid}, ("clip", kit, str(name), 0.0, 0.0)) if isinstance(name, str) and name else None
        p = Path(talk["path"]) if talk and talk.get("path") else None
        if p is None or p.is_symlink() or not p.is_file():
            return None
        return _video_cover_bytes(kit, {"id": "talk-" + vid}, ("video", p))
    except (Exception, SystemExit):  # noqa: BLE001  (a picture is a nicety, never a stop)
        return None


def handle_get(handler, path, q):
    """new_kit_box.handle_get has checked who is asking (this server's own name, never another website)."""
    import new_kit_box
    if path == "/talk-cover":
        k, v = q.get("kit", [""]), q.get("talk", [""])
        data = talk_cover_bytes(k[0] if k else "", v[0] if v else "")
        if data is None:
            return _send(handler, {"ok": False}, 404)
        return new_kit_box._send_bytes(handler, data, "image/jpeg", cache="private, max-age=600")
    if path == "/single-posts":
        return new_kit_box._send_bytes(handler, page_html().encode("utf-8"), "text/html; charset=utf-8")
    if path == "/single-cover":
        v = q.get("id", [""])
        data = cover_bytes(v[0] if v else "")
        if data is None:
            return _send(handler, {"ok": False}, 404)
        return new_kit_box._send_bytes(handler, data, "image/jpeg", cache="private, max-age=600")
    got = all_posts()
    return _send(handler, {"ok": True, "posts": got, "count": len(got)})


def handle_post(handler, path, query):
    import arrange
    try:
        refused = arrange.guard(handler, "application/json", 1200, path)
        if refused is None and (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _send(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if not isinstance(body, dict) or not isinstance(body.get("id"), str) or not 1 <= len(body["id"]) <= 260:
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if path == "/single-open":
            if set(body) != {"id"}:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            ok, got = open_post(body["id"])
            return _send(handler, {"ok": True, "url": got} if ok else {"ok": False, "words": got})
        if path == "/single-archive":           # round 35: the Archived tab
            if set(body) != {"id", "on"} or not isinstance(body["on"], bool):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            try:
                ok = set_archived(body["id"], body["on"])
            except Trouble as ex:
                return _send(handler, {"ok": False, "words": str(ex)}, 409)
            return _send(handler, {"ok": True} if ok else {"ok": False, "words": OUR_WORDS["gone"]})
        if path == "/single-rename":
            if set(body) != {"id", "name"} or not isinstance(body["name"], str) or len(body["name"]) > 200:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            ok, words, name = rename_post(body["id"], body["name"])
            return _send(handler, {"ok": ok, "words": words, "name": name})
        return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
    except (Exception, SystemExit) as ex:  # noqa: BLE001
        try:
            print(f"single posts: POST {path} failed: {ex.__class__.__name__}: {str(ex)[:200]}", flush=True)
        except (OSError, ValueError):
            pass
        return _send(handler, {"ok": False, "words": OUR_WORDS["didnt"]}, 500)


# ---------------------------------------------------------------- moving off the old My vault post kit (v36 section 13)

# Nicole: "the reels, carousels and stories made in the 'My vault' post kit (Reel 1, 2, 3…) become single posts.
# The 'My vault' post kit page ... and its 'Your reels' bar go away." ONE migration command, run by the post kits
# page the first time it finds a My vault kit with pieces. Our way: nothing is moved or copied. The vault's folder
# stays as the library's store, and its reel, talking and design records stay exactly where they are (a reel of the
# vault names its photos by the vault's numbers and its clips by "Footage/<shoot>/<file>", which are only right
# there). Each piece gets a single post entry in the standing kit's record that says where its piece lives
# ("home": the vault's folder name), so it is listed, opened, renamed and queued as a single post. The plan is
# written first to the vault's own log (brought-to-singles.json: what was found, what was brought), the version
# before of the standing kit's record is kept (save_posts), and the same piece is never brought twice (its id is
# made from the piece: "vault:reel:v2").

BRING_LOG = "brought-to-singles.json"


def _vault_pieces(v):
    """Every reel, talking reel and design of the old My vault post kit, as (what, ref, kind, name), the blank
    ones (a reel page only opened) left out. Also says whether every part could be read: a part that could not be
    read is never taken for "nothing there" (the migration is then not marked done, and the next look tries again)."""
    out = []
    whole = [True]
    try:
        import bring_older
        import reel_page
        import reels
        if not reel_page.readable(v):
            # (v36 fix round) load() hands back an empty record for one that is there and can't be read: that is
            # never "no reels"
            raise OSError("the vault's reel record can't be read")
        rec = reel_page.load(v)
        names = {x["id"]: x["name"] for x in reels.listed(rec, reel_page.REEL_FIRST)}
        for vid, d in reels.each(rec, reel_page.REEL_LIVE, reel_page.REEL_FIRST):
            if not isinstance(d, dict):
                continue
            slim = {k: d[k] for k in ("saved", "moments", "claude_bts", "claude", "removed", "claude_earlier") if k in d}
            if bring_older.reel_blank(slim) and not d.get("made"):
                continue
            kind = reel_page.reel_kind(d.get("saved")) or "photos"
            out.append(("reel", str(vid), kind if kind in REEL_KINDS else "photos", str(names.get(vid) or WORDS["what_" + kind])))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        whole[0] = False
        say(f"bring-vault: the vault's reels couldn't be read ({e.__class__.__name__})")
    try:
        import talking_rec as TR
        unreadable = (TR.Unreadable, TR.Busy)
    except (Exception, SystemExit):  # noqa: BLE001
        TR, unreadable = None, ()
    try:
        if TR is None:
            raise LookupError("no talking reels here")
        info = TR.reel_info(v)
        for x in info.get("versions") or []:
            try:
                has = bool(TR.load(v, x["id"]).get("video"))
            except (Exception, SystemExit) as e:  # noqa: BLE001
                has = False
                if unreadable and isinstance(e, unreadable):
                    whole[0] = False            # (v36 fix round) there and unreadable is never "no video"
            if has:
                out.append(("talk", str(x["id"]), "talking", str(x.get("name") or WORDS["what_talking"])))
    except unreadable as e:
        # (v36 fix round) a talking record that is there and can't be read now is not "no talking reels"
        whole[0] = False
        say(f"bring-vault: the vault's talking reels couldn't be read ({e.__class__.__name__})")
    except (Exception, SystemExit):  # noqa: BLE001  (a vault with no talking record)
        pass
    try:
        import design
        for kind, k in (("carousel", design.CAROUSEL), ("stories", design.STORIES)):
            for d in design.list_designs(v, k):
                if design.untouched(v, d, k):
                    continue                    # the Assistant's own first design, never changed: nothing of theirs to bring
                out.append(("design", str(d["id"]), kind, str(d.get("name") or WORDS["what_" + kind])))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        whole[0] = False
        say(f"bring-vault: the vault's designs couldn't be read ({e.__class__.__name__})")
    if os.environ.get("STUDIO_BRING_VAULT_UNREAD_FOR_TESTS"):
        whole[0] = False                            # tests only: as if a part could not be read just now
    return out, whole[0]


def vault_page_is_a_post(v, page, query):
    """(v36 fix round) Is the old My vault kit's page at this address one of its pieces that is (or is about to be)
    a single post? `page` "design" | "reel" | "talking"; `query` the address's own query. The designers name their
    design (&design=); the reel and talking pages show the reel that is open (or the &reel= named). True for a
    piece brought over (bring_vault) or still to be brought (_vault_pieces, not blank); False for anything else:
    a new design, a blank reel, a talking reel with no video, which is never made in Your library (section 13).
    True when anything can't be read (the page shows as before; never a wrong redirect)."""
    from urllib.parse import parse_qs
    q = parse_qs(query or "")
    try:
        if page == "design":
            what, ref = "design", (q.get("design") or [""])[0]
        elif page == "reel":
            import reel_page
            import reels
            what = "reel"
            ref = (q.get("reel") or [""])[0] or str(reels.current(reel_page.load(v), reel_page.REEL_FIRST))
        else:
            import talking_rec as TR
            what, ref = "talk", str(TR.reel_info(v)["current"])
        if not ref:
            return False
        for kit in standing_kits():
            if any(p.get("from_vault") and p.get(what) == ref for p in load_posts(kit)["posts"]):
                return True
        pieces, _whole = _vault_pieces(v)
        return any(w == what and r == ref for w, r, _k, _n in pieces)
    except (Exception, SystemExit):  # noqa: BLE001
        return True


BRING_LOG_PREV = "brought-to-singles.prev.json"


def _read_bring_log(log_path):
    """The migration's own log, read as the box reads its log: not there, {}; there and unreadable just now, a stop
    in plain words with nothing written; damaged (half written), kept aside under a dated name (never over a file)
    and the version before carries on."""
    import json as _j
    try:
        raw = log_path.read_bytes()
    except FileNotFoundError:
        return {}
    except OSError:
        raise Trouble(OUR_WORDS["unread"])
    try:
        d = _j.loads(raw.decode("utf-8"))
        if isinstance(d, dict):
            return d
    except (ValueError, UnicodeDecodeError):
        pass
    stamp = datetime.now().strftime("%Y-%m-%d %H%M%S")
    cand, i = f"brought-to-singles.damaged-{stamp}.json", 2
    while (log_path.parent / cand).exists():
        cand, i = f"brought-to-singles.damaged-{stamp} ({i}).json", i + 1
    try:
        with open(log_path.parent / cand, "xb") as f:
            f.write(raw)
    except OSError:
        raise Trouble(OUR_WORDS["unread"])
    prev = _json(log_path.with_name(BRING_LOG_PREV))
    return dict(prev) if isinstance(prev, dict) else {}


def bring_vault(dry_run=False):
    """`single_posts.py bring-vault`: the old My vault post kit's reels, carousels and stories become single posts
    (listed on the Single posts page; their records stay in the vault's folder). Plan first, log first, nothing
    deleted or moved, safe twice. Returns {"found", "brought", "already", "vault"}; raises Trouble in plain words."""
    import vault
    v = vault.find()
    if v is None:
        return {"found": 0, "brought": 0, "already": 0, "vault": None}
    pieces, whole = _vault_pieces(v)
    log_path = v / ".kit" / BRING_LOG
    log = _read_bring_log(log_path)
    plan = [{"what": w, "ref": r, "kind": k, "name": n, "id": "vault:%s:%s" % (w, r)} for w, r, k, n in pieces]
    if dry_run:
        return {"found": len(plan), "brought": 0, "already": 0, "vault": v.name, "plan": plan, "whole": whole}
    if log:
        _write_whole(log_path.with_name(BRING_LOG_PREV), log)    # the version before, kept
    log.update(plan=plan, planned=_now(), vault=v.name)
    log.setdefault("brought", [])
    _write_whole(log_path, log)                     # the plan first
    if not plan:
        if whole:
            log["done"] = _now()
            _write_whole(log_path, log)
        return {"found": 0, "brought": 0, "already": 0, "vault": v.name, "whole": whole}
    kit = standing_kit()
    brought = already = 0
    with _locked(kit) as got:
        if got is False:
            raise Trouble(OUR_WORDS["unread"])
        d = load_posts(kit)
        have = {p["id"] for p in d["posts"]}
        taken = [p.get("name") or "" for p in d["posts"]]
        for x in plan:
            if x["id"] in have:
                already += 1
                continue
            name = _free_post_name(x["name"], taken)
            taken.append(name)
            post = {"id": x["id"], "name": name, "made": _now(), "kind": x["kind"], "photos": [], "videos": [],
                    "home": v.name, "from_vault": True, x["what"]: x["ref"]}
            d["posts"].append(post)
            have.add(x["id"])
            brought += 1
        if brought:
            save_posts(kit, d)
    log["brought"] = sorted(set(log.get("brought") or []) | {x["id"] for x in plan})
    if whole:
        log["done"] = _now()                        # only when every part was read; otherwise the next look tries again
    _write_whole(log_path, log)
    return {"found": len(plan), "brought": brought, "already": already, "vault": v.name, "whole": whole}


def bring_vault_if_needed():
    """What the post kits page runs on each load: the migration when a My vault kit is there and has not been looked
    at yet (its log says nothing of "done"), and again whenever the vault holds a reel, talking reel or design the log
    has not brought yet (one made on the vault after a first run, through an old door such as Use it in a reel: Lane
    R's ask at the join). Only reads unless there is something new. Never raises; True when something was brought."""
    try:
        import vault
        v = vault.find()
        if v is None or posts.home_other():     # (another drive's folder is only being looked at: nothing is made on it)
            return False
        log = _read_bring_log(v / ".kit" / BRING_LOG)
        if log.get("done"):
            pieces, _whole = _vault_pieces(v)
            seen = set(log.get("brought") or [])
            if all(("vault:%s:%s" % (w, r)) in seen for w, r, _k, _n in pieces):
                return False
        return bring_vault()["brought"] > 0
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"bring-vault: couldn't run ({e.__class__.__name__}: {str(e)[:120]})")
        return False


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the single posts, newest first")
    b = sub.add_parser("bring-vault", help="the old My vault post kit's reels, carousels and stories become single posts (safe twice)")
    b.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.cmd == "bring-vault":
        try:
            got = bring_vault(dry_run=a.dry_run)
        except Trouble as t:
            say("STOP: " + str(t))
            return 1
        if got["vault"] is None:
            say("No vault here: nothing to bring over.")
            return 0
        if a.dry_run:
            say(f"Would bring {got['found']} piece{'s' if got['found'] != 1 else ''} from {got['vault']} into Single posts:")
            for x in got["plan"]:
                say(f"  {x['what']} {x['ref']}: {x['name']} ({x['kind']})")
            return 0
        say(f"Found {got['found']} in {got['vault']}: {got['brought']} brought into Single posts, {got['already']} already there. Nothing was moved or deleted.")
        return 0
    got = all_posts()
    if not got:
        import vault
        why = vault._away_words()           # the drive is out, or the settings can't be read: never "none yet" (Dec 24)
        if why:
            say("STOP: " + why)
            return 1
        say("No single posts yet.")
    # (v36 fix round) each post's id and its piece, for the chat: from-library --post-id, design.py open --design
    pieces = {}
    for kit in standing_kits():
        try:
            for p in load_posts(kit)["posts"]:
                ref = next((f"{w} {p[w]}" for w in ("reel", "talk", "design") if p.get(w)), "")
                pieces[p["id"]] = ref + (" (in the old vault's kit)" if p.get("home") else "")
        except Trouble:
            continue
    for p in got:
        files = "" if p["files"] is None else f", {p['files']} file{'s' if p['files'] != 1 else ''}"
        more = f"  [id {p['id']}" + (f" | {pieces[p['id']]}" if pieces.get(p["id"]) else "") + "]" if p["id"] in pieces else ""
        say(f"{p['name']}  ({p['what']}{files}, {p['date']}){more}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
