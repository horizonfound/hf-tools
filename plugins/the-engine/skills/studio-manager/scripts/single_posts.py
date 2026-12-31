#!/usr/bin/env python3
"""Single posts."""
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
import new_shoot
import posts
import studio_file
import this_computer

MARK = "singles"
MAKING = "single-post"
NAME = "Single posts"
RECORD = "single-posts.json"
RECORD_PREV = "single-posts.prev.json"
LOCK = "single-posts.lock"
FOLDERS = ("Photos", "Footage", "Talking", "Music")
NAME_MOST = 60
NAMES_MOST = 500
REEL_KINDS = ("photos", "bts", "broll")
KINDS = ("photos", "bts", "talking", "broll", "carousel", "stories")
ROW_COVERS = 3
OLD = "old:"

WORDS = {
    "h1": "Your <em>single posts</em>",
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
    "library_link": "Your library →",
    "ideas_link": "Ideas for a single post →",
    "ideas_title": "Your single post ideas",
    "ideas_small": "Stuck on what to post? I'll help you come up with ideas, and every idea I give you is saved here.",
    "ideas_go": "Open my ideas",
}

OUR_WORDS = {
    "none": "No single posts yet. Press + New single post to make your first.",
    "no_match": "No single post called “{q}”.",
    "from_vault": "Made in your old vault",
    "bring_vault_log": "brought-to-singles.json",
    "cant_list": "Couldn't load your single posts. Try again in a moment.",
    "cant_open": "I can't open that one right now. Check that the drive your Assistant folder is on is plugged in, then try again.",
    "gone": "That single post isn't there anymore.",
    "name_empty": "Type a name first.",
    "renamed": "Renamed to {name}.",
    "didnt": "That didn't work. Try again in a moment.",
    "unread": "I can't read my notes about your single posts right now, so nothing was changed. Try again in a moment.",
    "kit_unread": ("I can't read my notes about your single posts right now, so I haven't made a new one. "
                   "Try again in a moment. If it keeps happening, tell the Assistant."),
    "no_place": "There's no room left for another one of those here. Tell the Assistant.",
    "needs_photo_first": "{what} start from a photo. Tap Add photos and videos first.",
    "old_talk": "Talking reel",
    "old_clip": "B-roll reel",
    "one_piece": "A single post is one piece. To make another, go back to Single posts and press + New single post.",
    "rename_aria": "Rename {name}",
    "open_aria": "Open {name}",
    "tab_all": "Your single posts", "tab_arch": "Archived", "more": "More",
    "archive": "Archive", "unarchive": "Move back to Single posts",
    "archived": "Archived. It’s under See archived at the bottom.", "unarchived": "Moved back to your single posts.",
    "count": "{n} single posts, newest first", "count_one": "1 single post",
    "see_arch": "See archived ({n})", "hide_arch": "Hide archived ({n})",
    "first_p": "When you want to post one thing, not a whole shoot, start here.",
    "first_1": "Pick what you want to make.", "first_1s": "A reel, a carousel or stories.",
    "first_2": "Add your photos and videos.", "first_2s": "From your computer or phone, or choose them from your library. It opens right away, ready to make.",
    "first_go": "+ Make my first single post",
    "put_cal": "Put on my calendar", "cal_already": "That one is on your calendar already.",
    "cal_cant": "I can't put that one on the calendar from here. Open it and use Put it on my calendar there.",
    "all_arch": "All your single posts are archived. They’re under See archived at the bottom.",
    "none_arch": "Nothing archived yet. Archive a post from its ⋯ menu once it’s posted, and it moves here.",
}

ARCHIVE = "single-archive.json"


def _archive_path():
    return Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio")) / ARCHIVE


def _archive():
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
    if not any(p["id"] == pid for p in all_posts(with_cal=False)):
        return False
    import arrange
    import ideas
    with arrange.locked(_archive_path().with_suffix(".lock")):
        ids = _archive()
        (ids.add if on else ids.discard)(pid)
        ideas._write(_archive_path(), {"ids": sorted(ids)})
    return True


class Trouble(new_shoot.Trouble):
    pass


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


def is_standing(rec):
    return isinstance(rec, dict) and rec.get(MARK) is True


def is_standing_kit(kit):
    return is_standing(posts.kit_rec(kit)[0])


READ_AGAIN = 1.0
WAITED_FOR = 10.0
_WAITED = {}


def _number_of(name):
    if _fold(name) == _fold(NAME):
        return 1
    base, _, n = _fold(name).rpartition(" ")
    return int(n) if base == _fold(NAME) and n.isascii() and n.isdigit() and 2 <= int(n) <= NAMES_MOST else None


def _marked(d):
    try:
        return (Path(d) / ".kit" / MAKING).read_text(encoding="utf-8").strip() == MARK
    except (OSError, ValueError):
        return False


def _unread_standing(d):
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
            is_it, again = _unread_standing(d)
            if is_it:
                out.append((str((again or {}).get("made") or ""), name, d, again is not None))
    out.sort()
    if any(not made for made, *_ in out):
        out.sort(key=lambda x: _number_of(x[1]) or 0)
    return [(d, ok) for _, _, d, ok in out]


def _mended(kit):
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
            record_file.write_whole(p, rec, prev=True, ensure_ascii=False)
    except OSError:
        return False
    _WAITED.pop(str(p), None)
    say(f"The record of \"{kit.name}\" was missing, so it was written again." if state == "missing" else
        f"The record of \"{kit.name}\" was damaged. The damaged one is kept beside it, and a fresh one was written.")
    return True


def standing_kits():
    return [d for d, _ok in _standing_found()]


def _full(kit, kind):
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
    except (Exception, SystemExit):
        return False


def _home_there():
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
    import kit as kit_mod
    if make:
        other = posts.home_other()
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
    making = content / f".single-posts-{os.getpid()}"
    try:
        (making / ".kit").mkdir(parents=True, exist_ok=True)
        (making / ".kit" / MAKING).write_text(MARK, encoding="utf-8")
        for sub in FOLDERS:
            (making / sub).mkdir(exist_ok=True)
        _write_whole(making / ".kit" / "sheet.json", {"single": True, "folder": str(kit / "Photos"), "photos": [], "retired": []})
        kit_mod.save_rec(making, {"name": folder, "date": _now()[:10], "folder": folder, "single": True, MARK: True,
                                  "source": "single-posts", "photos": [], "made": _now()})
        if _listed(_listing(content), folder) is not None:
            raise FileExistsError(folder)
        os.rename(making, kit)
    except OSError as ex:
        raise Trouble(posts.could_not(ex))
    try:
        posts.hide(kit / ".kit")
    except Exception:
        pass
    say(f"Made the standing post kit \"{folder}\" for single posts.")
    return kit


def is_standing_name(name):
    try:
        import arrange
        kit = arrange.kit_by_name(name)
        return kit is not None and is_standing_kit(kit)
    except (Exception, SystemExit):
        return False


def record_path(kit):
    return Path(kit) / ".kit" / RECORD


def load_posts(kit):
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
        prev = _json(p.with_name(RECORD_PREV))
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
            pass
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


def _numbers(kit, names):
    import arrange
    by = {}
    for row in arrange.sheet_rows(kit):
        by.setdefault(_fold(Path(row["file"]).name), row["n"])
    return [by[_fold(n)] for n in names if _fold(n) in by]


_CLIP_OF = {}


def _clip_moments(rec, clips, own_videos):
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
            _CLIP_OF[str(c["lib"])] = mid
        moms.append({"id": mid, "video": video, "start": float(c["start"]), "end": float(c["end"]), "photo": None, "label": label,
                     "keep": True, "named": bool(c.get("named")) and bool(label), "by": "you", "set": True})


def _start_reel(kit, name, kind, nums, videos=(), clips=(), marks=None, texts=None):
    import arrange
    import bring_older
    import reel_page
    import reels
    with arrange.locked(reel_page.lock_path(kit)):
        try:
            rec, rows, stamp = reel_page.sync(kit)
        except reel_page.RecordUnreadable as ex:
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
        own = {str(v) for v in videos}
        if isinstance(rec.get("moments"), list):
            rec["moments"] = [m for m in rec["moments"] if isinstance(m, dict) and Path(str(m.get("video") or "")).name in own]
        if clips:
            _clip_moments(rec, clips, own)
        reel_page.start_as(saved, kind)
        on_sheet = {x["n"] for x in rows}
        marks = marks or {}
        picks = [{"n": n, "h": marks.get(n, "") if marks.get(n) in ("+", "-") else ""} for n in nums if n in on_sheet][:reel_page.MAX_PICKS]
        if kind != "broll":
            saved["picks"] = picks
            saved["mine"] = True
            saved["mine_picks"] = [dict(x) for x in picks]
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
    except (Exception, SystemExit):
        first_unused = False
    ask = {"op": "rename", "id": info["versions"][0]["id"], "name": rname} if first_unused else {"op": "new", "name": rname}
    code, out = TR.version_op(kit, ask)
    if code != 200:
        raise Trouble(str(out.get("words") or OUR_WORDS["cant_open"]))
    try:
        TR.use_video(kit, video)
    except (Exception, SystemExit) as e:
        raise Trouble(OUR_WORDS["cant_open"]) from e
    return out.get("current") or TR.reel_info(kit)["current"]


def _story_state(nums):
    import design
    k = design.K(design.STORIES)
    w, h = k["w"], k["h"]
    nums = nums[:k["slides"][1]]
    blocks = [{"id": i + 1, "n": n, "x": i * w, "y": 0, "w": w, "h": h, "ox": 0.5, "oy": 0.5, "zoom": 1, "slot": i + 1}
              for i, n in enumerate(nums)]
    return {"slides": max(1, len(nums)), "bg": "#ffffff", "blocks": blocks}


def _start_design(kit, name, kind, nums, token, layout=None):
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
    _PLAN_TEXTS[:] = [{"text": w.get("text"), "on": num_of.get(str(w.get("on")), w.get("on")),
                       "to": num_of.get(str(w.get("to")), w.get("to")), "a": w.get("a"), "b": w.get("b")}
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
            nums, layout, marks = _plan_for(kit, run, done, nums, kind)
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
            _claim_day(kit, post)
        elif _join(post, run):
            save_posts(kit, d)
    return page_for(kit, post)


def _designer_opens_empty():
    try:
        import design
        return callable(design._waits_for_library)
    except Exception:
        return False


def make_empty(kind):
    import secrets
    if kind not in KINDS or kind == "talking":
        raise Trouble(OUR_WORDS["cant_open"])
    kit = standing_kit(kind)
    if kind not in REEL_KINDS and not _designer_opens_empty():
        import arrange
        if not arrange.sheet_rows(kit):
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
        _claim_day(kit, post)
    return page_for(kit, post)


def _claim_day(kit, post):
    try:
        import ideas
        ideas.claim_single(kit, post)
    except (Exception, SystemExit):
        pass


def post_of_piece(kit, piece):
    what, _, ref = str(piece or "").partition(":")
    if what not in PIECE or not ref:
        return None
    try:
        return own_post(load_posts(kit)["posts"], what, ref)
    except Trouble:
        return None


def own_posts(posts):
    return [p for p in posts if isinstance(p, dict) and not p.get("home")]


def own_post(posts, what, ref):
    if what not in ("reel", "talk", "design") or not ref:
        return None
    return next((p for p in own_posts(posts) if p.get(what) == ref), None)


def _join(post, run):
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
    except (Exception, SystemExit):
        return None
    return None


def _run_piece(kit, run):
    ask = run.get("ask") or {}
    if ask.get("piece"):
        return str(ask["piece"])
    if ask.get("library"):
        return ""
    return piece_now(kit) or ""


def added(kit, run, join_reel=True):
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
    except (Exception, SystemExit) as e:
        say(f"single posts: the library's clips couldn't join the reel ({e.__class__.__name__})")


def _home_kit(kit, post):
    home = post.get("home")
    if not home:
        return Path(kit)
    if post.get("from_vault"):
        try:
            import vault
            return vault.find()
        except (Exception, SystemExit):
            return None
    import arrange
    return arrange.kit_by_name(str(home))


def page_for(kit, post, home=None):
    if home is None:
        home = _home_kit(kit, post)
    if home is None:
        raise Trouble(OUR_WORDS["cant_open"])
    q = quote(Path(home).name, safe="")
    kind = post["kind"]
    if kind in REEL_KINDS:
        if post.get("reel") and not post.get("home"):
            return f"/reel.html?kit={q}&kind={kind}&reel={quote(str(post['reel']), safe='')}"
        return f"/reel.html?kit={q}&kind={kind}"
    if kind == "talking":
        return f"/talking.html?kit={q}"
    return f"/design.html?kit={q}" + ("&kind=stories" if kind == "stories" else "") + f"&design={quote(str(post.get('design') or ''), safe='')}"


def open_post(pid):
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
            return False, OUR_WORDS["cant_open"]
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
        except (Exception, SystemExit):
            return False, OUR_WORDS["cant_open"]
        return True, page_for(kit, post, home)
    return False, OUR_WORDS["gone"]


def rename_post(pid, name):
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
                return False, OUR_WORDS["cant_open"], ""
            if post.get("name") != name:
                post["name"] = name
                save_posts(kit, d)
            _rename_piece(home, post, name)
            return True, OUR_WORDS["renamed"].format(name=name), name
    return False, OUR_WORDS["gone"], ""


def _rename_piece(kit, post, name):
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
    except (Exception, SystemExit) as e:
        say(f"single posts: the piece's own name couldn't follow the rename ({e.__class__.__name__})")


def _queue_follows(kit):
    import words_page
    pq = words_page._pq()
    with pq.queue_lock():
        p = pq.load()
        if not any(pq.same_kit(x, kit) for x in p.get("pieces", [])):
            return
        pq.add_for_kit(p, kit)
        pq.save(p)
        pq.write_page(p)


def scope(kit, what, ref):
    try:
        kit = Path(kit)
        if not is_standing_kit(kit):
            return None
        post = own_post(load_posts(kit)["posts"], what, ref)
        if post is None:
            return None
        return {"photos": set(_numbers(kit, post.get("photos") or [])), "videos": {str(v) for v in post.get("videos") or []}}
    except (Exception, SystemExit):
        return None


COVER = 520
COVERS = "single-covers"


def _cover(kit, post):
    try:
        src = _cover_source(kit, post)
    except (Exception, SystemExit):
        src = None
    if src is None:
        return None
    import hashlib
    extra = ()
    if src[0] in ("video", "clip"):
        try:
            vp = src[1] if src[0] == "video" else (_clip_path(src[1], src[2]) or Path(str(src[1]) + "/" + src[2]))
            sig = _clip_sig(src[1], src[2]) if src[0] == "clip" else None
            if sig is not None:
                extra = sig
            elif vp is not None and vp.is_file():
                st = vp.stat()
                extra = (st.st_size, int(st.st_mtime))
        except OSError:
            extra = ()
    mark = hashlib.sha1(repr(("start",) + tuple(src[:3]) + extra).encode("utf-8")).hexdigest()[:8]
    return "/single-cover?id=" + quote(post["id"], safe="") + "&s=" + mark


def _reel_fields(home, ref):
    import reel_page
    import reels
    if not reel_page.readable(home):
        return None
    rec = reel_page.load(home)
    return next((d for vid, d in reels.each(rec, reel_page.REEL_LIVE, reel_page.REEL_FIRST) if str(vid) == str(ref)), None)


def _clip_point(home, name):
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
    got = _clip_point(home, name)
    return (got[1]["size"], int(got[1].get("mtime") or 0)) if got and got[1] else None


def _clip_path(home, name):
    name = str(name or "")
    rest = name[len("Footage/"):] if name.startswith("Footage/") else name
    parts = [x for x in rest.split("/") if x]
    if not parts or any(x.startswith(".") or x == ".." for x in parts) or len(parts) > 2:
        return None
    got = _clip_point(home, name)
    if got is not None:
        import kit_points
        if got[1] is None:
            return None
        return kit_points.where(got[0], got[1])["path"] or kit_points.kept_video(got[0], got[1].get("vkey"))
    p = home / "Footage" / parts[0] if len(parts) == 1 else home.parent / parts[0] / "Footage" / parts[1]
    return p if p.is_file() and not p.is_symlink() else None


def _pointed_row(home, row):
    import vault
    if isinstance(row.get("kp"), str):
        return vault.points_at(home)
    return isinstance(row.get("kit"), str) and bool(row["kit"]) and vault.points_at(Path(home).parent / row["kit"])


def _cover_source(kit, post):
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
        except (Exception, SystemExit):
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
    import shutil
    import reel_page
    scratch = out.parent / ".stills"
    vm = reel_page._video()
    if src[0] == "video":
        path, f = src[1], vm.facts(src[1])
        at = START_AT if (f.get("length") or 0) >= 2 * START_AT else (f.get("length") or 0) / 2
    else:
        _k, home, name, a, b = src
        path, f = _clip_path(home, name), None
        at = min(a + START_AT, b) if b > a else a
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
        if isinstance(r, dict) and r.get("folder"):
            shutil.rmtree(Path(r["folder"]), ignore_errors=True)
        try:
            scratch.rmdir()
        except OSError:
            pass


def _is_video(kit, post):
    return post.get("kind") in REEL_KINDS + ("talking",)


def cover_bytes(pid):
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
        except (Exception, SystemExit):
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
                        tmp.unlink()
                    except OSError:
                        pass
                    return None
                this_computer.replace(tmp, out)
            data = out.read_bytes()
        except (OSError, Exception):
            return None
        return data if data[:2] == b"\xff\xd8" else None
    return None


START_AT = 0.5
_COVER_TRIED = {}


def _video_cover_bytes(kit, post, src):
    import hashlib
    import time
    try:
        p = src[1] if src[0] == "video" else (_clip_path(src[1], src[2]) or Path(str(src[1]) + "/" + src[2]))
        st = p.stat() if p.is_file() else None
        ident = repr(("start", src, st.st_size, int(st.st_mtime)) if st else ("start", src))
        sig = _clip_sig(src[1], src[2]) if src[0] == "clip" else None
        if sig is not None:
            ident = repr(("start", src) + sig)
        stem = "v-" + hashlib.sha1(post["id"].encode("utf-8")).hexdigest()[:12]
        out = kit / ".kit" / COVERS / (stem + "-" + hashlib.sha1(ident.encode("utf-8")).hexdigest()[:10] + ".jpg")
        if not out.is_file():
            key = (post["id"], ident)
            if time.time() - _COVER_TRIED.get(key, 0) < 600:
                return None
            out.parent.mkdir(parents=True, exist_ok=True)
            try:
                made = _video_cover(src, out)
            except (Exception, SystemExit):
                made = False
            if not made:
                if sig is None or _clip_path(src[1], src[2]) is not None:
                    _COVER_TRIED[key] = time.time()
                return None
            for old in _listing(out.parent):
                if old.startswith(stem + "-") and old.endswith(".jpg") and old != out.name:
                    try:
                        (out.parent / old).unlink()
                    except OSError:
                        pass
        data = out.read_bytes()
    except (OSError, Exception):
        return None
    return data if data[:2] == b"\xff\xd8" else None


def _old_shown(s):
    try:
        h = posts.home()
        rec = json.loads((h / posts.CONTENT_NAME / s["folder"] / ".kit" / "kit.json").read_text(encoding="utf-8"))
        return posts.shown_name(rec, s["name"]) or s["name"]
    except (Exception, SystemExit):
        return s["name"]


def _cal_of(kit, p):
    try:
        home = _home_kit(kit, p)
    except (Exception, SystemExit):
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
                one["files"] = None
                one["note"] = OUR_WORDS["from_vault"]
            one["cal"] = _cal_of(kit, p) if with_cal else None
            out.append(one)
    try:
        import one_video
        old = one_video.singles()
    except (Exception, SystemExit):
        old = []
    for s in old:
        out.append({"id": OLD + s["folder"], "name": _old_shown(s), "date": s.get("date") or "", "files": 1,
                    "what": OUR_WORDS["old_talk"] if s["as"] == "talking" else OUR_WORDS["old_clip"], "cover": None, "video": True,
                    "_made": (s.get("date") or "", -1)})
    out.sort(key=lambda x: x["_made"], reverse=True)
    arch = archived_ids()
    for x in out:
        x.pop("_made")
        x["archived"] = x["id"] in arch
    return out


def row_facts():
    got = [x for x in all_posts(with_cal=False) if not x.get("archived")]
    n = len(got)
    count = "" if not n else (WORDS["row_post"] if n == 1 else WORDS["row_posts"].format(n=n))
    return {"count": n, "title": WORDS["h1_plain"], "small": WORDS["row_small"] + (" · " + count if count else ""),
            "button": WORDS["new"], "covers": [{"url": x["cover"], "video": x["video"]} for x in got[:ROW_COVERS]],
            "page": "/single-posts"}


LOOK = r"""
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
.rowc{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px;align-items:center;background:var(--paper);padding:10px 14px 10px 10px;cursor:pointer;margin:24px 0 10px;outline:2px solid transparent;outline-offset:-2px}
.rowc:hover,.rowc:focus-visible{outline-color:var(--accent)}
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
.kit:hover,.kit:focus-visible{outline-color:var(--accent)}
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
.first{max-width:680px;margin:22px 0 0}
.first p{margin:0 0 14px;font-size:16px}
.steps{display:grid;gap:10px;margin:18px 0 22px}
.step{display:grid;grid-template-columns:32px minmax(0,1fr);gap:12px;align-items:start;padding:4px 0 10px}
.step i{font:700 15px/28px var(--sans);font-style:normal;text-align:center;border:2px solid var(--accent);color:var(--accent);box-sizing:border-box;width:32px;height:32px;border-radius:50%}
.step small{display:block}.step .new{margin-top:12px}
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
  const play = (p.video || !p.cover) ? '<span class="play" aria-hidden="true">▶</span>' : '';
  const pic = p.cover ? `<div class="pic" style="background-image:url('${esc(p.cover.replace(/'/g, '%27'))}')">${play}</div>` : `<div class="pic novid">${play}</div>`;
  const meta = niceDay(p.date) || '';
  const cal = p.cal ? `<button type="button" role="menuitem" class="cal" data-a="cal">${esc(W.put_cal)}</button>` : '';
  el.innerHTML = `${pic}
    <button class="more" type="button" aria-haspopup="menu" aria-expanded="false" aria-label="${esc(W.more)}">⋯</button>
    <div class="menu" role="menu" hidden>${cal}<button type="button" role="menuitem" data-a="rename">${esc(W.rename)}</button><button type="button" role="menuitem" data-a="arch">${esc(p.archived ? W.unarchive : W.archive)}</button></div>
    <div class="tx"><p class="kind k-${/carousel/i.test(p.what) ? 'carousel' : /stor(y|ies)/i.test(p.what) ? 'stories' : 'reel'}">${esc(p.what)}</p><div class="nm"><b>${esc(p.name)}</b><button class="pen" type="button" title="${esc(W.rename)}" aria-label="${esc(fill(W.rename_aria, {name: p.name}))}">✎</button></div>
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
function putOn(el, p){
  if (!p.cal || typeof window.putOnCalendar !== 'function') { el.querySelector('.note').textContent = W.cal_cant; return; }
  let got = null;
  const o = Object.assign({}, p.cal, {single: true, onDone: r => { got = r; if (r && r.already) say(W.cal_already); }});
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
  if (!q && !live.length && arch.length) { const m = document.createElement('p'); m.className = 'allarch'; m.textContent = W.all_arch; g.append(m); }
  $('empty').hidden = POSTS.length > 0;
  $('tools').hidden = !POSTS.length;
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
            f"<div class='step'><i>1</i><div><b>{e(OUR_WORDS['first_1'])}</b><small>{e(OUR_WORDS['first_1s'])}</small><button class='new' type='button' id='firstBtn'>{e(OUR_WORDS['first_go'])}</button></div></div>"
            f"<div class='step'><i>2</i><div><b>{e(OUR_WORDS['first_2'])}</b><small>{e(OUR_WORDS['first_2s'])}</small></div></div></div></div>"
            f"<div class='archived' id='archBox' hidden><button class='lnk' type='button' id='archBtn' aria-expanded='false' aria-controls='arch'></button>"
            f"<div class='grid archlist' id='arch' hidden></div></div>"
            f"<div class='toast' id='toast' role='status' aria-live='polite'></div></div>"
            f"{new_kit_box.script_tag()}{ideas_page.putday_tag()}"
            f"<script>const W = {home._json_for_script(words)};{PAGE_JS}</script></body></html>")


def _send(handler, obj, code=200):
    import new_kit_box
    return new_kit_box._send(handler, obj, code)


def talk_cover_bytes(kit_name, vid):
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
            return _video_cover_bytes(kit, {"id": "talk-" + vid}, ("clip", kit, str(name), 0.0, 0.0)) if isinstance(name, str) and name else None
        p = Path(talk["path"]) if talk and talk.get("path") else None
        if p is None or p.is_symlink() or not p.is_file():
            return None
        return _video_cover_bytes(kit, {"id": "talk-" + vid}, ("video", p))
    except (Exception, SystemExit):
        return None


def reel_cover_bytes(kit_name, vid):
    import arrange
    try:
        kit = arrange.kit_by_name(kit_name)
        if kit is None or not isinstance(vid, str) or not 1 <= len(vid) <= 40:
            return None
        import kit_covers
        src = kit_covers.reel_cover_source(kit, vid)
        return _video_cover_bytes(kit, {"id": "reel-" + vid}, src) if src else None
    except (Exception, SystemExit):
        return None


def handle_get(handler, path, q):
    import new_kit_box
    if path == "/talk-cover":
        k, v = q.get("kit", [""]), q.get("talk", [""])
        w = q.get("reel", [""])
        data = (reel_cover_bytes(k[0] if k else "", w[0]) if w and w[0] else talk_cover_bytes(k[0] if k else "", v[0] if v else ""))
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
        if path == "/single-archive" and set(body) == {"id", "on", "kit", "what"}:
            import kit_covers
            home_kit = arrange.kit_by_name(body["kit"]) if isinstance(body["kit"], str) else None
            if home_kit is None or not isinstance(body["on"], bool) or not kit_covers.set_away(home_kit, body["what"], body["id"], body["on"]):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            return _send(handler, {"ok": True})
        if path == "/single-archive":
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
    except (Exception, SystemExit) as ex:
        try:
            print(f"single posts: POST {path} failed: {ex.__class__.__name__}: {str(ex)[:200]}", flush=True)
        except (OSError, ValueError):
            pass
        return _send(handler, {"ok": False, "words": OUR_WORDS["didnt"]}, 500)


BRING_LOG = "brought-to-singles.json"


def _vault_pieces(v):
    out = []
    whole = [True]
    try:
        import bring_older
        import reel_page
        import reels
        if not reel_page.readable(v):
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
    except (Exception, SystemExit) as e:
        whole[0] = False
        say(f"bring-vault: the vault's reels couldn't be read ({e.__class__.__name__})")
    try:
        import talking_rec as TR
        unreadable = (TR.Unreadable, TR.Busy)
    except (Exception, SystemExit):
        TR, unreadable = None, ()
    try:
        if TR is None:
            raise LookupError("no talking reels here")
        info = TR.reel_info(v)
        for x in info.get("versions") or []:
            try:
                has = bool(TR.load(v, x["id"]).get("video"))
            except (Exception, SystemExit) as e:
                has = False
                if unreadable and isinstance(e, unreadable):
                    whole[0] = False
            if has:
                out.append(("talk", str(x["id"]), "talking", str(x.get("name") or WORDS["what_talking"])))
    except unreadable as e:
        whole[0] = False
        say(f"bring-vault: the vault's talking reels couldn't be read ({e.__class__.__name__})")
    except (Exception, SystemExit):
        pass
    try:
        import design
        for kind, k in (("carousel", design.CAROUSEL), ("stories", design.STORIES)):
            for d in design.list_designs(v, k):
                if design.untouched(v, d, k):
                    continue
                out.append(("design", str(d["id"]), kind, str(d.get("name") or WORDS["what_" + kind])))
    except (Exception, SystemExit) as e:
        whole[0] = False
        say(f"bring-vault: the vault's designs couldn't be read ({e.__class__.__name__})")
    if os.environ.get("STUDIO_BRING_VAULT_UNREAD_FOR_TESTS"):
        whole[0] = False
    return out, whole[0]


def vault_page_is_a_post(v, page, query):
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
    except (Exception, SystemExit):
        return True


BRING_LOG_PREV = "brought-to-singles.prev.json"


def _read_bring_log(log_path):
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
        _write_whole(log_path.with_name(BRING_LOG_PREV), log)
    log.update(plan=plan, planned=_now(), vault=v.name)
    log.setdefault("brought", [])
    _write_whole(log_path, log)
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
        log["done"] = _now()
    _write_whole(log_path, log)
    return {"found": len(plan), "brought": brought, "already": already, "vault": v.name, "whole": whole}


def bring_vault_if_needed():
    try:
        import vault
        v = vault.find()
        if v is None or posts.home_other():
            return False
        log = _read_bring_log(v / ".kit" / BRING_LOG)
        if log.get("done"):
            pieces, _whole = _vault_pieces(v)
            seen = set(log.get("brought") or [])
            if all(("vault:%s:%s" % (w, r)) in seen for w, r, _k, _n in pieces):
                return False
        return bring_vault()["brought"] > 0
    except (Exception, SystemExit) as e:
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
        why = vault._away_words()
        if why:
            say("STOP: " + why)
            return 1
        say("No single posts yet.")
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
