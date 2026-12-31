#!/usr/bin/env python3
"""Ideas for a shoot, what's trending right now, and the posting calendar."""
import argparse
import copy
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arrange
import this_computer

HOME = arrange.HOME
GIVEN = "ideas-given.json"
TRENDS = "trends.json"
CALENDAR = "calendar.json"
ASKED = "ideas-asked.json"
MAKING_MINUTES = 10
READY = "ideas-ready.json"
NOTIFY_MINUTES = 120
IDEAS_PAGE = "/shoot-ideas"
STALLED_HOURS = 24
RECORD = "ideas.json"
CALENDAR_PAGE = "/calendar"
POST_CAP = 65536

KINDS = {
    "photos": {"tag": "Photo reel", "short": "Reel", "group": "reel", "reel": "photos"},
    "bts": {"tag": "Behind the scenes reel", "short": "Reel · behind the scenes", "group": "reel", "reel": "bts"},
    "broll": {"tag": "B-roll reel", "short": "Reel · B-roll", "group": "reel", "reel": "broll"},
    "talk": {"tag": "Talking reel", "short": "Reel · talking", "group": "reel", "reel": None},
    "voice": {"tag": "Voiceover reel", "short": "Reel · voiceover", "group": "reel", "reel": None},
    "carousel": {"tag": "Carousel", "short": "Carousel", "group": "carousel", "reel": None},
    "stories": {"tag": "Stories", "short": "Stories", "group": "stories", "reel": None},
    "trend": {"tag": "Trend", "short": "Trend · this week", "group": "trend", "reel": "photos"},
}
KIND_WORDS = {
    "photo reel": "photos", "photos": "photos", "reel": "photos", "just photos": "photos",
    "behind the scenes reel": "bts", "behind the scenes": "bts", "bts": "bts", "bts reel": "bts",
    "b-roll reel": "broll", "b-roll": "broll", "broll": "broll", "broll reel": "broll",
    "talking reel": "talk", "talking": "talk", "talk": "talk", "talking to camera": "talk",
    "voiceover reel": "voice", "voiceover": "voice", "voice over": "voice", "voice-over": "voice", "voice-over reel": "voice",
    "voice over reel": "voice", "voice": "voice",
    "carousel": "carousel", "stories": "stories", "story": "stories",
}
KIND_NAMES = {"photos": "Photo reel", "bts": "Behind the scenes reel", "broll": "B-roll reel", "talk": "Talking to camera reel",
              "voice": "Voiceover reel", "carousel": "Carousel", "stories": "Stories", "trend": "Photo reel"}
COLORS = {"reel": "#D9603A", "carousel": "#3F6E8C", "stories": "#C26A8D", "trend": "#B8892B"}
FILM_START = "You could film this"
RECORD_START = "You could record this"
TITLE_MOST, WHY_MOST, FEEL_MOST = 90, 700, 40
PHOTOS_MOST = {"carousel": 20, "stories": 40}
REEL_PHOTOS_MOST = 40
TREND_FRESH_DAYS = 14
IDEA_FIELDS = {"kind", "feel", "title", "why", "photos", "cover", "cover2", "film", "whole", "design", "trend", "sound", "text", "clips"}
CLIP_IDEA_KINDS = ("bts", "broll", "voice")
CLIPS_MOST = 12
CLIP_LONGEST = 15.0
CLIP_SHORTEST = 1.0
TEXT_KINDS = ("bts", "broll", "talk", "voice", "stories")
MARK_KINDS = ("photos", "bts")
DESIGN_KINDS = ("carousel", "stories")
WHOLE_KINDS = ("photos", "carousel", "stories")
WHOLE_TITLES = {"photos": "The images that stood out the most to me",
                "carousel": "Your entire shoot, in one carousel",
                "stories": "Your entire shoot, saved to a highlight"}
TREND_FIELDS = {"title", "what", "sound", "how", "make", "words", "getsound", "steps", "lasts", "source", "url", "seen"}
NO_WORDS_FIELDS = {"caption", "captions", "hook", "hooks", "hashtag", "hashtags", "words_on_post", "cta"}

VIBE_RULES = (
    ("build", ("year", "recap", "month by month", "every month", "12 months")),
    ("calm", ("slow", "emotional", "soft", "quiet", "calm", "tender", "dreamy", "gentle", "moody")),
    ("beat", ("quick", "playful", "punchy", "fast", "energetic", "upbeat", "fun", "hype", "lively")),
    ("mixed", ("light", "sunny", "real", "easy", "sweet", "warm", "bouncy", "clean", "joyful", "cozy")),
)

WORDS = {
    "h_ideas": "Ideas for {short}'s shoot",
    "h_a": "Ideas for", "h_b": "{short}.",
    "trend_a": "Trending", "trend_b": "ideas.",
    "lede": "From {what}. Tap the ones you love, and I'll put them on your posting calendar.",
    "ask_h": "Want ideas for what to post from this shoot?",
    "ask_say": "Copy this into the chat. I'll look through every photo and clip in this post kit and write as many ideas as the shoot really has.",
    "ask_more": "Want more ideas? Copy this into the chat.",
    "ask_line": "Give me ideas for {short}",
    "copy": "Copy", "copied": "Copied",
    "see": "Example photos",
    "film_pic": "You film this one",
    "record_pic": "You record this one",
    "making_ideas": "Looking through your {what}…",
    "kp_ok": "\u2713 {short}'s post kit is ready",
    "kp_h_a": "Want ideas for what to", "kp_h_b": "post from this shoot?",
    "kp_say": "I'll look through all of your content and come up with ideas catered to what you shot. Copy this into the chat:",
    "kp_said": "Paste it in the chat, and your ideas show up on this page, under Reels, Carousel and Stories.",
    "unread": "Your ideas couldn't be read just now. Try again in a moment.",
    "copy_by_hand": "Press Command-C (Ctrl-C on a PC) to copy it.",
    "kp_mine_b": "I'll create the posts myself", "kp_mine_s": "Make your reels, carousels and stories right from this page.",
    "ak_eyebrow": "Ideas for this shoot",
    "ic_h": "{n} ideas", "ic_h1": "1 idea", "ic_from": "from {short}",
    "ic_sub": "{n} are on your posting calendar. Tick more to add them.", "ic_sub1": "1 is on your posting calendar. Tick more to add it.",
    "ic_sub0": "Tick the ones you love, and I'll put them on your posting calendar.",
    "ic_cal": "Open my calendar \u2192",
    "ic_all": "Show all {n} ideas", "ic_fewer": "Show fewer",
    "on_cal_short": "On your calendar \u00b7 {day}",
    "whole_tag": "The whole shoot", "pick_it": "Pick it",
    "tr_h": "Trending this week", "tr_see": "See how to make them", "tr_hide": "Hide how to make them",
    "tr_own": "{what} \u00b7 your own audio",
    "tr_none_short": "Nothing found yet this week.", "tr_copy": "Copy \u201cGive me trending ideas for {short}\u201d",
    "ak_note": "The ideas show up right here. The ones you pick go on your posting calendar.",
    "copied_paste": "Copied. Paste it into the chat to start.",
    "paste_start": "Paste it into the chat to start.",
    "making_trends": "Looking for this week's trends…",
    "on_cal": "On your calendar · {day}",
    "open_idea": "Open",
    "trend_h": "Trending right now",
    "trend_note": "Found online for the week of {week}. Tap one to add it to your calendar with your ideas. Trends change every week or two, so these are only here while they're fresh.",
    "trend_none": "Want ideas from {short} based on what's trending on Instagram this week? Copy this into the chat. They'll show up right here, separate from your other ideas.",
    "trend_mine": "Made with this shoot's photos and clips, on what was trending when you asked. Trends fade in a couple of weeks, so post the newest ones first.",
    "trend_found": "Trending on {date}",
    "trend_more": "Want new ones from what's trending this week? Copy this into the chat. The ones you have stay here.",
    "trend_line": "Give me trending ideas for {short}",
    "trend_again": "Want to look again? Copy this into the chat.",
    "t_sound": "Sound", "t_make": "What I'll do", "t_words": "Words on it", "t_get": "Get the sound",
    "t_steps_open": "You film this · how to make it", "t_steps_hide": "Hide how to make it",
    "t_seen": "Seen {date}",
    "picked_1": "1 picked", "picked_n": "{n} picked",
    "go": "Put them on my calendar",
    "when_h": "You picked {n}. When should they go out?",
    "when_say": "You'll have other shoots to share too, so I'll leave room between them.",
    "soon_b": "Post them soon", "soon_s": "All {n} over the next two weeks",
    "spread_b": "Spread them over the next {w} weeks", "spread_s": "One or two a week, with room for everything else (recommended)",
    "placing": "Putting them on your calendar…",
    "left_h": "Ideas you didn't pick",
    "left_say": "They stay saved in {short}'s post kit. Whenever you need something to post, add one to your calendar.",
    "left_add": "+ Add to my calendar",
    "added": "Added “{title}” to {day}.",
    "footage_line": "Add your behind the scenes clips and any videos from this shoot too. They become behind the scenes reels, B-roll and stories.",
    "didnt": "That didn't save. Try again in a moment.",
    "away": "{n} posts are from shoots on a drive that isn't plugged in. Plug it in to see them.",
    "away_one": "1 post is from a shoot on a drive that isn't plugged in. Plug it in to see it.",
    "cal_link": "See my posting calendar →",
    "on_cal_drafts": "They're on your calendar as drafts. Tap any one to open it.",
    "bar_look": "Looking through your {n} photos for ideas",
    "bar_look_s": "They'll open on their own page when they're ready, and show on this page.",
    "ready_n": "{n} ideas for {short} are ready", "ready_1": "1 idea for {short} is ready",
    "see_big": "See them big →", "or": "or", "to_list": "scroll down to the list",
    "see_all_big": "See all {n} ideas →", "see_one_big": "See your idea →",
    "note_go": "See your ideas →", "note_x": "Close",
    "note_small": "Press × to close this. Your ideas stay saved in {short}'s post kit.",
    "big_title": "Ideas · {short}", "big_h_b": "{short}'s shoot.", "home": "Home", "post_kits": "Your post kits",
    "big_none": "No ideas for this shoot yet.",
    "big_new": "+ Get new ideas", "big_new_h": "Get new ideas", "big_get_h": "Get ideas for this shoot",
    "big_get": "I'll look through everything in {short} and come up with reels, carousels and stories made just for this shoot.",
    "big_more": "I'll come up with new ideas that aren't the same as the ones you have.",
    "big_steps": ["Copy this line.", "Paste it into the chat.", "Your ideas show up right here on this page."],
    "more_line": "Give me more ideas for {short}",
    "see_all_shoot": "See all {short} ideas →", "see_ideas_top": "See your {n} ideas →", "see_idea_top": "See your idea →",
    "open_cal": "Open my calendar →",
}


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def now():
    return datetime.now().isoformat(timespec="seconds")


def today():
    o = os.environ.get("STUDIO_TODAY")
    return date.fromisoformat(o) if o else date.today()


def short_of(kit):
    return shown(kit)


def shown(kit):
    try:
        import kit as kit_mod
        return kit_mod.shown_name(kit)
    except (Exception, SystemExit):
        return re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", kit.name)


def _damaged(d, empty):
    if not isinstance(d, dict):
        return True
    return any(isinstance(v, list) and k in d and not isinstance(d[k], list) for k, v in empty.items())


def _parse(raw, empty):
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return None if _damaged(d, empty) else d


_SAID_DAMAGED = set()


def _read(path, empty):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return copy.deepcopy(empty)
    except OSError as e:
        raise Unreadable(path.name) from e
    d = _parse(raw, empty)
    if d is not None:
        return d
    return _recover(path, raw, empty)


def _recover(path, raw, empty):
    prev = path.with_name(path.stem + ".prev.json")
    try:
        before = prev.read_bytes()
    except FileNotFoundError:
        before = None
    except OSError as e:
        raise Unreadable(path.name) from e
    good = _parse(before, empty) if before is not None else None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    kept = None
    try:
        tmp = path.with_name(f".{path.stem}.damaged-{stamp}.{threading.get_ident()}.tmp")
        tmp.write_bytes(raw)
        for i in range(1, 100):
            name = f"{path.stem}.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json"
            if this_computer.rename_new(tmp, path.with_name(name)):
                kept = name
                break
        else:
            tmp.unlink()
    except OSError as e:
        raise Unreadable(path.name) from e
    if kept is None:
        raise Unreadable(path.name)
    try:
        if path.read_bytes() == raw:
            body = before if good is not None else json.dumps(copy.deepcopy(empty), indent=1, ensure_ascii=False).encode("utf-8")
            tmp2 = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            tmp2.write_bytes(body)
            this_computer.replace(tmp2, path)
    except OSError:
        pass
    key = (str(path), kept)
    if key not in _SAID_DAMAGED:
        _SAID_DAMAGED.add(key)
        line = (f"(The record {path.name} was damaged, so the version before it was used. The damaged file is kept beside it as {kept}.)"
                if good is not None else
                f"(The record {path.name} was damaged and there was no good version before it, so it starts again empty. The damaged file is kept beside it as {kept}.)")
        say(line)
        try:
            arrange.log("ideas: " + line)
        except Exception:
            pass
    return good if good is not None else copy.deepcopy(empty)


class Unreadable(Exception):
    pass


def _same_record(old, new):
    try:
        a = {k: v for k, v in old.items() if k != "updated"}
        b = json.loads(json.dumps({k: v for k, v in new.items() if k != "updated"}, ensure_ascii=False))
        return a == b
    except (TypeError, ValueError, AttributeError):
        return False


def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and isinstance(obj, dict):
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = None
        if isinstance(old, dict) and _same_record(old, obj):
            return
    if path.exists():
        prev = path.with_name(path.stem + ".prev.json")
        was = path.read_bytes()
        if _parse(was, {}) is not None:
            tmpp = prev.with_name(f"{prev.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            tmpp.write_bytes(was)
            this_computer.replace(tmpp, prev)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def rec_path(kit):
    return kit / ".kit" / RECORD


def lock_of(kit):
    return kit / ".kit" / "ideas.lock"


def home_lock():
    HOME.mkdir(parents=True, exist_ok=True)
    return HOME / "calendar.lock"


def load_ideas(kit):
    d = _read(rec_path(kit), {"v": 1, "ideas": [], "batches": []})
    d.setdefault("ideas", [])
    d.setdefault("batches", [])
    d["ideas"] = [x for x in d["ideas"] if isinstance(x, dict) and isinstance(x.get("id"), str)]
    return d


def save_ideas(kit, d):
    d["v"] = 1
    d["updated"] = now()
    _write(rec_path(kit), d)


def load_given():
    d = _read(HOME / GIVEN, {"given": []})
    d.setdefault("given", [])
    return d


def load_trends():
    d = _read(HOME / TRENDS, {"trends": []})
    d.setdefault("trends", [])
    return d


def load_cal():
    d = _read(HOME / CALENDAR, {"v": 1, "posts": []})
    d.setdefault("posts", [])
    d["posts"] = [x for x in d["posts"] if isinstance(x, dict) and isinstance(x.get("id"), str)]
    return d


def save_cal(d):
    d["v"] = 1
    _write(HOME / CALENDAR, d)
    try:
        _remind_soon()
    except Exception:
        pass


def _remind_soon():
    import sys as _sys
    for name in ("__main__", "posting_queue"):
        m = _sys.modules.get(name)
        if m is not None and getattr(m, "_SERVING", False) and hasattr(m, "remind_soon"):
            m.remind_soon()
            return True
    return False


def norm_title(t):
    t = unicodedata.normalize("NFKD", str(t or "")).casefold()
    t = re.sub(r"^you could (film|record) this\s*[:\-–—]?\s*", "", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def kit_rows(kit):
    return {x["n"]: x for x in arrange.sheet_rows(kit)}


def kit_by_words(words):
    import kit as kit_mod
    try:
        return kit_mod.find_kit(words)
    except SystemExit:
        return None


def footage_clips(kit):
    out = []
    import kit_points
    if kit_points.is_pointing(kit):
        return sorted(n for n in (p.get("vname") or p["name"] for p in kit_points.load(kit).values()
                                  if p["what"] == "video" and "footage" in kit_points._roles(p)) if n.lower().endswith((".mov", ".mp4", ".m4v")))
    d = kit / "Footage"
    try:
        for f in sorted(d.iterdir()):
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in (".mov", ".mp4", ".m4v"):
                out.append(f.name)
    except OSError:
        pass
    return out


def record_trouble(kit):
    import kit_points
    return (kit_points.why_unreadable(kit) or "") if kit_points.is_pointing(kit) else ""


def _clip_facts(kit):
    try:
        import reel_page
        return {arrange._nfc(v["name"]).casefold(): (v.get("facts") or {}) for v in reel_page.list_videos(kit)}
    except (Exception, SystemExit):
        return {}


def kind_of(v):
    if not isinstance(v, str):
        return None
    return KIND_WORDS.get(re.sub(r"\s+", " ", v.strip().casefold()))


def _text(v, most, what, need=True):
    if v is None or (isinstance(v, str) and not v.strip()):
        if need:
            raise ValueError(f"{what} is missing")
        return ""
    if not isinstance(v, str):
        raise ValueError(f"{what} must be words")
    v = re.sub(r"\s+", " ", v).strip()
    if len(v) > most:
        raise ValueError(f"{what} is {len(v)} letters long; keep it to {most}")
    if re.search(r"(^|\s)#\w", v):
        raise ValueError(f"{what} has a hashtag in it; ideas never carry hashtags, captions or hooks")
    return v


def check_idea(x, rows, given_titles, seen_titles):
    if not isinstance(x, dict):
        raise ValueError("each idea is a {...} with kind, feel, title, why and photos")
    nowords = set(k.casefold() for k in x) & NO_WORDS_FIELDS
    if nowords:
        raise ValueError(f"\"{sorted(nowords)[0]}\": no captions, hooks or hashtags are ever written")
    extra = set(x) - IDEA_FIELDS
    if extra:
        raise ValueError(f"unknown field \"{sorted(extra)[0]}\" (an idea has: {', '.join(sorted(IDEA_FIELDS))})")
    kind = kind_of(x.get("kind"))
    if kind is None:
        raise ValueError("kind must be one of: Photo reel, Carousel, Stories, Behind the scenes reel, B-roll reel, Talking reel, Voiceover reel")
    film = bool(x.get("film")) or kind in ("talk", "voice")
    title = _text(x.get("title"), TITLE_MOST, "title")
    start = RECORD_START if kind == "voice" else FILM_START
    title = re.sub(r"^you could (film|record) this\s*[:\-–—]?\s*", "", title, flags=re.I) if kind == "voice" and title.casefold().startswith(FILM_START.casefold()) else title
    if film and not title.casefold().startswith(start.casefold()):
        title = f"{start}: {title[0].lower() + title[1:] if title[:1].isupper() and not title[:2].isupper() else title}"
        if len(title) > TITLE_MOST:
            raise ValueError(f"title is too long once \"{start}: \" is put in front; keep it to {TITLE_MOST - len(start) - 2} letters")
    why = _text(x.get("why"), WHY_MOST, "why")
    if len(why) < 30:
        raise ValueError("why is too short: say in a couple of lines what's in the photos and why it'll land")
    feel = _text(x.get("feel"), FEEL_MOST, "feel", need=kind in ("photos", "bts", "carousel"))
    ph, marks = _photos_and_marks(x.get("photos"), kind)
    if len(set(ph)) != len(ph):
        raise ValueError("a photo is in photos twice")
    bad = [n for n in ph if n not in rows]
    if bad:
        raise ValueError(f"there's no photo numbered {bad[0]} on this shoot's sheet (it has {len(rows)})")
    most = PHOTOS_MOST.get(kind, REEL_PHOTOS_MOST)
    if kind == "carousel" and isinstance(x.get("design"), list) and x["design"]:
        most = PHOTOS_MOST["stories"]
    if len(ph) > most:
        raise ValueError(f"{len(ph)} photos; a {KINDS[kind]['tag'].lower()} takes {most} at the most")
    cover = x.get("cover")
    cover2 = x.get("cover2")
    for c, nm in ((cover, "cover"), (cover2, "cover2")):
        if c is not None and (type(c) is not int or c not in rows):
            raise ValueError(f"{nm} must be one photo's number on the sheet")
    if cover is None and not film:
        cover = ph[0]
    if x.get("whole") and kind in WHOLE_TITLES:
        title = WHOLE_TITLES[kind]
    key = norm_title(title)
    if key in given_titles and not (x.get("whole") and kind in WHOLE_TITLES):
        raise ValueError(f"\"{title}\" was already given to this photographer ({given_titles[key]}). Never the same idea twice: write a different one")
    if key in seen_titles:
        raise ValueError(f"\"{title}\" is in this file twice")
    seen_titles.add(key)
    whole = bool(x.get("whole"))
    if whole and kind not in WHOLE_KINDS:
        raise ValueError("whole (the whole shoot, told in full) is for a Photo reel, a Carousel or Stories")
    design = None
    if x.get("design") is not None:
        if kind not in DESIGN_KINDS:
            raise ValueError("design (the layouts) is for a Carousel or Stories")
        design = check_design(kind, x["design"], rows, ph)
    out = {"kind": kind, "feel": feel, "title": title, "why": why, "photos": ph, "cover": None if film else cover,
           "cover2": cover2 if not film else None, "film": film, "whole": whole}
    for key, most in (("trend", 60), ("sound", 200)):
        if x.get(key) is not None:
            out[key] = _text(x.get(key), most, key)
    if x.get("text") is not None:
        if kind == "carousel":
            raise ValueError("no text on screen for a carousel (words go on reels, never on carousels)")
        if kind not in TEXT_KINDS and not out.get("trend"):
            raise ValueError("text on screen on a Photo reel only when it is made on a trend (give its \"trend\")")
        tx = x["text"]
        if not isinstance(tx, list) or not 1 <= len(tx) <= 12:
            raise ValueError("text: a list of 1 to 12 lines, each {\"text\", \"on\": a photo number, \"to\"} or {\"text\", \"clip\": a clip number, \"to_clip\"}")
        lines = []
        for j, w in enumerate(tx, 1):
            if not isinstance(w, dict):
                raise ValueError(f"text line {j}: {{\"text\", \"on\", \"to\"}}")
            t = _text(w.get("text"), 80, f"text line {j}")
            if w.get("clip") is not None and (w.get("on") is not None or w.get("to") is not None):
                raise ValueError(f"text line {j}: a line sits on clips (\"clip\", \"to_clip\") or on photos (\"on\", \"to\"), not both")
            if w.get("clip") is None and w.get("to_clip") is not None:
                raise ValueError(f"text line {j}: \"to_clip\" needs \"clip\", the first clip the line sits on")
            if w.get("clip") is not None:
                n_cl = len(x["clips"]) if isinstance(x.get("clips"), list) else 0
                ca, cb = w.get("clip"), w.get("to_clip", w.get("clip"))
                if type(ca) is not int or type(cb) is not int or not 1 <= ca <= cb <= n_cl:
                    raise ValueError(f"text line {j}: \"clip\" (and \"to_clip\") are this idea's clips, 1 for its first, in order")
                lines.append({"text": t, "ca": ca - 1, "cb": cb - 1})
                continue
            a = w.get("on")
            b = w.get("to", a)
            if type(a) is not int or type(b) is not int or a not in ph or b not in ph or ph.index(b) < ph.index(a):
                raise ValueError(f"text line {j}: \"on\" (and \"to\") are photos of this idea, in its order")
            lines.append({"text": t, "a": ph.index(a), "b": ph.index(b)})
        out["text"] = lines
    if x.get("clips") is not None:
        if kind not in CLIP_IDEA_KINDS:
            raise ValueError("clips are for a behind the scenes reel, a B-roll reel or a voiceover reel")
        cl = x["clips"]
        if not isinstance(cl, list) or not 1 <= len(cl) <= CLIPS_MOST:
            raise ValueError(f"clips: a list of 1 to {CLIPS_MOST}, each {{\"video\", \"start\", \"end\"}}")
        got = []
        for j, c in enumerate(cl, 1):
            if not isinstance(c, dict) or set(c) - {"video", "start", "end"} or not isinstance(c.get("video"), str) or not c["video"].strip():
                raise ValueError(f"clip {j}: {{\"video\": its file name, \"start\", \"end\"}}")
            try:
                a, b = float(c.get("start", 0)), float(c.get("end"))
            except (TypeError, ValueError):
                raise ValueError(f"clip {j}: start and end are seconds")
            if isinstance(c.get("start", 0), bool) or isinstance(c.get("end"), bool) or not (math.isfinite(a) and math.isfinite(b)):
                raise ValueError(f"clip {j}: start and end are seconds")
            if a < 0 or b <= a or b - a > CLIP_LONGEST:
                raise ValueError(f"clip {j}: end after start, and at most {CLIP_LONGEST:g} seconds of it")
            if b - a < CLIP_SHORTEST - 0.005:
                raise ValueError(f"clip {j}: at least {CLIP_SHORTEST:g} second of it (the whole moment, about 3 to 6 seconds)")
            one = {"video": c["video"].strip(), "start": round(a, 2), "end": round(b, 2)}
            if any(o["video"].casefold() == one["video"].casefold() and o["start"] == one["start"] and o["end"] == one["end"] for o in got):
                raise ValueError(f"clip {j} is the same seconds of the same video as an earlier clip of this idea")
            got.append(one)
        out["clips"] = got
    if any(marks):
        out["marks"] = ",".join(f"{n}{m}" for n, m in zip(ph, marks))
    if design:
        out["design"] = design
    return out


def _photos_and_marks(ph, kind):
    plain = "photos is a list of the photos' numbers on the kit's sheet, like [2, 12, 17]"
    if kind in MARK_KINDS:
        plain += ", with the reel's marks: [\"12+\", 13, \"14-\", ...]"
    if not isinstance(ph, list) or not ph:
        raise ValueError(plain)
    nums, marks = [], []
    for p in ph:
        if type(p) is int:
            n, m = p, ""
        elif isinstance(p, str) and re.fullmatch(r"\s*\d{1,5}\s*[+-]?\s*", p):
            g = re.fullmatch(r"\s*(\d{1,5})\s*([+-]?)\s*", p)
            n, m = int(g.group(1)), g.group(2)
        else:
            raise ValueError(f"\"{p}\" in photos isn't a photo's number; " + plain)
        nums.append(n)
        marks.append(m)
    if any(marks) and kind not in MARK_KINDS:
        raise ValueError(f"+ and - (Longer, Quicker) are for a Photo reel's photos; a {KINDS[kind]['tag'].lower()} takes plain numbers")
    for i in range(len(marks) - 2):
        if marks[i] and marks[i] == marks[i + 1] == marks[i + 2]:
            raise ValueError(f"three {'Longers' if marks[i] == '+' else 'Quickers'} in a row (photos {nums[i]}, {nums[i + 1]}, {nums[i + 2]}); "
                             "the reel skill's way is never three in a row, so the reel breathes")
    return nums, marks


OUR_CAROUSEL_LAYOUTS = ("full", "cs-4")
NOT_OUR_CAROUSEL_LAYOUTS = ("cs-2t", "cs-three")
NOT_OUR_STORIES_LAYOUTS = ("sg-2", "sg-3", "sg-full", "sg-peek")
CAROUSEL_EXAMPLE = '[{"layout": "full", "photos": [12]}, {"layout": "tp-layered", "photos": [3, 40, 7, 9]}, {"layout": "cs-border", "photos": [55]}]'
CAROUSEL_MAY = ('A carousel you lay out uses the designer\'s own templates: full slides, a photo with a border, a wide photo '
                'across two slides (never a person at the seam), a Four or a mosaic for close moments, wide photos stacked (the strongest '
                'in the middle), mixed to suit the shoot\'s feeling. Never two people squeezed side by side ("cs-2t" and "cs-three" are refused). '
                'Check every slide with proof.')
STORIES_MAY = ('Stories you lay out never put photos in strips on one story: "sg-2", "sg-3", "sg-full" and "sg-peek" are refused. '
               'Use a full story, a border, a grid of four or more, a mosaic, a mood board or a collage.')
STORIES_EXAMPLE = '[{"layout": "full", "photos": [12]}, {"layout": "sg-4", "photos": [3, 40, 7, 9]}, {"layout": "sg-border1", "photos": [55]}]'


def our_carousel_layouts(kind, parts):
    if kind == "stories" and isinstance(parts, list):
        for j, p_ in enumerate(parts, 1):
            lid = str((p_ or {}).get("layout") or "") if isinstance(p_, dict) else ""
            if lid.casefold() in NOT_OUR_STORIES_LAYOUTS:
                return (f"part {j}: \"{lid}\" puts photos in strips side by side on one story, which looks squeezed. Use a full "
                        "story, a border, a grid of four or more, a mosaic, a mood board or a collage")
        return None
    if kind != "carousel" or not isinstance(parts, list):
        return None
    for j, p_ in enumerate(parts, 1):
        lid = str((p_ or {}).get("layout") or "") if isinstance(p_, dict) else ""
        if lid.casefold() in NOT_OUR_CAROUSEL_LAYOUTS:
            return (f"part {j}: \"{lid}\" squeezes photos side by side, which crops people. Use another of the designer's "
                    "templates (a full slide, a border, a Four, a stack, a wide photo across two slides)")
    return None


def check_design(kind, parts, rows, photos):
    why = our_carousel_layouts(kind, parts)
    if why:
        raise ValueError(f"design: {why}")
    try:
        design_state(kind, parts, rows)
    except ValueError as e:
        raise ValueError(f"design: {e}")
    lays, _ = _layouts_of(kind)
    by = {}
    for t in lays:
        by[t["id"].casefold()] = t["id"]
        by.setdefault(t["name"].casefold(), t["id"])
    used = [n for p_ in parts for n in p_["photos"]]
    extra = [n for n in used if n not in photos]
    if extra:
        raise ValueError(f"design: photo {extra[0]} is in the design but not in photos (the design is made of the idea's photos, every one once)")
    missing = [n for n in photos if n not in used]
    if missing:
        raise ValueError(f"design: photo {missing[0]} is in photos but not in the design (the design is made of the idea's photos, every one once)")
    return [{"layout": by[str(p_["layout"]).casefold()], "photos": list(p_["photos"])} for p_ in parts]


def idea_order(idea, rows):
    want = [n for n in (idea.get("photos") or []) if type(n) is int]
    marks = {}
    if isinstance(idea.get("marks"), str):
        for p in re.split(r"[,\s]+", idea["marks"].strip()):
            g = re.fullmatch(r"(\d{1,5})([+-]?)", p)
            if g:
                marks[int(g.group(1))] = g.group(2)
    nums = [n for n in want if n in rows]
    gone = [n for n in want if n not in rows]
    return nums, ",".join(f"{n}{marks.get(n, '')}" for n in nums), gone


def check_file(kit, data):
    if isinstance(data, list):
        data = {"ideas": data}
    if not isinstance(data, dict) or not isinstance(data.get("ideas"), list) or not data["ideas"]:
        return None, "the file is {\"ideas\": [ {...}, {...} ]}, with at least one idea"
    if set(data) - {"ideas"}:
        return None, f"unknown field \"{sorted(set(data) - {'ideas'})[0]}\" at the top of the file"
    rows = kit_rows(kit)
    if not rows:
        return None, "this shoot's photos aren't numbered yet: run kit.py sheet first"
    given = {}
    for g in load_given()["given"]:
        if isinstance(g, dict) and g.get("title"):
            given.setdefault(norm_title(g["title"]), f"{g.get('shoot') or g.get('kit') or 'another shoot'}, {str(g.get('at') or '')[:10]}")
    for x in load_ideas(kit)["ideas"]:
        if x.get("title"):
            given.setdefault(norm_title(x["title"]), f"{shown(kit)}, {str(x.get('at') or '')[:10]}")
    clips = footage_clips(kit)
    trouble = record_trouble(kit)
    vfacts = None
    seen, out = set(), []
    for i, x in enumerate(data["ideas"], 1):
        try:
            y = check_idea(x, rows, given, seen)
        except ValueError as e:
            return None, f"idea {i}: {e}"
        if trouble and (y.get("clips") or (y["kind"] in ("bts", "broll") and not y["film"])):
            return None, f"idea {i}: {trouble.rstrip('.')}"
        if y.get("clips"):
            names = {arrange._nfc(c).casefold(): c for c in clips}
            bad = [c["video"] for c in y["clips"] if arrange._nfc(c["video"]).casefold() not in names]
            if bad:
                return None, f"idea {i}: there's no clip called \"{bad[0]}\" in this post kit's Footage folder"
            for c in y["clips"]:
                c["video"] = names[arrange._nfc(c["video"]).casefold()]
            if vfacts is None:
                vfacts = _clip_facts(kit)
            for j, c in enumerate(y["clips"], 1):
                f = vfacts.get(arrange._nfc(c["video"]).casefold())
                if not f:
                    continue
                if f.get("refused"):
                    return None, f"idea {i}: clip {j}: {c['video']} can't be used ({f['refused']})"
                length = float(f.get("length") or 0)
                if length > 0 and c["end"] > length + 0.02:
                    if c["start"] >= length - 0.02 or c["end"] > length + 0.5:
                        return None, (f"idea {i}: clip {j}: {c['video']} is {length:.1f} seconds long, and this is {c['start']:g} to {c['end']:g}."
                                      " Give seconds that are in the video")
                    c["end"] = round(length, 2)
                if c["end"] - c["start"] < CLIP_SHORTEST - 0.005 and not (c["start"] <= 0.02 and length < CLIP_SHORTEST):
                    return None, f"idea {i}: clip {j}: at least {CLIP_SHORTEST:g} second of it"
        if y["kind"] in ("bts", "broll") and not y["film"] and not clips:
            return None, (f"idea {i}: this shoot has no clips, so a {KINDS[y['kind']]['tag'].lower()} can't be made from them."
                          " Make it a \"You could film this\" idea (\"film\": true), or another kind")
        out.append(y)
    return out, None


def card_photos(x):
    if x.get("film") or x.get("kind") == "trend":
        return []
    c = x.get("cover") if x.get("cover") is not None else ((x.get("photos") or [None])[0])
    out = [c] if isinstance(c, int) else []
    if isinstance(x.get("cover2"), int):
        out.append(x["cover2"])
    return out


def card_clash(kit, ideas):
    try:
        before = [x for x in load_ideas(kit)["ideas"] if not x.get("removed")]
    except Unreadable:
        before = []
    seen, batch = {}, {}
    for x in before:
        for n in card_photos(x):
            seen.setdefault(n, x.get("title") or x.get("id"))
    cards = [n for x in ideas for n in card_photos(x)]
    every = set(kit_rows(kit))
    free = sorted(every - set(seen) - set(cards))
    for i, x in enumerate(ideas, 1):
        for n in card_photos(x):
            if (n in batch and len(cards) <= len(every)) or (n in seen and n not in batch and free):
                own = [m for m in x.get("photos") or [] if m in free] or free
                return (f"idea {i} (\"{x['title']}\") would show photo {n} on its card, the same as \"{batch.get(n) or seen[n]}\". Every card on"
                        f" a shoot's ideas page shows a different photo: give it a \"cover\", another strong photo from its own"
                        f" photos (it can still open on {n})" + (f"; not on a card yet: {', '.join(str(m) for m in own[:6])}" if own else ""))
            batch[n] = x["title"]
    return None


def save_from_file(kit, path):
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
        data = json.loads(raw)
    except (OSError, ValueError) as e:
        return 1, f"STOP: couldn't read {Path(path).name} as JSON ({e.__class__.__name__}). Nothing was saved."
    ideas, why = check_file(kit, data)
    if ideas is None:
        return 1, f"STOP: {why}. Nothing was saved."
    why = card_clash(kit, ideas)
    if why:
        return 1, f"STOP: {why}. Nothing was saved."
    in_kit = False
    asked_at = (load_asked().get("ideas") or {}).get(kit.name) or {}
    notify = min(_age_minutes(asked_at.get("at")), _age_minutes(asked_at.get("started"))) <= NOTIFY_MINUTES
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            have = {norm_title(x["title"]) for x in rec["ideas"] if x.get("title")}
            twice = [x["title"] for x in ideas if norm_title(x["title"]) in have and not x.get("whole")]
            if twice:
                return 1, f"STOP: \"{twice[0]}\" is already in {shown(kit)}'s ideas. Nothing was saved."
            n = max([int(b.get("n") or 0) for b in rec["batches"]] or [0]) + 1
            top = max([int(x["id"][1:]) for x in rec["ideas"] if re.fullmatch(r"i\d+", x["id"])] or [0])
            at = now()
            ideas.sort(key=lambda x: (0, WHOLE_KINDS.index(x["kind"])) if x.get("whole") and x["kind"] in WHOLE_KINDS else (1, 0))
            for k, x in enumerate(ideas, 1):
                x.update(id=f"i{top + k}", picked=False, at=at, batch=n)
                rec["ideas"].append(x)
            rec["batches"].append({"n": n, "at": at, "count": len(ideas)})
            save_ideas(kit, rec)
            in_kit = True
        for x in ideas:
            if x.get("kind") in ("carousel", "stories") and isinstance(x.get("design"), list) and x["design"]:
                try:
                    card_slides(kit, x, make=True)
                except (Exception, SystemExit):
                    pass
        if notify:
            set_ready(kit, n, at)
        trends_done(kit, any(x.get("trend") for x in ideas))
        with arrange.locked(home_lock()):
            g = load_given()
            for x in ideas:
                g["given"].append({"title": x["title"], "kind": x["kind"], "kit": kit.name, "shoot": shown(kit), "at": at})
            _write(HOME / GIVEN, g)
    except (Unreadable, arrange.Busy, OSError) as e:
        what = f"{e} couldn't be read just now" if isinstance(e, Unreadable) else \
            "the ideas were being saved by something else" if isinstance(e, arrange.Busy) else f"a file couldn't be written ({e.__class__.__name__})"
        if in_kit:
            return 1, (f"STOP: the ideas were saved in {shown(kit)}'s post kit, but {what}, so the list of ideas given before"
                       " wasn't brought up to date. Nothing else was changed; this kit's own ideas still count as given.")
        return 1, f"STOP: {what}. Nothing was saved; try again in a moment."
    kinds = {}
    for x in ideas:
        kinds[KINDS[x["kind"]]["tag"]] = kinds.get(KINDS[x["kind"]]["tag"], 0) + 1
    try:
        every = load_ideas(kit)["ideas"]
    except Unreadable:
        every = []
    have = {x["kind"] for x in every if x.get("whole")}
    missing = [KINDS[k]["tag"] for k in WHOLE_KINDS if k not in have]
    warn = ("\nWARNING: the whole shoot, told in full, is missing as: " + ", ".join(missing)
            + " (every shoot always has the full story as a Photo reel, a Carousel and Stories, marked \"whole\": true,"
              " besides the detail ideas). Add them with another save.") if missing else ""
    trending = all(x.get("trend") for x in ideas)
    if trending:
        warn = ""
    allk = {x["kind"] for x in every}
    film = [w for w, ks in (("B-roll or voiceover (their clips, their voice over them)", ("broll", "voice", "bts")),
                            ("talking to camera (them on video)", ("talk",))) if not allk & set(ks)]
    if film and not trending:
        warn += ("\nWARNING: no " + " and no ".join(film) + " idea yet. Every shoot's ideas carry both film groups; with no clips"
                 " in the kit, one still comes, said honestly (\"Did you get any behind the scenes? Add your clips and this becomes...\").")
    def opener(x):
        d = x.get("design")
        if x["kind"] in ("carousel", "stories") and isinstance(d, list) and d and d[0].get("photos"):
            return d[0]["photos"][0]
        return x.get("cover") or (x.get("photos") or [None])[0]
    seen, same = {}, []
    for x in ideas:
        o = opener(x)
        if o is not None and not x.get("film"):
            if o in seen:
                same.append(f"\"{seen[o]}\" and \"{x['title']}\" both open on photo {o}")
            else:
                seen[o] = x["title"]
    if same:
        warn += ("\nWARNING: two ideas open on the same photo (" + "; ".join(same) + "). Give each its own opener (a reel's"
                 " \"cover\", the first photo of a carousel's or stories' design), the whole-shoot reel, carousel and stories most of all.")
    st = [x for x in every if x["kind"] == "stories" and not x.get("whole")]
    if len(st) > 1 and all("poll" in str(x.get("why", "")).lower() for x in st):
        warn += ("\nWARNING: every stories idea is a poll. Vary them: a few photos then them talking about them, \"this gallery has"
                 " been delivered\", the client's reaction (only a real screenshot they have), a gentle booking ask, this or that,"
                 " a question box, a countdown to the full post, how a shot was made, their favorite photo and why.")
    return 0, (f"SAVED: {len(ideas)} idea{'s' if len(ideas) != 1 else ''} for {shown(kit)} ("
               + ", ".join(f"{v} {k.lower()}{'s' if v != 1 and not k.endswith('s') else ''}" for k, v in kinds.items())
               + "). The post kit page shows them within a few seconds. The version before is kept beside them." + warn)


def check_trends(data):
    if isinstance(data, list):
        data = {"trends": data}
    if not isinstance(data, dict) or not isinstance(data.get("trends"), list) or not data["trends"]:
        return None, "the file is {\"trends\": [ {...} ]}"
    out, seen = [], set()
    t0 = today()
    for i, x in enumerate(data["trends"], 1):
        try:
            if not isinstance(x, dict):
                raise ValueError("each trend is a {...}")
            extra = set(x) - TREND_FIELDS
            if extra:
                raise ValueError(f"unknown field \"{sorted(extra)[0]}\" (no example photos on a trend)")
            t = {}
            t["title"] = _text(x.get("title"), TITLE_MOST, "title")
            t["what"] = _text(x.get("what"), 40, "what", need=False) or "Trend"
            t["sound"] = _text(x.get("sound"), 200, "sound")
            t["how"] = _text(x.get("how"), 400, "how")
            t["make"] = _text(x.get("make"), 500, "make (what I'll do)")
            t["words"] = _text(x.get("words"), 300, "words", need=False)
            t["getsound"] = _text(x.get("getsound"), 300, "getsound", need=False)
            st = x.get("steps") or []
            if not isinstance(st, list) or len(st) > 6 or not all(isinstance(s, str) and s.strip() for s in st):
                raise ValueError("steps is a short list of lines (only when they film something)")
            t["steps"] = [_text(s, 240, "a step") for s in st]
            t["lasts"] = _text(x.get("lasts"), 80, "lasts (how long it lasts)")
            t["source"] = _text(x.get("source"), 80, "source")
            url = x.get("url")
            if not isinstance(url, str) or not re.fullmatch(r"https://[^\s<>\"']{4,300}", url):
                raise ValueError("url is the https:// address it was seen at")
            t["url"] = url
            try:
                seen_d = date.fromisoformat(str(x.get("seen")))
            except ValueError:
                raise ValueError("seen is the day it was seen, YYYY-MM-DD")
            if seen_d > t0:
                raise ValueError("seen is in the future")
            if (t0 - seen_d).days > TREND_FRESH_DAYS:
                raise ValueError(f"seen {seen_d.isoformat()} is more than two weeks ago: only trends from the last week or two")
            t["seen"] = seen_d.isoformat()
            tid = "t-" + re.sub(r"[^a-z0-9]+", "-", norm_title(t["title"]))[:32].strip("-")
            if tid in seen:
                raise ValueError("this trend is in the file twice")
            seen.add(tid)
            t["id"] = tid
            out.append(t)
        except ValueError as e:
            return None, f"trend {i}: {e}"
    return out, None


def fresh_trends():
    try:
        d = load_trends()
    except Unreadable:
        return []
    t0 = today()
    out = []
    for t in d["trends"]:
        try:
            if isinstance(t, dict) and (t0 - date.fromisoformat(t.get("seen"))).days <= TREND_FRESH_DAYS:
                out.append(t)
        except (TypeError, ValueError):
            continue
    return out


def vibe_for(idea):
    words = " ".join(str(idea.get(k) or "") for k in ("feel",)).casefold()
    tr = idea.get("trend") if isinstance(idea.get("trend"), dict) else {}
    if idea.get("kind") == "trend":
        allw = (str(tr.get("title") or "") + " " + str(tr.get("how") or "")).casefold()
        if any(w in allw for w in VIBE_RULES[0][1]):
            return "build"
        return "beat"
    for vibe, ws in VIBE_RULES:
        if any(w in words for w in ws):
            return vibe
    return "mixed"


def song_hint(idea):
    tr = idea.get("trend") if isinstance(idea.get("trend"), dict) else {}
    if tr.get("getsound"):
        return tr["getsound"]
    if idea.get("kind") == "trend":
        return tr.get("sound") or "Any upbeat song works for this one."
    feel = str(idea.get("feel") or "").strip().rstrip(".")
    return f"Look for something {feel.lower()}." if feel else "Look for something that fits the feeling of the shoot."


def needs_video(idea):
    tr = idea.get("trend") if isinstance(idea.get("trend"), dict) else {}
    return bool(idea.get("film") or tr.get("steps"))


def group_of(idea):
    return KINDS.get(idea.get("kind"), KINDS["photos"])["group"]


def reel_kind_of(idea):
    if idea.get("kind") == "trend":
        return "bts" if needs_video(idea) else "photos"
    return KINDS.get(idea.get("kind"), {}).get("reel")


def load_asked():
    try:
        d = _read(HOME / ASKED, {})
    except Unreadable:
        d = {}
    for k in ("drafts", "ideas", "trends"):
        d.setdefault(k, {})
    return d


def _age_minutes(at):
    try:
        return (datetime.now() - datetime.fromisoformat(at)).total_seconds() / 60.0
    except (TypeError, ValueError):
        return 10 ** 9


def note_asked(what, kit=None):
    with arrange.locked(home_lock()):
        d = load_asked()
        if what == "drafts" and kit is not None:
            ids = []
            for c in load_cal()["posts"]:
                kd = kit_dir_of(c)
                if kd is None or kd.name != kit.name:
                    continue
                idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == c.get("idea")), None)
                if idea is not None and not (isinstance(idea.get("draft"), dict) and idea["draft"]):
                    ids.append(c["id"])
            d["drafts"][kit.name] = {"at": now(), "ids": ids}
        elif what == "ideas" and kit is not None:
            d["ideas"][kit.name] = {"at": now(), "before": len([x for x in load_ideas(kit)["ideas"] if x.get("kind") != "trend"])}
        elif what == "trends":
            d["trends"] = {"at": now(), "before": str(load_trends().get("at") or "")}
            if kit is not None:
                d["trends"]["kit"] = kit.name
        else:
            return False
        _write(HOME / ASKED, d)
    return True


def trends_done(kit, trending=False):
    try:
        with arrange.locked(home_lock()):
            d = load_asked()
            e = d.get("trends")
            if not isinstance(e, dict) or not e:
                return
            began = _age_minutes(e.get("started")) < 10 ** 9 and _started_since_copy(e)
            if not e.get("kit"):
                e = {}
            elif kit is not None and e["kit"] == kit.name:
                e = {} if trending or began else e
            elif began and not e.get("looked"):
                e = {k: v for k, v in e.items() if k != "started"}
            if e != d["trends"]:
                d["trends"] = e
                _write(HOME / ASKED, d)
    except (Exception, SystemExit):
        return


def _started_since_copy(e):
    return _age_minutes(e.get("started")) <= _age_minutes(e.get("at"))


def copy_state(e, still_waiting):
    if not still_waiting or not isinstance(e, dict):
        return ""
    if _age_minutes(e.get("started")) <= MAKING_MINUTES:
        return "making"
    if _age_minutes(e.get("at")) <= MAKING_MINUTES and not _started_since_copy(e):
        return "copied"
    return ""


def note_started(what, kit=None, only_after_copy=False):
    try:
        with arrange.locked(home_lock()):
            d = load_asked()
            if what == "trends":
                e = d.get("trends") if isinstance(d.get("trends"), dict) else {}
            elif kit is not None and what in ("ideas", "drafts"):
                e = d[what].get(kit.name) if isinstance(d[what].get(kit.name), dict) else {}
            else:
                return False
            waiting = bool(e) and _age_minutes(e.get("at")) <= MAKING_MINUTES and not _started_since_copy(e)
            if only_after_copy and not waiting:
                return False
            fresh = bool(e) and (waiting or _age_minutes(e.get("started")) <= MAKING_MINUTES)
            if not fresh:
                if what == "drafts":
                    e = {"at": now(), "ids": [c["id"] for x, c in drafts_needed(kit)]}
                elif what == "ideas":
                    e = {"at": now(), "before": len([x for x in load_ideas(kit)["ideas"] if x.get("kind") != "trend"])}
                else:
                    e = {"at": now(), "before": str(load_trends().get("at") or "")}
            e = dict(e, started=now())
            if what == "trends":
                e.pop("looked", None)
                d["trends"] = e
            else:
                d[what][kit.name] = e
                tr = d.get("trends")
                if what == "ideas" and isinstance(tr, dict) and tr and not tr.get("looked") and _age_minutes(tr.get("started")) <= MAKING_MINUTES:
                    tr["kit"], tr["looked"] = kit.name, True
            _write(HOME / ASKED, d)
        return True
    except (Exception, SystemExit):
        return False


def load_ready():
    try:
        d = _read(HOME / READY, {})
    except Unreadable:
        d = {}
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, dict)} if isinstance(d, dict) else {}


def set_ready(kit, n, at):
    try:
        with arrange.locked(home_lock()):
            d = load_ready()
            d[kit.name] = {"n": n, "at": at}
            _write(HOME / READY, d)
        arrange.start_previews(kit)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the ready note couldn't be written ({e.__class__.__name__})")


def mark_seen(kit):
    with arrange.locked(home_lock()):
        d = load_ready()
        if d.pop(kit.name, None) is not None:
            _write(HOME / READY, d)


def ready_of(kit, rec=None, ready=None):
    r = (load_ready() if ready is None else ready).get(kit.name)
    if not r:
        return None
    try:
        rec = rec if rec is not None else load_ideas(kit)
    except Unreadable:
        return None
    xs = [x for x in rec["ideas"] if x.get("batch") == r.get("n") and x.get("kind") != "trend"]
    if not xs:
        return None
    covers = []
    for x in xs:
        c = x.get("cover") or ((x.get("photos") or [None])[0] if not x.get("film") else None)
        if isinstance(c, int) and c not in covers:
            covers.append(c)
    return {"n": r.get("n"), "count": len(xs), "covers": covers[:6], "at": r.get("at")}


def ready_all():
    out = []
    for name in sorted(load_ready()):
        k = arrange.kit_by_name(name)
        r = ready_of(k) if k is not None else None
        if r:
            q = quote(k.name)
            out.append({"kit": k.name, "short": shown(k), "count": r["count"],
                        "photos": [f"/kit-photo?kit={q}&n={c}&size=s" for c in r["covers"][:4]],
                        "go": f"{IDEAS_PAGE}?kit={q}"})
    return out


def look_sample(kit, n=10):
    try:
        rows = [x["n"] for x in arrange.sheet_rows(kit)]
    except (Exception, SystemExit):
        return []
    if len(rows) <= n:
        return rows
    return [rows[round(i * (len(rows) - 1) / (n - 1))] for i in range(n)]


def drafts_making(posts, asked=None):
    asked = asked if asked is not None else load_asked()
    making, lines = {}, []
    for kit_name, a in (asked.get("drafts") or {}).items():
        age = min(_age_minutes(a.get("at")), _age_minutes(a.get("started")))
        ids = [i for i in a.get("ids") or [] if isinstance(i, str)]
        mine = [p for p in posts if p["id"] in ids]
        if not mine or age > STALLED_HOURS * 60:
            continue
        done = len([p for p in mine if p["stage"] != "idea"])
        if done >= len(mine):
            continue
        shoot = mine[0].get("shoot") or kit_name
        st = copy_state(a, True)
        if st == "copied":
            lines.append({"kit": kit_name, "shoot": shoot, "state": "copied", "done": done, "total": len(mine)})
        elif st == "making":
            for p in mine:
                if p["stage"] == "idea":
                    making[p["id"]] = True
            lines.append({"kit": kit_name, "shoot": shoot, "state": "making", "done": done, "total": len(mine)})
        else:
            lines.append({"kit": kit_name, "shoot": shoot, "state": "stalled", "done": done, "total": len(mine)})
    return making, lines


def holidays(y):
    def nth(month, weekday, n):
        d = date(y, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    out = {date(y, 1, 1): "New Year's Day", date(y, 2, 14): "Valentine's Day", nth(5, 6, 2): "Mother's Day",
           nth(6, 6, 3): "Father's Day", date(y, 7, 4): "Fourth of July", date(y, 10, 31): "Halloween",
           nth(11, 3, 4): "Thanksgiving", date(y, 12, 24): "Christmas Eve", date(y, 12, 25): "Christmas",
           date(y, 12, 31): "New Year's Eve"}
    return out


def holiday_map(first, last):
    out = {}
    for y in range(first.year, last.year + 1):
        for d, n in holidays(y).items():
            if first <= d <= last:
                out[d.isoformat()] = n
    return out


def _sound_piece(x):
    if not (isinstance(x, dict) and isinstance(x.get("id"), str) and x["id"] and isinstance(x.get("status"), str)
            and isinstance(x.get("slot", 0), (int, float))):
        return False
    try:
        if x.get("date"):
            date.fromisoformat(x["date"])
        if x.get("posted_at"):
            date.fromisoformat(x["posted_at"][:10])
    except (TypeError, ValueError):
        return False
    return True


def queue_posts():
    try:
        import posting_queue as pq
        p = pq.load()
        p["pieces"] = [x for x in p["pieces"] if _sound_piece(x)]
        pq.schedule(p)
    except (Exception, SystemExit):
        return []
    out = []
    for x in p.get("pieces", []):
        if not isinstance(x, dict):
            continue
        st = x.get("status")
        day = x.get("date") if st == "green" else (x.get("posted_at") or "")[:10] if st == "posted" else ""
        if not day or not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
            continue
        name = f"{x.get('shoot_name') or ''} {x.get('kind') or ''}".strip() + (f" · {x['reel_name']}" if x.get("reel_name") else "")
        out.append({"qid": x["id"], "kit": x.get("kit") or "", "version": _reel_version(x), "role": _role(x),
                    "date": day, "title": name, "kind": x.get("kind"), "status": st,
                    "thumb": ("/" + x["thumb"]) if isinstance(x.get("thumb"), str) and x["thumb"] else None,
                    "shoot_name": x.get("shoot_name") or "", "posted_at": x.get("posted_at") if isinstance(x.get("posted_at"), str) else None,
                    "remind_on": bool(x.get("remind_on")), "remind_time": x.get("remind_time") if isinstance(x.get("remind_time"), str) else None,
                    "cover": isinstance(x.get("cover"), str) and bool(x.get("cover"))})
    return out


def loose_pieces():
    try:
        import posting_queue as pq
        p = pq.load()
        p["pieces"] = [x for x in p["pieces"] if _sound_piece(x)]
        pq.schedule(p)
    except (Exception, SystemExit):
        return []
    out = []
    for x in p.get("pieces", []):
        if not isinstance(x, dict):
            continue
        st = x.get("status")
        if st in ("red", "yellow") or (st == "green" and not x.get("date")):
            name = f"{x.get('shoot_name') or ''} {x.get('kind') or ''}".strip() + (f" · {x['reel_name']}" if x.get("reel_name") else "")
            role = _role(x)
            out.append({"id": x["id"], "title": name, "stage": {"red": "idea", "yellow": "draft"}.get(st, "ready"),
                        "kit": Path(str(x.get("kit") or "")).name, "reel": _reel_version(x) if role == "reel" else None,
                        "what": "carousel" if role == "carousel" else None,
                        "thumb": ("/" + x["thumb"]) if isinstance(x.get("thumb"), str) and x["thumb"] else None})
    return out


def _role(x):
    try:
        import posting_queue as pq
        return pq.kit_role(x)
    except (Exception, SystemExit):
        return ""


def _reel_version(x):
    try:
        import posting_queue as pq
        return pq.reel_version(x) if pq.kit_role(x) == "reel" else None
    except (Exception, SystemExit):
        return None


def kit_dir_of(post):
    k = post.get("kit")
    if not isinstance(k, str) or not k:
        return None
    return arrange.kit_by_name(re.split(r"[\\/]", k.rstrip("\\/"))[-1])


def shoots_away():
    try:
        import posts as posts_mod
        h = posts_mod.home()
        return bool(h) and not (h / posts_mod.CONTENT_NAME).is_dir()
    except (Exception, SystemExit):
        return False


def away_words(n):
    return WORDS["away_one"] if n == 1 else WORDS["away"].format(n=n)


def away_count():
    try:
        return sum(1 for c in load_cal()["posts"] if c.get("kit") and kit_dir_of(c) is None) if shoots_away() else 0
    except (Exception, SystemExit):
        return 0


def _reels_of(kit, cache):
    if kit.name not in cache:
        try:
            import reel_page
            rec = reel_page.load(kit)
            out = {}
            for r in reel_page.reels_for_kit(kit):
                view = reel_page.as_reel(rec, r["id"]) if isinstance(rec, dict) else {}
                saved = (view.get("saved") or {}) if isinstance(view.get("saved"), dict) else {}
                sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else {}
                clips = any(isinstance(v, list) and v for v in sel.values()) or (bool(reel_page.moments_of(view)) and not isinstance(sel.get(reel_page.style_of(saved)), list))
                out[r["id"]] = dict(r, song=bool(saved.get("song")), clips=clips)
            cache[kit.name] = out
        except (Exception, SystemExit):
            cache[kit.name] = {}
    return cache[kit.name]


def design_saved(kit, did, stories=False):
    d = kit / ".kit" / ("story-designs" if stories else "designs") / "sets"
    try:
        for f in d.iterdir():
            if f.name.startswith(did + "-") and f.suffix == ".json":
                try:
                    if json.loads(f.read_text(encoding="utf-8")).get("state") == "done":
                        return True
                except (OSError, ValueError):
                    continue
    except OSError:
        pass
    return False


def carousel_design(kit, at=None):
    try:
        import kit as kit_mod
        rec = kit_mod.load_rec(kit)
        if at is None:
            return kit_mod.carousel_shown(kit, rec).get("design")
        at = str(at) if len(str(at)) > 10 else str(at) + "T23:59:59"
        sets = [x for x in (rec.get("laid_out") or []) if isinstance(x, dict) and isinstance(x.get("design"), str)
                and isinstance(x.get("saved"), str) and x["saved"] <= at]
        return max(sets, key=lambda x: x["saved"])["design"] if sets else None
    except (Exception, SystemExit):
        return None


def plain_slides(kit):
    try:
        import kit as kit_mod
        got = kit_mod.carousel_shown(kit)
        return bool(got["files"]) and got["kind"] == "listing"
    except (Exception, SystemExit):
        return False


def design_there(kit, did, stories=False):
    return (kit / ".kit" / ("story-designs" if stories else "designs") / f"{did}.json").is_file()


def _first_photo(kit, r):
    n = (r.get("order") or [{}])[0].get("n")
    return _thumb(kit, n) if n else None


def _reel_clip(kit, r, cache):
    if r.get("order") and r.get("kind") != "broll":
        return None
    try:
        import kit_covers
        key = ("clips", kit.name)
        if key not in cache:
            cache[key] = kit_covers.clips_of(kit)
        got = cache[key].get(r["id"])
        return (kit_covers.clip_src(kit, r["id"], cache[key]), got[1]) if got else None
    except (Exception, SystemExit):
        return None


def stage_of(kit, idea, posted=False, cache=None):
    cache = {} if cache is None else cache
    if posted:
        return "posted", "Posted"
    dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
    g = group_of(idea)
    if dr.get("reel"):
        r = _reels_of(kit, cache).get(dr["reel"])
        if r is None:
            return "idea", _unmade(idea)
        if r.get("made"):
            return "ready", "Ready"
        if needs_video(idea) and not new_clip_since(kit, dr.get("at")):
            return "draft", "Draft · add your video"
        if idea.get("kind") in CLIP_KINDS and not r.get("clips"):
            return "draft", "Draft · add your video"
        if not r.get("song"):
            return "draft", "Draft · add your song"
        return "draft", "Draft"
    if dr.get("design") or dr.get("stories"):
        stories = bool(dr.get("stories"))
        did = dr.get("stories") or dr.get("design")
        if not design_there(kit, did, stories):
            return "idea", _unmade(idea)
        if design_saved(kit, did, stories):
            return "ready", "Ready"
        return "draft", "Draft"
    if dr.get("talk"):
        t = _talk_reel(kit, dr["talk"]) if isinstance(dr["talk"], str) else None
        if t is None:
            return "idea", _unmade(idea)
        if t["made"]:
            return "ready", "Ready"
        if not t["video"]:
            return "draft", "Draft · add your voice" if idea.get("kind") == "voice" else "Draft · add your video"
        return "draft", "Draft"
    return "idea", _unmade(idea)


def _unmade(idea):
    if idea.get("kind") == "voice" and idea.get("film"):
        return "Draft · add your voice"
    return "Draft · add your video" if needs_video(idea) or idea.get("kind") in CLIP_KINDS else "Draft"


def new_clip_since(kit, when):
    try:
        t = datetime.fromisoformat(str(when)).timestamp() if when else 0
    except ValueError:
        t = 0
    import kit_points
    if kit_points.is_pointing(kit):
        for v in kit_points.videos(kit):
            try:
                if v["name"].lower().endswith((".mov", ".mp4", ".m4v")) and datetime.fromisoformat(v["added"]).timestamp() > t:
                    return True
            except ValueError:
                continue
        return False
    d = kit / "Footage"
    try:
        for f in d.iterdir():
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in (".mov", ".mp4", ".m4v"):
                st = f.stat()
                if max(st.st_mtime, getattr(st, "st_birthtime", 0)) > t:
                    return True
    except OSError:
        pass
    return False


def _talk_reel(kit, vid):
    try:
        import talking_rec
        if vid not in {v["id"] for v in talking_rec.reel_info(kit)["versions"]}:
            return None
        t = talking_rec.load(kit, reel=vid)
        made = [m for m in (t.get("made") if isinstance(t.get("made"), list) else [])
                if isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"]]
        return {"video": bool(t.get("video")), "made": bool(made)}
    except (Exception, SystemExit):
        return None


def _talk_thumb(kit, vid):
    t = _talk_reel(kit, vid)
    if not t or not t["video"]:
        return None
    return f"/talk-cover?kit={quote(kit.name)}&talk={quote(str(vid))}"


def _thumb(kit, n, size="s"):
    return f"/kit-photo?kit={quote(kit.name)}&n={int(n)}&size={size}"


def week_start(d):
    return d - timedelta(days=(d.weekday() + 1) % 7)


def month_view(t0=None, month=None):
    t0 = t0 or today()

    def grid(y, m):
        one = date(y, m, 1)
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        last_day = nxt - timedelta(days=1)
        return week_start(one), week_start(last_day) + timedelta(days=6), nxt, last_day
    if month:
        y, m = month
        first, end, _n, _l = grid(y, m)
    else:
        first, end, nxt, last_day = grid(t0.year, t0.month)
        last_saturday = last_day - timedelta(days=(last_day.weekday() - 5) % 7)
        if t0 >= last_saturday - timedelta(days=6):
            y, m = nxt.year, nxt.month
            first = week_start(t0)
            end = grid(y, m)[1]
        else:
            y, m = t0.year, t0.month
    return first, ((end - first).days + 1) // 7, f"{y:04d}-{m:02d}"


_SINGLE_KIND = {"photos": "photos", "bts": "bts", "broll": "broll", "talking": "talk", "carousel": "carousel", "stories": "stories"}


def _single_piece(c, kit):
    try:
        import single_ideas
        import single_posts
        x = single_ideas._find(single_ideas.load(kit), c.get("sidea"))
        made = x.get("made") if isinstance(x, dict) and isinstance(x.get("made"), dict) else None
        if not made or not isinstance(made.get("post"), str):
            return None, None
        post = next((y for y in single_posts.load_posts(kit)["posts"] if y["id"] == made["post"]), None)
        if post is None:
            return None, None
        home = single_posts._home_kit(kit, post)
        if home is None:
            return None, None
        ref = lambda v: isinstance(v, str) and bool(v)
        if post["kind"] in single_posts.REEL_KINDS and ref(post.get("reel")):
            return home, {"reel": post["reel"]}
        if post["kind"] == "talking" and ref(post.get("talk")):
            return home, {"talk": post["talk"]}
        if post["kind"] in ("carousel", "stories") and ref(post.get("design")):
            return home, {"design": post["design"], "piece": "stories" if post["kind"] == "stories" else "design"}
    except (Exception, SystemExit):
        pass
    return None, None


def _single_idea_post(c, kit, qs=None, cache=None, pq=None, p=None):
    try:
        import single_ideas
        d = single_ideas.load(kit)
        x = single_ideas._find(d, c["sidea"])
        if x is None or x.get("removed"):
            return None
        _, rows, _ = single_ideas._vault()
        k = _SINGLE_KIND.get(x.get("kind"), "photos")
        thumb = None if k == "talk" else next((u for u in (single_ideas._pic(i, rows) for i in x.get("photos") or []) if u), None)
        made = isinstance(x.get("made"), dict) and x["made"]
        posted = bool(c.get("posted_at"))
        stage, words = ("posted", "Posted") if posted else (("draft", "Draft") if made else ("idea", "Draft"))
        out = {"id": c["id"], "kit": kit.name, "shoot": "Single post", "idea": c["sidea"], "date": c["date"],
               "title": x["title"], "kind": k, "group": KINDS[k]["group"], "short": KINDS[k]["short"],
               "feel": x.get("feel") or "", "film": k == "talk", "thumb": thumb, "stage": stage, "words": words,
               "queue": None, "reel": None, "design": None, "talk": None, "posted_at": c.get("posted_at"),
               "remind_on": bool(c.get("remind_on")), "remind_time": c.get("remind_time") or None,
               "open": f"/single-idea-open?id={quote(c['sidea'])}"}
    except (Exception, SystemExit):
        return None
    try:
        home, piece = _single_piece(c, kit) if made else (None, None)
        if piece:
            pp = _piece_post(dict({k2: v for k2, v in c.items() if k2 not in ("reel", "design", "piece", "talk")}, **piece), home,
                             qs if qs is not None else [], cache if cache is not None else {}, pq, p if p is not None else {"pieces": []})
            if pp is not None:
                for k2 in ("stage", "words", "queue", "reel", "design", "piece", "talk", "posted_at", "remind_on", "remind_time", "_via", "_qany"):
                    out[k2] = pp.get(k2)
                out["kit"] = home.name
                out["thumb"] = pp.get("thumb") or out["thumb"]
                if pp.get("group") == "stories":
                    out["group"] = "stories"
    except (Exception, SystemExit):
        pass
    return out


def calendar_state(first=None, weeks=None, month=None):
    t0 = today()
    view_month = None
    if first is None and weeks is None:
        first, weeks, view_month = month_view(t0, month)
    weeks = weeks or 6
    first = week_start(first or t0)
    last = first + timedelta(days=weeks * 7 - 1)
    cal = load_cal()
    qs = queue_posts()
    cache, ideas_of, posts = {}, {}, []
    linked = set()
    linked_any = set()
    try:
        import posting_queue as _pq
        _p = _pq.load()
    except (Exception, SystemExit):
        _pq, _p = None, {"pieces": []}

    def who(name):
        try:
            import home
            return home.who(name)
        except (Exception, SystemExit):
            return name
    out_of_reach = 0
    for c in cal["posts"]:
        kit = kit_dir_of(c)
        if kit is None:
            out_of_reach += 1
            continue
        if c.get("sidea"):
            post = _single_idea_post(c, kit, qs, cache, _pq, _p)
            if post is not None:
                if post.get("queue"):
                    linked.add(post["queue"])
                if post.get("_qany"):
                    linked_any.add(post["_qany"])
                post.pop("_qany", None)
                post["who"] = who(post["shoot"])
                posts.append(post)
            continue
        if not c.get("idea"):
            post = _piece_post(c, kit, qs, cache, _pq, _p)
            if post is None:
                continue
            if post.get("queue"):
                linked.add(post["queue"])
            if post.get("_qany"):
                linked_any.add(post.pop("_qany"))
            post["who"] = who(post["shoot"])
            posts.append(post)
            continue
        if kit.name not in ideas_of:
            try:
                ideas_of[kit.name] = {x["id"]: x for x in load_ideas(kit)["ideas"]}
            except Unreadable:
                ideas_of[kit.name] = {}
        idea = ideas_of[kit.name].get(c.get("idea"))
        if idea is None:
            continue
        dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
        q = None
        if dr.get("reel"):
            q = next((y for y in qs if y["role"] == "reel" and y["version"] == dr["reel"]
                      and Path(str(y["kit"])).name == kit.name), None)
            if _pq is not None:
                xa = _pq.kit_piece(_p, kit, "reel", version=dr["reel"])
                if xa is not None:
                    linked_any.add(xa["id"])
        if q is not None:
            linked.add(q["qid"])
        posted = bool(c.get("posted_at")) or (q is not None and q["status"] == "posted")
        stage, words = stage_of(kit, idea, posted, cache)
        g = group_of(idea)
        is_trend = idea.get("kind") == "trend"
        thumb = None if idea.get("film") and not is_trend else (_thumb(kit, idea["cover"]) if idea.get("cover") else
                                                                  _thumb(kit, idea["photos"][0]) if idea.get("photos") else None)
        if q is not None and q.get("thumb") and q.get("cover") and q["status"] == "green":
            thumb = q["thumb"]
        posts.append({"id": c["id"], "kit": kit.name, "shoot": shown(kit), "idea": idea["id"], "date": c["date"],
                      "title": idea["title"], "kind": idea["kind"], "group": g, "short": KINDS[idea["kind"]]["short"],
                      "feel": idea.get("feel") or "", "film": bool(idea.get("film")) and not is_trend, "thumb": thumb,
                      "stage": stage, "words": words, "queue": q["qid"] if q else None,
                      "reel": dr.get("reel") or None, "design": dr.get("design") or dr.get("stories") or None,
                      "talk": dr.get("talk") if isinstance(dr.get("talk"), str) else None,
                      "posted_at": c.get("posted_at") or (q.get("posted_at") if q else None),
                      **_remind_of(c, q),
                      "who": who(shown(kit)),
                      "open": f"/idea-open?kit={quote(kit.name)}&idea={quote(idea['id'])}"})
    for q in qs:
        if q["qid"] in linked:
            continue
        g = "carousel" if q["kind"] == "carousel" else "reel"
        kname = Path(str(q["kit"])).name
        posts.append({"id": "q:" + q["qid"], "kit": kname, "shoot": q.get("shoot_name") or "", "idea": None, "date": q["date"],
                      "title": q["title"], "kind": q["kind"], "group": g, "short": "Reel" if g == "reel" else ("Carousel" if q["kind"] == "carousel" else "Single post"),
                      "feel": "", "film": False, "thumb": q["thumb"], "stage": "posted" if q["status"] == "posted" else "ready",
                      "words": "Posted" if q["status"] == "posted" else "Ready", "queue": q["qid"],
                      "reel": q.get("version"), "design": None, "posted_at": q.get("posted_at"),
                      "qrole": q.get("role"),
                      "remind_on": q.get("remind_on", False), "remind_time": q.get("remind_time"),
                      "who": who(q.get("shoot_name") or ""),
                      "open": f"/idea-open?kit={quote(kname)}&post={quote('q:' + q['qid'])}" if kname else "/calendar?view=grid"})
    posts.sort(key=lambda x: (x["date"], x["id"]))
    soon = [x for x in posts if x["idea"] and x["stage"] in ("idea", "draft")
            and 0 <= (date.fromisoformat(x["date"]) - t0).days <= 3]
    nudge = None
    if soon:
        x = soon[0]
        d = (date.fromisoformat(x["date"]) - t0).days
        when = "today" if d == 0 else "tomorrow" if d == 1 else this_computer.strftime(date.fromisoformat(x["date"]), "%A")
        if x["stage"] == "draft":
            tail = {"Draft · add your song": "Your draft is ready for its song.",
                    "Draft · add your video": "Your draft is waiting for your video.",
                    "Draft · add your voice": "Your draft is waiting for your voice.",
                    "Draft": "Your draft is ready to finish."}.get(x["words"], "Your draft is ready.")
        else:
            tail = "Want to make it now?"
        nudge = {"text": f"{x['title']} goes out {when}. {tail}", "title": x["title"], "rest": f"goes out {when}. {tail}",
                 "open": x["open"], "id": x["id"]}
    waiting = waiting_ideas(cal)
    handle, feed = _feed()
    making, making_lines = drafts_making(posts)
    for p in posts:
        p["making"] = bool(making.get(p["id"]))
        p["kindword"] = {"reel": "reel", "trend": "reel", "carousel": "carousel", "stories": "stories"}.get(p["group"], "post")
        if p["kind"] == "single":
            p["kindword"] = "single post"
        green_q = bool(p.get("queue")) and any(q["qid"] == p["queue"] and q["status"] == "green" for q in qs)
        mine = str(p["id"]).startswith("q:")
        p["cpiece"] = p["queue"] if (green_q or mine) else "cal:" + p["id"]
        p["rpiece"] = p["queue"] if mine else (p.pop("_via", None) or "cal:" + p["id"])
    iso = t0.isoformat()
    def question(p):
        k = arrange.kit_by_name(p["kit"]) if p["kit"] else None
        try:
            import single_posts
            single = k is not None and single_posts.is_standing_kit(k)
        except (Exception, SystemExit):
            single = False
        name = (p.get("reel") and _single_name(k, "reel", p["reel"])) or p["title"].rsplit(" · ", 1)[-1]
        return f"Did you post your “{name}”?" if single else f"Did you post {p['who']} {p['kindword']}?"
    ask = [{"id": p["id"], "q": question(p), "when": p["date"], "thumb": p["thumb"] if not p["film"] else None}
           for p in posts if p["date"] < iso and p["stage"] != "posted"]
    ask.sort(key=lambda a: a["when"], reverse=True)
    up = [p for p in posts if p["date"] >= iso and p["stage"] != "posted" and p["group"] != "stories"]
    grid_posted = _grid_posted_ids(posts)
    fd = _feed_full()
    loose = [x for x in loose_pieces() if x["id"] not in linked_any and x["id"] not in linked]
    away = away_words(out_of_reach) if out_of_reach and shoots_away() else None
    try:
        trouble = _pq.queue_trouble() if _pq is not None else __import__("posting_queue").queue_trouble()
    except (Exception, SystemExit):
        trouble = ""
    if trouble:
        away = f"{away} {trouble}" if away else trouble
    return {"today": iso, "away": away, "first": first.isoformat(), "days": weeks * 7, "month": view_month,
            "holidays": holiday_map(first, last), "posts": posts, "nudge": nudge, "colors": COLORS,
            "waiting": waiting, "handle": handle, "feed": feed, "making": making_lines,
            "ask": ask, "often": often_state(), "next": up[0]["id"] if up else None, "grid_posted": grid_posted,
            "feed_all": fd["pics"], "read_at": fd["read_at"], "profile": fd["profile"], "feed_mark": fd["mark"], "loose": loose,
            "notes": grid_notes(), "remind_cfg": _remind_cfg(),
            "stamp": _cal_stamp(posts) + ("-away" if away else "") + "-" + str(len(waiting)) + "-" + json.dumps(making_lines, sort_keys=True) + "-" + str(len(loose)) + "-"
                     + hashlib.sha1(json.dumps([[p["id"], p.get("thumb"), p.get("remind_on"), p.get("remind_time")] for p in posts]
                                               + [fd["mark"], handle, grid_posted, often_state()["per_week"], grid_notes()],
                                               sort_keys=True, default=str).encode("utf-8")).hexdigest()[:10]}


def _piece_post(c, kit, qs, cache, pq, p):
    name = shown(kit)
    qa = None
    if c.get("reel"):
        r = _reels_of(kit, cache).get(c["reel"])
        if r is None:
            return None
        title = r.get("name") or "Reel"
        if c.get("how") == "day":
            title = _single_name(kit, "reel", c["reel"]) or title
        if pq is not None:
            qa = pq.kit_piece(p, kit, "reel", version=c["reel"])
        q = next((y for y in qs if y["role"] == "reel" and y["version"] == c["reel"] and Path(str(y["kit"])).name == kit.name), None)
        posted = bool(c.get("posted_at")) or (q is not None and q["status"] == "posted")
        clip = _reel_clip(kit, r, cache)
        stage = "posted" if posted else "ready" if r.get("made") else "draft" if r.get("order") or (clip and clip[1]) else "idea"
        words = {"posted": "Posted", "ready": "Ready", "idea": "Draft"}.get(stage) or ("Draft" if r.get("song") else "Draft · add your song")
        thumb = (q["thumb"] if q and q.get("thumb") else None) or (clip[0] if clip else None) or _first_photo(kit, r)
        g, kind, short = "reel", "photos", "Reel"
    elif c.get("design") and c.get("piece") in ("design", "stories"):
        stories = c["piece"] == "stories"
        q = None
        posted = bool(c.get("posted_at"))
        there = design_there(kit, c["design"], stories)
        if not there:
            return None
        saved = design_saved(kit, c["design"], stories)
        stage = "posted" if posted else "ready" if saved else "draft"
        words = {"posted": "Posted", "ready": "Ready", "draft": "Draft"}[stage]
        title = _single_name(kit, "design", c["design"]) or _design_name(kit, c["design"], stories) or ("Stories" if stories else "Carousel")
        thumb = _design_thumb(kit, c["design"], stories)
        g, kind, short = ("stories", "stories", "Stories") if stories else ("carousel", "carousel", "Carousel")
    elif c.get("talk"):
        q = None
        t = _talk_reel(kit, c["talk"])
        if t is None:
            return None
        posted = bool(c.get("posted_at"))
        stage = "posted" if posted else "ready" if t["made"] else "draft"
        words = {"posted": "Posted", "ready": "Ready"}.get(stage) or ("Draft" if t["video"] else "Draft · add your video")
        title = _single_name(kit, "talk", c["talk"]) or _talk_name(kit, c["talk"]) or "Talking reel"
        thumb = _talk_thumb(kit, c["talk"])
        g, kind, short = "reel", "talk", "Reel · talking"
    elif c.get("piece") == "carousel":
        try:
            import kit as kit_mod
            rec = kit_mod.load_rec(kit)
            files = kit_mod.carousel_shown(kit, rec if isinstance(rec, dict) else {})["files"]
        except (Exception, SystemExit):
            files = []
        if pq is not None:
            qa = pq.kit_piece(p, kit, "carousel")
        q = next((y for y in qs if y["role"] == "carousel" and Path(str(y["kit"])).name == kit.name), None)
        posted = bool(c.get("posted_at")) or (q is not None and q["status"] == "posted")
        stage = "posted" if posted else "ready" if files else "idea"
        words = {"posted": "Posted", "ready": "Ready", "idea": "Draft"}[stage]
        title = "Carousel"
        thumb = (q["thumb"] if q and q.get("thumb") else None) or (
            f"/content/{quote(kit.name)}/Carousel/{quote(files[0].name)}" if files else None)
        g, kind, short = "carousel", "carousel", "Carousel"
    else:
        return None
    if not (q is not None and q.get("cover") and q["status"] == "green"):
        cov = _cover_n(kit, c, cache)
        thumb = _thumb(kit, cov) if cov else thumb
    return {"id": c["id"], "kit": kit.name, "shoot": name, "idea": None, "date": c["date"], "title": title, "kind": kind,
            "group": g, "short": short, "feel": "", "film": False, "thumb": thumb, "stage": stage, "words": words,
            "queue": q["qid"] if q else None, "reel": c.get("reel"), "design": c.get("design"), "piece": c.get("piece"),
            "talk": c.get("talk"),
            "posted_at": c.get("posted_at") or (q.get("posted_at") if q else None),
            **_remind_of(c, q),
            "_qany": qa["id"] if qa is not None else None,
            "nocover": not _has_photos(kit, cache),
            "open": f"/idea-open?kit={quote(kit.name)}&post={quote(c['id'])}"}


def _remind_of(c, q):
    if q is not None and q["status"] == "green" and (q["remind_on"] or not c.get("remind_on")):
        return {"remind_on": bool(q["remind_on"]), "remind_time": q["remind_time"] or None, "_via": q["qid"]}
    return {"remind_on": bool(c.get("remind_on")), "remind_time": c.get("remind_time") or None, "_via": None}


def _has_photos(kit, cache):
    k = ("photos", kit.name)
    if k not in cache:
        try:
            cache[k] = set(kit_rows(kit))
        except (Exception, SystemExit):
            cache[k] = set()
    return cache[k]


def _cover_n(kit, c, cache):
    n = c.get("cover")
    return n if isinstance(n, int) and not isinstance(n, bool) and n in _has_photos(kit, cache) else None


def _design_thumb(kit, did, stories=False):
    pv = kit / ".kit" / ("story-designs" if stories else "designs") / f"{did}.preview.jpg"
    try:
        at = int(pv.stat().st_mtime)
    except OSError:
        return None
    return f"/design-preview?kit={quote(kit.name)}&design={quote(did)}" + ("&kind=stories" if stories else "") + f"&v={at}"


def _remind_cfg():
    try:
        import posting_queue as pq
        r = pq.load().get("remind")
    except (Exception, SystemExit):
        r = None
    r = r if isinstance(r, dict) else {}
    return {k: r[k] for k in ("calendar", "time") if isinstance(r.get(k), str)}


def _design_name(kit, did, stories=False):
    try:
        d = json.loads((kit / ".kit" / ("story-designs" if stories else "designs") / f"{did}.json").read_text(encoding="utf-8"))
        n = d.get("name") if isinstance(d, dict) else None
        return re.sub(r"\s*\(earlier draft\)$", "", n).strip() or None if isinstance(n, str) else None
    except (OSError, ValueError):
        return None


def _talk_name(kit, vid):
    try:
        import talking_rec
        return next((v.get("name") for v in talking_rec.reel_info(kit)["versions"] if v["id"] == vid), None)
    except (Exception, SystemExit):
        return None


def _single_name(kit, what, ref):
    try:
        import single_posts
        p = single_posts.post_of_piece(kit, f"{what}:{ref}")
        return (p or {}).get("name") or None
    except (Exception, SystemExit):
        return None


def _grid_posted_ids(posts):
    try:
        import posting_queue as pq
        f = pq.load_feed()
        since = f.get("read_at") if isinstance(f.get("read_at"), str) and f.get("read_at") else None
        days = pq.POSTED_DAYS
    except (Exception, SystemExit):
        since, days = None, 30
    floor = (today() - timedelta(days=days)).isoformat()
    out = []
    for p in posts:
        if p["stage"] != "posted" or p["group"] == "stories":
            continue
        at = p.get("posted_at") if isinstance(p.get("posted_at"), str) and p.get("posted_at") else None
        if at is None:
            at = p["date"] + "T12:00:00"
        if (at > since) if since else (at[:10] >= floor):
            out.append(p["id"])
    return out


def _feed_full():
    try:
        import posting_queue as pq
        f = pq.load_feed()
        pics = [f"/feed/{x['id']}.jpg" for x in f.get("posts", []) if isinstance(x, dict) and not x.get("pinned")
                and (pq.FEED_THUMBS / f"{x.get('id')}.jpg").exists()]
        at = f.get("read_at") if isinstance(f.get("read_at"), str) else None
        when = this_computer.strftime(date.fromisoformat(at[:10]), "%b %-d") if at else None
        prof = f.get("profile") if isinstance(f.get("profile"), str) else None
        prof = ("/" + prof) if prof and prof.startswith("feed/") and (pq.HOME / prof).is_file() else None
        mark = hashlib.sha1(json.dumps([at, pics[:12], prof]).encode("utf-8")).hexdigest()[:10]
        return {"pics": pics[:12], "read_at": when, "profile": prof, "mark": mark}
    except (Exception, SystemExit):
        return {"pics": [], "read_at": None, "profile": None, "mark": ""}


def _feed():
    try:
        import posting_queue as pq
        f = pq.load_feed()
        pics = [f"/feed/{x['id']}.jpg" for x in f.get("posts", []) if isinstance(x, dict) and (pq.FEED_THUMBS / f"{x.get('id')}.jpg").exists()]
        return (f.get("handle") or None), pics[:3]
    except (Exception, SystemExit):
        return None, []


def waiting_ideas(cal=None):
    import posts as posts_mod
    cal = cal or load_cal()
    on = {(Path(str(c.get("kit") or "")).name, c.get("idea")) for c in cal["posts"]}
    out = []
    try:
        content = posts_mod.home() / posts_mod.CONTENT_NAME
        kits = sorted((d for d in content.iterdir() if d.is_dir() and (d / ".kit" / RECORD).is_file()), key=lambda d: d.name, reverse=True)
    except (OSError, TypeError, AttributeError):
        return out
    for kit in kits:
        try:
            rec = load_ideas(kit)
        except Unreadable:
            continue
        for x in rec["ideas"]:
            if x.get("kind") == "trend" or (kit.name, x["id"]) in on:
                continue
            thumb = None if x.get("film") else _thumb(kit, x.get("cover") or (x.get("photos") or [None])[0]) if (x.get("cover") or x.get("photos")) else None
            out.append({"kit": kit.name, "shoot": shown(kit), "id": x["id"], "title": x["title"], "short": KINDS.get(x["kind"], KINDS["photos"])["short"],
                        "group": group_of(x), "film": bool(x.get("film")), "thumb": thumb, "picked": bool(x.get("picked")),
                        "kindname": KIND_NAMES.get(x["kind"], "Photo reel")})
    out.sort(key=lambda y: not y["picked"])
    return out


def _cal_stamp(posts):
    return hashlib.sha1(json.dumps([(p["id"], p["date"], p["stage"], p["words"]) for p in posts]).encode("utf-8")).hexdigest()[:16]


def is_trending(idea):
    if not idea.get("trend") or idea.get("kind") == "trend":
        return False
    try:
        return (today() - date.fromisoformat(str(idea.get("at") or "")[:10])).days <= TREND_FRESH_DAYS
    except ValueError:
        return False


def _newest(idea):
    return (str(idea.get("at") or "")[:10], idea.get("batch") if isinstance(idea.get("batch"), int) else 0)


def weeks_for(n):
    return max(2, min(5, math.ceil(max(1, n) / 1.5)))


def _rank(idea):
    k = idea.get("kind")
    base = {"photos": 2, "stories": 1, "carousel": 3, "bts": 4, "broll": 6, "talk": 6}.get(k, 5)
    if k == "photos" and len(idea.get("photos") or []) >= 10:
        base = 0
    if idea.get("film"):
        base = 7
    return base


def _is_slow(idea):
    return vibe_for(idea) == "calm" and not idea.get("film")


def _is_booking(idea):
    t = (str(idea.get("title")) + " " + str(idea.get("why"))).casefold()
    return any(w in t for w in ("booking", "book a", "book her", "book their", "in one session", "one session"))


QUIET_DAYS = ("Christmas Eve", "Christmas", "New Year's Day")


def plan_days(ideas, trends, how, taken, t0=None, gap=None):
    t0 = t0 or today()
    used = set(taken)
    out = {}
    hol = {}
    for y in (t0.year, t0.year + 1):
        hol.update({d.isoformat(): n for d, n in holidays(y).items()})

    def free(d, keep_from=None):
        n = 0
        while (d.isoformat() in used or hol.get(d.isoformat()) in QUIET_DAYS) and n < 60:
            d += timedelta(days=1)
            n += 1
        return d
    for i, t in enumerate(trends):
        d = free(t0 + timedelta(days=1 + i * 2))
        used.add(d.isoformat())
        out[t["id"]] = d
    order = sorted((x for x in ideas if is_trending(x)), key=_newest, reverse=True) + sorted((x for x in ideas if not is_trending(x)), key=_rank)
    n = len(order)
    if not n:
        return out
    span = 14 if how == "soon" else weeks_for(n) * 7
    if how != "soon" and gap:
        span = max(1, n) * gap
    step = span / max(1, n)
    start = t0 + timedelta(days=2 + len(trends) * 2 if trends else 2)
    xmas = date(t0.year, 12, 25)
    week_before = xmas - timedelta(days=4)
    new_year = date(t0.year + 1, 1, 2)
    end = start + timedelta(days=span)
    for i, x in enumerate(order):
        d = start + timedelta(days=round(i * step))
        if how != "soon" and not is_trending(x):
            if _is_slow(x) and start <= week_before <= end + timedelta(days=7):
                d = week_before
            elif _is_booking(x) and start <= new_year <= end + timedelta(days=7):
                d = new_year
        d = free(d)
        used.add(d.isoformat())
        out[x["id"]] = d
    return out


def taken_days():
    days = set()
    try:
        for c in load_cal()["posts"]:
            if isinstance(c.get("date"), str):
                days.add(c["date"])
    except Unreadable:
        pass
    for q in queue_posts():
        days.add(q["date"])
    return days


def place(kit, how, dry=False, only=None):
    if how not in ("soon", "spread"):
        raise ValueError("how is soon or spread")
    with arrange.locked(home_lock()):
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            cal = load_cal()
            on = {c.get("idea") for c in cal["posts"] if kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name}
            want = [x for x in rec["ideas"] if (x.get("picked") if only is None else x["id"] in only) and x["id"] not in on]
            trends = [x for x in want if x.get("kind") == "trend"]
            others = [x for x in want if x.get("kind") != "trend"]
            gap = gap_days() if often_state()["per_week"] else None
            taken = taken_days()
            kd = kit_day(kit, taken, consume=not dry) if others else None
            if kd is not None:
                first = sorted(others, key=lambda x: (is_trending(x), _rank(x)))[0]
                days = plan_days([x for x in others if x is not first], trends, how, taken | {kd.isoformat()}, gap=gap)
                days[first["id"]] = kd
            else:
                days = plan_days(others, trends, how, taken, gap=gap)
            placed = []
            for x in trends + sorted(others, key=lambda y: days[y["id"]]):
                c = {"id": _new_id(cal), "kit": str(kit), "idea": x["id"], "date": days[x["id"]].isoformat(), "added": now(),
                     "how": how, "by": "page"}
                cal["posts"].append(c)
                placed.append((x, days[x["id"]]))
                x["picked"] = True
            if placed and not dry:
                save_cal(cal)
                save_ideas(kit, rec)
    n = len([p for p in placed if p[0].get("kind") != "trend"])
    t = len(placed) - n
    who = short_of(kit)
    wk = weeks_for(n) if not (how != "soon" and often_state()["per_week"]) else max(1, math.ceil(n * gap_days() / 7))
    words = (f"{n} {who} post{'s' if n != 1 else ''}" + (" over the next two weeks" if how == "soon" else
             f" spread over the next {wk} week{'s' if wk != 1 else ''}, around what you already have planned")
             + (f", and {'the trend' if t == 1 else 'the trends'} " if t else "."))
    if t:
        far = max((d - today()).days for x, d in placed if x.get("kind") == "trend")
        if not n:
            words = f"{t} {who} post{'s' if t != 1 else ''} "
        words += ("this week" if far <= 7 else "over the next two weeks" if far <= 14 else "on the next free days") + (
            f", while {'it' + chr(39) + 's' if t == 1 else 'they' + chr(39) + 're'} fresh." if far <= 7 else ".")
    return placed, words


def add_one(kit, idea_id, day=None):
    with arrange.locked(home_lock()):
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
            if x is None:
                return None, "That idea isn't there anymore."
            cal = load_cal()
            if any(c.get("idea") == idea_id and kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name for c in cal["posts"]):
                c = next(c for c in cal["posts"] if c.get("idea") == idea_id and kit_dir_of(c).name == kit.name)
                return c, None
            used = taken_days()
            d = day or kit_day(kit, used) or next_free_day(used, start=today() + timedelta(days=3))
            c = {"id": _new_id(cal), "kit": str(kit), "idea": idea_id, "date": d.isoformat(), "added": now(), "how": "one", "by": "page"}
            cal["posts"].append(c)
            x["picked"] = True
            save_cal(cal)
            save_ideas(kit, rec)
    return c, None


def move(post_id, day):
    try:
        d = date.fromisoformat(day)
    except (TypeError, ValueError):
        return False, "That's not a day."
    if d < today():
        return False, "That day has already gone by. Pick today or a day after it."
    if post_id.startswith("q:"):
        import posting_queue as pq
        with pq.queue_lock():
            p = pq.load()
            x = next((y for y in p["pieces"] if y.get("id") == post_id[2:]), None)
            if x is None or x.get("status") != "green":
                return False, "That post isn't in your queue anymore."
            x["date"] = d.isoformat()
            x["date_by"] = "calendar"
            _slots_by_date(p)
            pq.save(p)
            pq.write_page(p)
        return True, None
    with arrange.locked(home_lock()):
        cal = load_cal()
        c = next((y for y in cal["posts"] if y["id"] == post_id), None)
        if c is None:
            return False, "That post isn't on your calendar anymore."
        c["date"] = d.isoformat()
        save_cal(cal)
    _follow_to_queue(c)
    return True, None


def take_off(post_id):
    import posting_queue as pq
    shown_as = next((p for p in calendar_state()["posts"] if p["id"] == post_id), None)
    title = f"{shown_as['short']}: {shown_as['title']}" if shown_as else post_id
    posted = "That one is marked posted. Take the Posted mark off first, then it can come off the calendar."
    if post_id.startswith("q:"):
        with pq.queue_lock():
            p = pq.load()
            x = next((y for y in p["pieces"] if y.get("id") == post_id[2:]), None)
            if x is not None and x.get("status") == "posted":
                return None, posted
            if x is None or x.get("status") != "green":
                return None, "That post isn't in your queue anymore."
            was = {k: x[k] for k in ("date", "date_by") if isinstance(x.get(k), str) and x[k]}
            pq.set_status(p, x, "yellow", by="calendar")
            x[pq.OFF_CAL] = dict(was, at=now())
            pq.save(p)
            pq.write_page(p)
        return title, None
    with arrange.locked(home_lock()):
        with pq.queue_lock():
            cal = load_cal()
            c = next((y for y in cal["posts"] if y["id"] == post_id), None)
            if c is None:
                return None, "That post isn't on your calendar anymore."
            p = pq.load()
            x = _linked_piece(p, c)
            if c.get("posted_at") or (x is not None and x.get("status") == "posted"):
                return None, posted
            cal["posts"] = [y for y in cal["posts"] if y is not c]
            gone = dict({k: v for k, v in c.items() if k not in OFF_NOTES}, off_at=now())
            if x is not None and x.get("status") == "green":
                gone["off_piece"] = True
                gone["off_was"] = {k: x[k] for k in ("date", "date_by") if isinstance(x.get(k), str) and x[k]}
            cal["off"] = [y for y in cal.get("off") or [] if isinstance(y, dict)] + [gone]
            if x is not None and x.get("status") == "green":
                pq.set_status(p, x, "yellow", by="calendar")
                pq.save(p)
                pq.write_page(p)
            save_cal(cal)
        kit = kit_dir_of(c)
        if c.get("idea") and kit is not None:
            try:
                with arrange.locked(lock_of(kit)):
                    rec = load_ideas(kit)
                    i = next((y for y in rec["ideas"] if y["id"] == c["idea"]), None)
                    if i is not None and i.get("picked"):
                        i["picked"] = False
                        save_ideas(kit, rec)
                        _off_note(post_id, "off_unpicked")
            except (Exception, SystemExit) as e:
                arrange.log(f"ideas: an idea taken off the calendar is still ticked ({e.__class__.__name__})")
    return title, None


def _off_note(post_id, key):
    with arrange.locked(home_lock()):
        cal = load_cal()
        mine = [y for y in cal.get("off") or [] if isinstance(y, dict) and y.get("id") == post_id]
        if mine:
            mine[-1][key] = True
            _write(HOME / CALENDAR, dict(cal, v=1))


OFF_NOTES = ("off_at", "off_by", "off_piece", "off_unpicked", "off_was")


def _iso_day(d):
    try:
        return date.fromisoformat(d).isoformat() if isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) else None
    except ValueError:
        return None


def _piece_back(p, x, was):
    import posting_queue as pq
    pq.set_status(p, x, "green", by="calendar")
    d = _iso_day((was or {}).get("date"))
    if d:
        x["date"] = d
        if (was or {}).get("date_by") == "calendar":
            x["date_by"] = "calendar"
        else:
            x.pop("date_by", None)
        _slots_by_date(p)
        pq.schedule(p)


def put_back(post_id, day=None, off_by=None):
    import posting_queue as pq
    if post_id.startswith("q:"):
        with pq.queue_lock():
            p = pq.load()
            x = next((y for y in p["pieces"] if y.get("id") == post_id[2:]), None)
            if x is None:
                return None, "That post isn't in your queue anymore."
            if x.get("status") == "green":
                return True, None
            was = x.get(pq.OFF_CAL) if isinstance(x.get(pq.OFF_CAL), dict) else None
            if x.get("status") != "yellow" or was is None:
                return None, "That post can't go back on your calendar from here."
            _piece_back(p, x, was)
            pq.save(p)
            pq.write_page(p)
        return True, None
    with arrange.locked(home_lock()):
        with pq.queue_lock():
            cal = load_cal()
            if any(y.get("id") == post_id for y in cal["posts"]):
                return True, None
            mine = [y for y in cal.get("off") or [] if isinstance(y, dict) and y.get("id") == post_id and (y.get("off_by") or None) == off_by]
            if not mine:
                return None, "That post can't come back now. Add it again with + on its day."
            y = mine[-1]
            c = {k: v for k, v in y.items() if k not in OFF_NOTES}
            for key in ("idea", "sidea"):
                if c.get(key) and any(z.get(key) == c[key] and z.get("kit") == c.get("kit") for z in cal["posts"]):
                    return True, None
            cal["off"] = [z for z in cal.get("off") or [] if z is not y]
            cal["posts"].append(c)
            save_cal(cal)
            if y.get("off_piece"):
                p = pq.load()
                x = _linked_piece(p, c)
                if x is not None and x.get("status") == "yellow":
                    _piece_back(p, x, y.get("off_was") if isinstance(y.get("off_was"), dict) else {"date": c.get("date"), "date_by": "calendar"})
                    pq.save(p)
                    pq.write_page(p)
    if y.get("off_unpicked") and c.get("idea"):
        kit = kit_dir_of(c)
        if kit is not None:
            try:
                with arrange.locked(lock_of(kit)):
                    rec = load_ideas(kit)
                    i = next((z for z in rec["ideas"] if z["id"] == c["idea"]), None)
                    if i is not None and not i.get("picked"):
                        i["picked"] = True
                        save_ideas(kit, rec)
            except (Exception, SystemExit) as e:
                arrange.log(f"ideas: an idea put back on the calendar isn't ticked ({e.__class__.__name__})")
    return True, None


def _new_id(cal):
    return "c%d" % (max([int(c["id"][1:]) for c in cal["posts"] + [y for y in cal.get("off") or [] if isinstance(y, dict)]
                         if re.fullmatch(r"c\d+", str(c.get("id")))] or [0]) + 1)


def _slots_by_date(p):
    import posting_queue as pq
    g = sorted(pq.greens(p), key=lambda x: (x.get("date") or "9999", x.get("slot", 10 ** 6)))
    for i, x in enumerate(g, 1):
        x["slot"] = i


def _linked_piece(p, c):
    kit = kit_dir_of(c)
    if kit is None:
        return None
    import posting_queue as pq
    if c.get("sidea"):
        home, piece = _single_piece(c, kit)
        return pq.kit_piece(p, home, "reel", version=piece["reel"]) if piece and piece.get("reel") else None
    if not c.get("idea"):
        if isinstance(c.get("reel"), str) and c["reel"]:
            return pq.kit_piece(p, kit, "reel", version=c["reel"])
        if c.get("piece") == "carousel":
            return pq.kit_piece(p, kit, "carousel")
        return None
    try:
        idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == c.get("idea")), None)
    except Unreadable:
        return None
    dr = (idea or {}).get("draft") if isinstance((idea or {}).get("draft"), dict) else {}
    if not dr.get("reel"):
        return None
    return pq.kit_piece(p, kit, "reel", version=dr["reel"])


def _follow_to_queue(c):
    try:
        import posting_queue as pq
        with pq.queue_lock():
            p = pq.load()
            x = _linked_piece(p, c)
            if x is not None and x.get("status") == "green":
                x["date"] = c["date"]
                x["date_by"] = "calendar"
                _slots_by_date(p)
                pq.save(p)
                pq.write_page(p)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the queue's date couldn't follow the calendar ({e.__class__.__name__})")


def day_for_piece(x):
    try:
        posts = load_cal()["posts"]
    except (Exception, SystemExit):
        return None
    iso = today().isoformat()
    for c in posts:
        try:
            d = c.get("date")
            if isinstance(d, str) and d >= iso and _linked_piece({"pieces": [x]}, c) is x:
                return d
        except (Exception, SystemExit):
            continue
    return None


def unposted_piece(pid):
    try:
        import posting_queue as pq
        with arrange.locked(home_lock()):
            p = pq.load()
            cal = load_cal()
            changed = False
            for c in cal["posts"]:
                if c.get("posted_at"):
                    x = _linked_piece(p, c)
                    if x is not None and x.get("id") == pid and x.get("status") == "green":
                        del c["posted_at"]
                        changed = True
            if changed:
                save_cal(cal)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the calendar couldn't follow a post switched back to not posted ({e.__class__.__name__})")


def _same_moment(a, b, seconds=60):
    try:
        return abs((datetime.fromisoformat(str(a)) - datetime.fromisoformat(str(b))).total_seconds()) <= seconds
    except (TypeError, ValueError):
        return False


def posted_posts(p=None):
    import posting_queue as pq
    p = pq.load() if p is None else p
    done = [x for x in p.get("pieces") or [] if isinstance(x, dict) and x.get("status") == "posted"]
    out = []
    for c in load_cal()["posts"]:
        at = c.get("posted_at")
        if not isinstance(at, str) or not at:
            continue
        kit, name = kit_dir_of(c), re.split(r"[\\/]", str(c.get("kit") or "").rstrip("\\/"))[-1]
        if kit is not None:
            x = _linked_piece(p, c)
            if x is not None and x.get("status") == "posted":
                continue
        elif any(pq.kit_folder(x) == name and _same_moment(x.get("posted_at"), at) for x in done):
            continue
        out.append((at, _kind_word(c, kit), name))
    return out


def _kind_word(c, kit):
    if c.get("sidea"):
        return "post"
    if c.get("idea"):
        try:
            idea = next((i for i in load_ideas(kit)["ideas"] if i["id"] == c["idea"]), None) if kit is not None else None
        except Unreadable:
            idea = None
        return {"reel": "reel", "trend": "reel", "carousel": "carousel", "stories": "stories"}.get(group_of(idea), "post") if idea else "post"
    return {"carousel": "carousel", "design": "carousel", "stories": "stories"}.get(c.get("piece"), "reel")


def ready_posts(p=None):
    try:
        import posting_queue as pq
        p = pq.load() if p is None else p
        mine = {c["id"]: c for c in load_cal()["posts"]}
        n = 0
        for y in calendar_state()["posts"]:
            if y["id"] not in mine or y["stage"] != "ready" or y["group"] == "stories":
                continue
            x = _linked_piece(p, mine[y["id"]])
            n += not (x is not None and x.get("status") in ("green", "posted"))
        return n
    except (Exception, SystemExit):
        return 0


def follow_queue(p, only=None):
    only = None if only is None else set(only)
    try:
        import posting_queue as pq
        with arrange.locked(home_lock()):
            with pq.queue_lock():
                p = pq.load()
                cal = load_cal()
                changed = False
                for c in cal["posts"]:
                    x = _linked_piece(p, c)
                    if x is not None and only is not None and x.get("id") not in only:
                        continue
                    if x is not None and x.get("status") == "green" and x.get("date") and x["date"] != c["date"]:
                        c["date"] = x["date"]
                        changed = True
                if changed:
                    save_cal(cal)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the calendar couldn't follow the queue ({e.__class__.__name__})")


def set_posted(post_id, on=True):
    import posting_queue as pq
    if post_id.startswith("q:"):
        with pq.queue_lock():
            p = pq.load()
            x = next((y for y in p["pieces"] if y.get("id") == post_id[2:]), None)
            if x is None:
                return False, "That post isn't in your queue anymore."
            if on and x.get("status") == "green":
                pq.set_status(p, x, "posted", by="calendar")
            elif not on and x.get("status") == "posted":
                pq.unpost(p, x, by="calendar")
            pq.save(p)
            pq.write_page(p)
        return True, None
    with arrange.locked(home_lock()):
        cal = load_cal()
        c = next((y for y in cal["posts"] if y["id"] == post_id), None)
        if c is None:
            return False, "That post isn't on your calendar anymore."
        if on:
            c["posted_at"] = now()
        else:
            c.pop("posted_at", None)
        save_cal(cal)
    try:
        with pq.queue_lock():
            p = pq.load()
            x = _linked_piece(p, c)
            if x is not None:
                if on and x.get("status") in ("green", "yellow"):
                    if x["status"] == "yellow":
                        pq.set_status(p, x, "green", by="calendar")
                    pq.set_status(p, x, "posted", by="calendar")
                elif not on and x.get("status") == "posted":
                    pq.unpost(p, x, by="calendar")
                    x["date"] = c["date"]
                    x["date_by"] = "calendar"
                pq.save(p)
                pq.write_page(p)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the queue couldn't follow the posted tick ({e.__class__.__name__})")
    return True, None


OFTEN = (("7", 7.0, "Every day"), ("3.5", 3.5, "Every other day"), ("3", 3.0, "3 times a week"),
         ("2", 2.0, "Twice a week"), ("1", 1.0, "Once a week"))
OFTEN_WORDS = {7.0: "every day", 5.0: "every weekday", 3.5: "every other day", 3.0: "3 times a week", 2.0: "twice a week",
               1.0: "once a week", 0.5: "every other week"}
GRID_NOTES = "grid-notes.json"
GRID_NOTES_MOST = 3


def often_state():
    try:
        import posting_queue as pq
        per = pq.load().get("interval")
    except (Exception, SystemExit):
        per = None
    per = float(per) if isinstance(per, (int, float)) and not isinstance(per, bool) and per > 0 else None
    words = None
    if per:
        words = OFTEN_WORDS.get(per) or (f"{per:g} times a week" if per >= 1 else f"about {per * 4:.0f} times a month")
    return {"per_week": per, "words": words, "gap": gap_days(per),
            "choices": [{"v": v, "label": lab} for v, _, lab in OFTEN]}


def gap_days(per=None):
    if per is None:
        try:
            import posting_queue as pq
            per = pq.load().get("interval")
        except (Exception, SystemExit):
            per = None
    if not isinstance(per, (int, float)) or isinstance(per, bool) or per <= 0:
        return 2
    return max(1, int(round(7.0 / float(per))))


def set_often(v):
    by = {k: per for k, per, _ in OFTEN}
    if str(v) not in by:
        return False, "Pick one of the choices."
    import posting_queue as pq
    with pq.queue_lock():
        p = pq.load()
        p["interval"] = by[str(v)]
        pq.schedule(p)
        pq.save(p)
        pq.write_page(p)
    return True, None


def next_free_day(taken=None, start=None, gap=None):
    taken = set(taken if taken is not None else taken_days())
    gap = gap or gap_days()
    d0 = start or (today() + timedelta(days=1))
    hol = {}
    for y in (d0.year, d0.year + 1):
        hol.update({d.isoformat(): n for d, n in holidays(y).items()})

    def ok(d, near):
        if d.isoformat() in taken or hol.get(d.isoformat()) in QUIET_DAYS:
            return False
        return all((d + timedelta(days=k)).isoformat() not in taken for k in range(-near, near + 1) if k)
    for near in (gap - 1, 0):
        d = d0
        for _ in range(60):
            if ok(d, max(0, near)):
                return d
            d += timedelta(days=1)
    return d0


def reorder(ids, moved=None, onto=None):
    st = calendar_state()
    iso = today().isoformat()
    up = {p["id"]: p for p in st["posts"] if p["stage"] != "posted" and p["group"] != "stories" and p["date"] >= iso}
    ids = [i for i in ids if isinstance(i, str) and i in up]
    if len(ids) != len(set(ids)) or set(ids) != set(up):
        return False, "Your grid changed while you were moving that. Try again."
    if moved not in up or onto not in up or moved == onto:
        return False, "Your grid changed while you were moving that. Try again."

    def day(i):
        try:
            return date.fromisoformat(up[i]["date"])
        except (KeyError, TypeError, ValueError):
            return None
    old, target = day(moved), day(onto)
    if not old or not target or old == target:
        return True, None
    step = timedelta(days=-1 if target > old else 1)
    on = {}
    for i in up:
        if i != moved and day(i):
            on.setdefault(day(i), []).append(i)
    moves = [(moved, target)]
    here, carry = target, on.get(target, [])
    while carry:
        here = here + step
        moves += [(i, here) for i in carry]
        if here == old:
            break
        carry = on.get(here, [])
    for i, d in moves:
        ok, why = move(i, d.isoformat())
        if not ok:
            return ok, why
    return True, None


def set_cover(post_id, n):
    if isinstance(n, bool) or not isinstance(n, int):
        return False, arrange.NOT_UNDERSTOOD
    with arrange.locked(home_lock()):
        c = next((y for y in load_cal()["posts"] if y["id"] == post_id), None)
    kit = kit_dir_of(c) if c else None
    if c is None or kit is None:
        return False, "That post isn't on your calendar anymore."
    if n not in kit_rows(kit):
        return False, "That photo isn't in this shoot."
    if not c.get("idea"):
        with arrange.locked(home_lock()):
            cal = load_cal()
            c = next((y for y in cal["posts"] if y["id"] == post_id), None)
            if c is None:
                return False, "That post isn't on your calendar anymore."
            if c.get("cover") != n:
                c["cover"] = n
                save_cal(cal)
        return True, None
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        x = next((y for y in rec["ideas"] if y["id"] == c["idea"]), None)
        if x is None:
            return False, "That post isn't on your calendar anymore."
        x["cover"] = n
        save_ideas(kit, rec)
    return True, None


def cover_choices(post_id):
    c = next((y for y in load_cal()["posts"] if y["id"] == post_id), None)
    kit = kit_dir_of(c) if c else None
    if c is None or kit is None:
        return {"ok": False, "choices": [], "cover": None}
    if c.get("idea"):
        idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == c["idea"]), None) or {}
    else:
        idea = {"cover": c.get("cover"), "photos": _own_photos(kit, c), "draft": {"reel": c.get("reel")}}
    dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
    first = []
    if dr.get("reel"):
        r = _reels_of(kit, {}).get(dr["reel"]) or {}
        first = [o["n"] for o in r.get("order") or [] if isinstance(o, dict) and isinstance(o.get("n"), int)]
    if not first:
        first = [n for n in idea.get("photos") or [] if isinstance(n, int)]
    rows = sorted(kit_rows(kit))
    have = set(rows)
    first = [n for i, n in enumerate(first) if n in have and n not in first[:i]]
    inside = set(first)
    out = [{"src": _thumb(kit, n), "n": n, "in_reel": True} for n in first] + [
        {"src": _thumb(kit, n), "n": n, "in_reel": False} for n in rows if n not in inside]
    cov = idea.get("cover") if isinstance(idea.get("cover"), int) else (first[0] if first else None)
    return {"ok": True, "choices": out, "cover": cov, "reel": bool(dr.get("reel"))}


def _own_photos(kit, c):
    try:
        if c.get("design"):
            f = kit / ".kit" / ("story-designs" if c.get("piece") == "stories" else "designs") / f"{c['design']}.json"
            blocks = (json.loads(f.read_text(encoding="utf-8")).get("state") or {}).get("blocks") or []
            blocks = [x for x in blocks if isinstance(x, dict) and isinstance(x.get("n"), int) and not isinstance(x["n"], bool)]
            return [x["n"] for x in sorted(blocks, key=lambda x: x.get("x") or 0)]
        if c.get("piece") == "carousel":
            import kit as kit_mod
            return [n for n in (kit_mod.load_rec(kit).get("picks") or {}).get("carousel") or [] if isinstance(n, int)]
    except (Exception, SystemExit):
        pass
    return []


def set_remind(post_id, when):
    if when not in (None, "") and not (isinstance(when, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", when)):
        return False, arrange.NOT_UNDERSTOOD
    with arrange.locked(home_lock()):
        cal = load_cal()
        c = next((y for y in cal["posts"] if y["id"] == post_id), None)
        if c is None:
            return False, "That post isn't on your calendar anymore."
        if when:
            c["remind_on"], c["remind_time"] = True, when
        else:
            c["remind_on"] = False
        save_cal(cal)
        try:
            import posting_queue as pq
            with pq.queue_lock():
                p = pq.load()
                changed = False
                x = _linked_piece(p, c)
                if x is not None and x.get("remind_on"):
                    x["remind_on"] = False
                    changed = True
                if when:
                    if not isinstance(p.get("remind"), dict):
                        p["remind"] = {}
                    if p["remind"].get("time") != when:
                        p["remind"]["time"] = when
                        changed = True
                if changed:
                    pq.save(p)
        except (Exception, SystemExit) as e:
            arrange.log(f"ideas: the queue couldn't follow a reminder set on the calendar ({e.__class__.__name__})")
    _remind_soon()
    return True, None


def piece_reminds(p, pid):
    try:
        cal = load_cal()
        changed = False
        for c in cal["posts"]:
            if c.get("remind_on"):
                x = _linked_piece(p, c)
                if x is not None and x.get("id") == pid:
                    c["remind_on"] = False
                    changed = True
        if changed:
            save_cal(cal)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the calendar couldn't follow a reminder set on its queue piece ({e.__class__.__name__})")


def put_piece(kit, reel=None, piece=None, day=None, design=None, talk=None):
    if reel is not None and (not isinstance(reel, str) or not re.fullmatch(r"v[1-9][0-9]{0,3}", reel)):
        return None, arrange.NOT_UNDERSTOOD
    for ref in (design, talk):
        if ref is not None and (not isinstance(ref, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ref)):
            return None, arrange.NOT_UNDERSTOOD
    if design is not None and piece not in ("design", "stories"):
        return None, arrange.NOT_UNDERSTOOD
    if reel is None and design is None and talk is None and piece != "carousel":
        return None, arrange.NOT_UNDERSTOOD
    if day is not None:
        try:
            day = date.fromisoformat(str(day))
        except ValueError:
            return None, "That's not a day."
        if day < today():
            return None, "That day has already gone by. Pick today or a day after it."
    if reel is not None and reel not in _reels_of(kit, {}):
        return None, "That reel isn't in this post kit anymore."
    if design is not None and not design_there(kit, design, piece == "stories"):
        return None, "That design isn't in this post kit anymore."
    if talk is not None and _talk_reel(kit, talk) is None:
        return None, "That talking reel isn't in this post kit anymore."
    p = piece_on_calendar(kit, reel=reel, what=piece, design=design, stories=piece == "stories", talk=talk)
    if p is not None:
        return p, None
    if reel is None and design is None and talk is None:
        of = carousel_design(kit)
        if of and design_there(kit, of):
            design, piece = of, "design"
    with arrange.locked(home_lock()):
        cal = load_cal()
        for y in cal["posts"]:
            if (not y.get("idea") and isinstance(y.get("kit"), str) and re.split(r"[\\/]", y["kit"].rstrip("\\/"))[-1] == kit.name
                    and piece_key(y.get("reel"), y.get("piece"), y.get("design"), talk=y.get("talk"))
                    == piece_key(reel, piece, design, talk=talk)):
                return y, None
        d = day or next_free_day()
        c = {"id": _new_id(cal), "kit": str(kit), "date": d.isoformat(), "added": now(), "how": "one", "by": "kit"}
        if reel is not None:
            c["reel"] = reel
        elif design is not None:
            c["design"], c["piece"] = design, piece
        elif talk is not None:
            c["talk"] = talk
        else:
            c["piece"] = "carousel"
        cal["posts"].append(c)
        save_cal(cal)
        rec = _day_rec()
        key = piece_key(reel=reel, what=piece, design=design, stories=piece == "stories", talk=talk)
        pcs, kits = dict(rec.get("pieces") or {}), dict(rec.get("kits") or {})
        if pcs.pop(f"{kit.name}|{key}", None) or kits.pop(kit.name, None):
            _write(HOME / DAY_FILE, dict(rec, pieces=pcs, kits=kits))
    _follow_to_queue(c)
    return c, None


DAY_FILE = "calendar-day.json"
DAY_HOURS = 2


def day_hint(day, what):
    if what == "clear":
        with arrange.locked(home_lock()):
            rec = _day_rec()
            if rec.get("what"):
                _drop_hint(rec)
        return True, None
    try:
        d = date.fromisoformat(str(day))
    except ValueError:
        return False, "That's not a day."
    if d < today():
        return False, "That day has already gone by. Pick today or a day after it."
    if what not in ("single", "kit"):
        return False, arrange.NOT_UNDERSTOOD
    with arrange.locked(home_lock()):
        _write(HOME / DAY_FILE, dict(_day_rec(), day=d.isoformat(), what=what, at=now()))
    return True, None


def _day_rec():
    try:
        d = json.loads((HOME / DAY_FILE).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _fresh_hint(what):
    d = _day_rec()
    if d.get("what") != what:
        return None
    try:
        at = datetime.fromisoformat(str(d.get("at")))
        day = date.fromisoformat(str(d.get("day")))
    except ValueError:
        return None
    if (datetime.now() - at).total_seconds() > DAY_HOURS * 3600 or day < today():
        return None
    return day


def _drop_hint(rec, kits=None):
    out = {k: v for k, v in rec.items() if k not in ("day", "what", "at")}
    if kits is not None:
        out["kits"] = kits
    _write(HOME / DAY_FILE, out)


def claim_single(kit, post):
    try:
        day = _fresh_hint("single")
        if day is None:
            return None
        key = piece_key(reel=post.get("reel"), design=post.get("design"), stories=post.get("kind") == "stories", talk=post.get("talk"))
        if not key:
            return None
        with arrange.locked(home_lock()):
            rec = _day_rec()
            pcs = dict(rec.get("pieces") or {})
            pcs[f"{kit.name}|{key}"] = day.isoformat()
            rec["pieces"] = pcs
            _drop_hint(rec)
        return {"day": day.isoformat(), "piece": key}
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: a single post's day couldn't be kept ({e.__class__.__name__}: {str(e)[:160]})")
        return None


def claim_kit(kit):
    try:
        day = _fresh_hint("kit")
        if day is None:
            return
        with arrange.locked(home_lock()):
            rec = _day_rec()
            kits = dict(rec.get("kits") or {})
            kits[kit.name] = day.isoformat()
            _drop_hint(rec, kits)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: a post kit's day couldn't be kept ({e.__class__.__name__}: {str(e)[:160]})")


def kit_day(kit, used=None, consume=True):
    rec = _day_rec()
    kits = dict(rec.get("kits") or {})
    v = kits.get(kit.name)
    if not v:
        return None
    try:
        d = date.fromisoformat(v)
    except ValueError:
        d = None
    taken = set(used if used is not None else taken_days())
    ok = d is not None and d >= today() and d.isoformat() not in taken
    if consume or not ok:
        kits.pop(kit.name, None)
        try:
            with arrange.locked(home_lock()):
                _write(HOME / DAY_FILE, dict(rec, kits=kits))
        except (Exception, SystemExit):
            pass
    return d if ok else None


def piece_key(reel=None, what=None, design=None, stories=False, talk=None):
    if reel:
        return f"reel:{reel}"
    if talk:
        return f"talk:{talk}"
    if design:
        return f"{'stories' if stories or what == 'stories' else 'design'}:{design}"
    if what == "carousel":
        return "carousel"
    return None


def piece_on_calendar(kit, reel=None, what=None, design=None, stories=False, talk=None, st=None):
    st = st or calendar_state()
    plain = own = False
    if what == "carousel" and not design:
        design = carousel_design(kit)
        plain = design is None
        own = plain and plain_slides(kit)
    for p in st["posts"]:
        if p["kit"] != kit.name:
            continue
        if reel and p.get("reel") == reel and p["group"] in ("reel", "trend"):
            return p
        if talk and p.get("talk") == talk:
            return p
        if design and p.get("design") == design and (p["group"] == "stories") == bool(stories):
            return p
        kit_car = p.get("piece") == "carousel" or (str(p["id"]).startswith("q:") and (p["group"] == "carousel" or p.get("qrole") == "carousel"))
        if plain and (kit_car or (p.get("piece") == "design" and not own)):
            return p
        if design and not stories and kit_car and design == carousel_design(kit, (p.get("posted_at") or p["date"]) if p["stage"] == "posted" else None):
            return p
    return None


def day_picker_state(kit, reel=None, what=None, design=None, stories=False, talk=None, first=None, weeks=2):
    t0 = today()
    key = piece_key(reel, what, design, stories, talk)
    v = (_day_rec().get("pieces") or {}).get(f"{kit.name}|{key}") if key else None
    v = v or (_day_rec().get("kits") or {}).get(kit.name)
    if first is None:
        first = week_start(t0) + timedelta(days=7 if t0.weekday() != 6 else 0)
        try:
            d = date.fromisoformat(v) if isinstance(v, str) else None
            if d is not None and t0 <= d < first and d.isoformat() not in taken_days():
                first = d
        except ValueError:
            pass
    first = week_start(first)
    weeks = max(1, min(8, int(weeks)))
    st = calendar_state(first, weeks)
    if piece_on_calendar(kit, reel, what, design, stories, talk, st) is not None:
        return {"already": True}
    by = {}
    for p in st["posts"]:
        by.setdefault(p["date"], p)
    days = []
    for i in range(weeks * 7):
        d = first + timedelta(days=i)
        k = d.isoformat()
        p = by.get(k)
        days.append({"k": k, "label": this_computer.strftime(d, "%a %-d"), "long": this_computer.strftime(d, "%a, %b %-d"),
                     "taken": p["title"] if p else None, "thumb": (p["thumb"] if p and not p.get("film") else None),
                     "past": d < t0})
    free = [x["k"] for x in days if not x["taken"] and not x["past"]]
    later = [k for k in free if k > t0.isoformat()]
    hint = None
    if v in free:
        hint = v
    return {"already": False, "first": first.isoformat(), "weeks": weeks, "days": days, "pick": hint or (later[0] if later else free[0] if free else None)}


def made_posts():
    import posts as posts_mod
    st = calendar_state()
    try:
        archived = set(json.loads((HOME / "kit-archive.json").read_text(encoding="utf-8")).get("archived") or [])
    except (OSError, ValueError, AttributeError):
        archived = set()
    try:
        content = posts_mod.home() / posts_mod.CONTENT_NAME
        kits = sorted((d for d in content.iterdir() if d.is_dir() and (d / ".kit").is_dir() and d.name not in archived),
                      key=lambda d: d.name, reverse=True)
    except (OSError, TypeError, AttributeError):
        return []
    out = []
    for kit in kits:
        name = shown(kit)
        try:
            import single_posts
            sp = {(k, p[k]): p for p in single_posts.own_posts(single_posts.load_posts(kit).get("posts") or []) for k in ("reel", "design", "talk") if p.get(k)}
        except (Exception, SystemExit):
            sp = {}
        try:
            import kit_covers
            gone = kit_covers.away(kit)
        except (Exception, SystemExit):
            gone = {}
        made = {}
        for rid, r in _reels_of(kit, made).items():
            single = sp.get(("reel", rid))
            if not (r.get("made") or single) or rid in gone.get("reel", ()):
                continue
            if piece_on_calendar(kit, reel=rid, st=st) is not None:
                continue
            clip = _reel_clip(kit, r, made)
            out.append({"kit": kit.name, "shoot": name, "title": (single or {}).get("name") or r.get("name") or "Reel",
                        "kindname": KIND_NAMES.get(r.get("kind") or "photos", "Photo reel"), "stage": "ready" if r.get("made") else "draft",
                        "thumb": (clip[0] if clip else None) or _first_photo(kit, r), "reel": rid})
        for stories in (False, True):
            folder = kit / ".kit" / ("story-designs" if stories else "designs")
            try:
                files = sorted((x for x in folder.glob("*.json") if not x.name.endswith(".prev.json") and x.stem.count(".") == 0),
                               key=lambda x: x.stat().st_mtime, reverse=True)
            except OSError:
                files = []
            for fj in files:
                did = fj.stem
                try:
                    d = json.loads(fj.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                nm = d.get("name") if isinstance(d, dict) and isinstance(d.get("name"), str) else ""
                if nm.endswith(EARLIER.strip()) or nm.endswith("(earlier draft)"):
                    continue
                saved = design_saved(kit, did, stories)
                if did in gone.get("stories" if stories else "carousel", ()):
                    continue
                if not (saved or ("design", did) in sp):
                    continue
                if piece_on_calendar(kit, design=did, stories=stories, st=st) is not None:
                    continue
                thumb = _design_thumb(kit, did, stories)
                out.append({"kit": kit.name, "shoot": name, "title": (sp.get(("design", did)) or {}).get("name") or nm or ("Stories" if stories else "Carousel"),
                            "kindname": "Stories" if stories else "Carousel",
                            "stage": "ready" if saved else "draft", "thumb": thumb,
                            "design": did, "what": "stories" if stories else "design"})
        try:
            import talking_rec
            tv = talking_rec.reel_info(kit)["versions"]
        except (Exception, SystemExit):
            tv = []
        for v in tv:
            t = _talk_reel(kit, v["id"])
            single = sp.get(("talk", v["id"]))
            if t is None or not (t["made"] or single) or v["id"] in gone.get("talk", ()):
                continue
            if piece_on_calendar(kit, talk=v["id"], st=st) is not None:
                continue
            out.append({"kit": kit.name, "shoot": name, "title": (single or {}).get("name") or v.get("name") or "Talking reel",
                        "kindname": "Talking to camera reel", "stage": "ready" if t["made"] else "draft", "thumb": _talk_thumb(kit, v["id"]), "talk": v["id"]})
    return out


def grid_notes():
    try:
        d = json.loads((HOME / GRID_NOTES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for x in (d.get("notes") if isinstance(d, dict) else None) or []:
        if isinstance(x, dict) and isinstance(x.get("text"), str) and x["text"].strip():
            out.append({"title": str(x.get("title") or "")[:90], "text": x["text"][:400],
                        "posts": [str(i) for i in (x.get("posts") or []) if isinstance(i, str)][:4]})
    return out[:GRID_NOTES_MOST]


def check_grid_notes(data):
    if not isinstance(data, dict) or not isinstance(data.get("notes"), list):
        return None, 'the file is {"notes": [...]}'
    notes = data["notes"]
    if len(notes) > GRID_NOTES_MOST:
        return None, f"three notes at most ({len(notes)} given)"
    ids = {p["id"] for p in calendar_state()["posts"]}
    out = []
    for i, x in enumerate(notes, 1):
        if not isinstance(x, dict):
            return None, f"note {i} isn't {{title, text, posts}}"
        t, txt, ps = x.get("title"), x.get("text"), x.get("posts") or []
        if not isinstance(t, str) or not t.strip() or len(t) > 90:
            return None, f"note {i}: a short title (90 letters at most)"
        if not isinstance(txt, str) or not txt.strip() or len(txt) > 400:
            return None, f"note {i}: its text (400 letters at most)"
        if not isinstance(ps, list) or not ps or len(ps) > 4 or any(p not in ids for p in ps):
            return None, f"note {i}: posts is a list of 1 to 4 post ids from grid-sheet ({', '.join(str(p) for p in ps if p not in ids) or 'none given'})"
        bad = re.search(r"\b(breath|breathe|breathing|mix of reels|more reels|more carousels|caption|hashtag)", t + " " + txt, re.I)
        if bad:
            return None, f"note {i}: only how the grid looks (no advice about \"{bad.group(1)}\")"
        out.append({"title": t.strip(), "text": txt.strip(), "posts": ps})
    return out, None


def grid_order():
    st = calendar_state()
    shown = set(st["grid_posted"])
    posts = [p for p in st["posts"] if p["group"] != "stories" and (p["stage"] != "posted" or p["id"] in shown)]
    posts.sort(key=lambda p: (p["date"], p["id"]), reverse=True)
    out = [{"id": p["id"], "day": p["date"], "title": p["title"], "stage": p["stage"], "thumb": p["thumb"]} for p in posts]
    out += [{"id": "feed", "day": None, "title": "On your Instagram", "stage": "posted", "thumb": u} for u in st["feed_all"][:6]]
    return out


def cmd_grid_sheet():
    import sheet
    import pictures
    ok, words = pictures.ready()
    if not ok:
        say(f"STOP: {words}")
        return 1
    try:
        import home
        base = (home.url() or "").rsplit("/", 1)[0]
    except (Exception, SystemExit):
        base = ""
    stop = "STOP: the page server isn't running. Open the posting calendar once (it starts it), then run this again."
    if not base:
        say(stop)
        return 1
    asked = got = 0
    rows = grid_order()[:18]
    out_dir = HOME / "grid-look"
    out_dir.mkdir(parents=True, exist_ok=True)
    tw, th, gap, lab = 240, 320, 6, 30
    W = 3 * tw + 4 * gap
    H = ((len(rows) + 2) // 3) * (th + lab + gap) + gap
    cv = sheet.Canvas(W, H, bg=(250, 250, 246))
    tmp_in, tmp_bmp = out_dir / ".tile-in", out_dir / ".tile.bmp"
    for i, r in enumerate(rows):
        x0 = gap + (i % 3) * (tw + gap)
        y0 = gap + (i // 3) * (th + lab + gap)
        cv.rect(x0, y0, tw, th, (220, 216, 208))
        if r["thumb"]:
            asked += 1
            try:
                u = r["thumb"] if r["thumb"].startswith("http") else base + r["thumb"]
                with this_computer.open_local(u, timeout=20) as resp:
                    tmp_in.write_bytes(resp.read())
                t = sheet.thumb(tmp_in, max(tw, th) * 2, tmp_bmp)
            except (OSError, ValueError):
                t = None
            if t:
                got += 1
                w, h, px = t
                sc = max(tw / w, th / h)
                for yy in range(th):
                    sy = min(h - 1, int((yy + (h * sc - th) / 2) / sc))
                    line = px[sy]
                    row = bytearray(tw * 3)
                    for xx in range(tw):
                        sx = min(w - 1, int((xx + (w * sc - tw) / 2) / sc))
                        row[xx * 3:xx * 3 + 3] = line[sx * 3:sx * 3 + 3]
                    cv.paste(x0, y0 + yy, tw, 1, [bytes(row)])
        label = (this_computer.strftime(date.fromisoformat(r["day"]), "%b %-d") if r["day"] else "INSTAGRAM").upper()
        cv.text(x0 + 4, y0 + th + 6, label, scale=3, color=(31, 36, 48))
    for t_ in (tmp_in, tmp_bmp):
        try:
            t_.unlink()
        except OSError:
            pass
    if asked and not got:
        say(stop)
        return 1
    out = out_dir / f"grid-sheet {now()[:16].replace(':', '.')}.png"
    sheet.write_png(out, W, H, cv.rows)
    say(f"SHEET: {out}")
    say("Your grid, newest first, three across (row, column: id · day · stage · title):")
    for i, r in enumerate(rows):
        say(f"  row {i // 3 + 1}, col {i % 3 + 1}: {r['id']} · {r['day'] or 'on Instagram'} · {r['stage']} · {r['title']}")
    return 0


def _unique_reel_name(kit, title):
    import reels
    import reel_page
    vs, _ = reel_page.reel_names(kit)
    names = {v["name"].casefold() for v in vs}
    base = reels.clean_name(re.sub(r"^you could (film|record) this\s*[:\-–—]?\s*", "", title, flags=re.I)) or "Idea"
    base = base[:1].upper() + base[1:]
    name, k = base, 2
    while name.casefold() in names:
        tail = f" {k}"
        name = base[:reels.NAME_MAX - len(tail)].rstrip() + tail
        k += 1
    return name


def parse_order(text, rows):
    parts = [p for p in re.split(r"[,\s]+", str(text or "").strip()) if p]
    nums = []
    for p in parts:
        m = re.fullmatch(r"(\d{1,5})([+-]?)", p)
        if not m:
            raise ValueError(f"\"{p}\" isn't a photo's number (with + for Longer or - for Quicker)")
        n = int(m.group(1))
        if n not in rows:
            raise ValueError(f"there's no photo numbered {n} on this shoot's sheet.")
        if n in nums:
            raise ValueError(f"photo {n} is in the order twice")
        nums.append(n)
    if not nums:
        raise ValueError("give the photos' numbers, like 7+,2,11-,4")
    return nums, ",".join(parts)


def _layouts_of(kind):
    import design
    dk = design.STORIES if kind == "stories" else design.CAROUSEL
    K = design.KINDS[dk]
    out = list(K.get("starters") or []) + list(K.get("singles") or [])
    full = {"id": "full", "name": "One photo, edge to edge", "template": {"slides": 1, "bg": "#ffffff",
            "blocks": [{"id": 1, "n": None, "x": 0, "y": 0, "w": K["w"], "h": K["h"], "ox": 0.5, "oy": 0.5, "zoom": 1, "slot": 1}]}}
    return [full] + out, K


def _frames(t):
    return sorted([b for b in t["template"]["blocks"] if b.get("type") != "text"], key=lambda b: b.get("slot") or b["id"])


def _shape(b):
    ar = b["w"] / b["h"]
    return "wide" if ar > 1.15 else "tall" if ar < 0.9 else "any"


def layouts_text(kind):
    lays, K = _layouts_of(kind)
    lines = []
    for t in lays:
        fr = _frames(t)
        shapes = ", ".join(f"{i}:{_shape(b)} (slide {int(b['x'] // K['w']) + 1})" for i, b in enumerate(fr, 1))
        lines.append(f"  {t['id']:<20} {t['name']}: {t['template']['slides']} slide{'s' if t['template']['slides'] != 1 else ''}, "
                     f"{len(fr)} photo{'s' if len(fr) != 1 else ''} [{shapes}]")
    return lines


def design_state(kind, parts, rows):
    lays, K = _layouts_of(kind)
    by = {}
    for t in lays:
        by[t["id"].casefold()] = t
        by.setdefault(t["name"].casefold(), t)
    if not isinstance(parts, list) or not parts:
        raise ValueError("the design is a list of parts: " + CAROUSEL_EXAMPLE if kind == "carousel"
                         else "the design is a list of parts: [{\"layout\": \"tp-layered\", \"photos\": [3, 8, 12, 20]}, ...]")
    blocks, slides, bg, used = [], 0, None, set()
    for i, part in enumerate(parts, 1):
        if not isinstance(part, dict) or set(part) - {"layout", "photos"}:
            raise ValueError(f"part {i}: each part is {{\"layout\": ..., \"photos\": [...]}}")
        t = by.get(str(part.get("layout") or "").casefold())
        if t is None:
            raise ValueError(f"part {i}: no layout called \"{part.get('layout')}\" (ideas.py layouts --kind {kind} lists them)")
        fr = _frames(t)
        ph = part.get("photos")
        if not isinstance(ph, list) or not all(type(n) is int for n in ph):
            raise ValueError(f"part {i}: photos is a list of the photos' numbers")
        if len(ph) != len(fr):
            raise ValueError(f"part {i}: {t['name']} has {len(fr)} frame{'s' if len(fr) != 1 else ''}, and {len(ph)} photo{'s' if len(ph) != 1 else ''} were given")
        for n in ph:
            if n not in rows:
                raise ValueError(f"part {i}: there's no photo numbered {n} on this shoot's sheet")
            if n in used:
                raise ValueError(f"part {i}: photo {n} is in the design twice")
            used.add(n)
        for b, n in zip(fr, ph):
            nb = dict(b, n=n, ox=0.5, oy=0.5, zoom=1)
            nb["x"] = b["x"] + slides * K["w"]
            nb["id"] = len(blocks) + 1
            nb["slot"] = len(blocks) + 1
            blocks.append(nb)
        slides += int(t["template"]["slides"])
        bg = bg or t["template"].get("bg")
    most = K["slides"][1]
    if slides > most:
        raise ValueError(f"that design is {slides} {'stories' if kind == 'stories' else 'slides'}; {'a set' if kind == 'stories' else 'a carousel'} holds {most} at the most")
    return {"slides": slides, "bg": bg or "#ffffff", "blocks": blocks}


def auto_design(kind, nums):
    lays, K = _layouts_of(kind)
    by = {t["id"]: t for t in lays}
    if False:
        parts, rest, since = [], list(nums), 0
        while rest and len(parts) < K["slides"][1]:
            tight = len(rest) > K["slides"][1] - len(parts) and len(rest) >= 4
            if parts and (tight or (since >= 2 and len(rest) >= 5)) and "cs-4" in by:
                parts.append({"layout": "cs-4", "photos": rest[:4]})
                rest, since = rest[4:], 0
            else:
                parts.append({"layout": "full", "photos": rest[:1]})
                rest, since = rest[1:], since + 1
        return parts
    plan = (["sg-collage-set", "sg-borders", "sg-4", "full"] if kind == "stories"
            else ["tp-postcard", "tp-overlay-frames", "tp-gallery", "tp-layered", "cs-mosaic", "cs-4", "cs-border"])
    parts, rest, slides = [], list(nums), 0
    first = True
    while rest:
        fit = None
        for lid in plan:
            t = by.get(lid)
            if t is None:
                continue
            need, sl = len(_frames(t)), int(t["template"]["slides"])
            if need <= len(rest) and slides + sl <= K["slides"][1] and not (first and kind == "carousel" and lid in ("cs-4",)):
                fit = t
                break
        if fit is None:
            break
        need = len(_frames(fit))
        parts.append({"layout": fit["id"], "photos": rest[:need]})
        rest, slides, first = rest[need:], slides + int(fit["template"]["slides"]), False
    return parts


CLIP_KINDS = ("bts", "broll")


class _OwnClips(list):
    pass


def _load_moments(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"couldn't read {Path(path).name} as JSON ({e.__class__.__name__})")
    ms = d.get("moments") if isinstance(d, dict) else d
    if not isinstance(ms, list) or not ms:
        raise ValueError("the moments file is {\"moments\": [{\"video\": ..., \"start\": ..., \"end\": ..., \"label\": ...}, ...]}")
    return ms


EARLIER = " (earlier draft)"


def set_aside(kit, idea):
    dr = dict(idea.get("draft") or {})
    if dr.get("reel"):
        import reels
        import reel_page
        vs, _ = reel_page.reel_names(kit)
        old = next((v for v in vs if v["id"] == dr["reel"]), None)
        if old is None:
            return "the earlier draft's reel was already gone"
        taken = {v["name"].casefold() for v in vs}
        base = reels.clean_name(old["name"])[:reels.NAME_MAX - len(EARLIER)].rstrip() + EARLIER
        name, k = base, 2
        while name.casefold() in taken:
            name = base[:reels.NAME_MAX - len(f" {k}")].rstrip() + f" {k}"
            k += 1
        code, out = reel_page.version_from_page({"op": "rename", "id": dr["reel"], "name": name, "kit": kit.name})
        if code != 200:
            raise ValueError(f"the earlier draft's reel couldn't be renamed: {out.get('words')}")
        return f"the earlier reel is kept as \"{name}\""
    if dr.get("design") or dr.get("stories"):
        import design
        stories = bool(dr.get("stories"))
        dk = design.STORIES if stories else design.CAROUSEL
        did = dr.get("stories") or dr.get("design")
        with arrange.locked(design.design_lock(kit)):
            d = design.load_design(kit, did, dk)
            if d is None:
                return "the earlier draft's design was already gone"
            old = copy.deepcopy(d)
            nm = str(d.get("name") or idea["title"])
            d["name"] = design.clean_name(nm[:60 - len(EARLIER)].rstrip() + EARLIER) or d["name"]
            d["rev"] = int(d.get("rev") or 0) + 1
            d.pop("from", None)
            design._store(kit, d, old, dk)
        return f"the earlier {'set of stories' if stories else 'design'} is kept as \"{d['name']}\""
    if dr.get("talk") and isinstance(dr["talk"], str):
        import talking_rec as TR
        import reels
        vs = TR.reel_info(kit)["versions"]
        old = next((v for v in vs if v["id"] == dr["talk"]), None)
        if old is None:
            return "the earlier draft's talking reel was already gone"
        name = reels.clean_name(old["name"])[:reels.NAME_MAX - len(EARLIER)].rstrip() + EARLIER
        code, out = TR.version_op(kit, {"op": "rename", "id": dr["talk"], "name": name})
        if code != 200:
            raise ValueError(f"the earlier draft's talking reel couldn't be renamed: {out.get('words')}")
        return f"the earlier talking reel is kept as \"{name}\""
    return "there was nothing to set aside"


DRAFTING_MINUTES = MAKING_MINUTES


def _drafting_note(kit, idea_id, key, vid):
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
            if x is not None:
                d = x.get("drafting") if isinstance(x.get("drafting"), dict) else {}
                if d.get(key) != vid:
                    d[key] = vid
                    x["drafting"] = d
                    save_ideas(kit, rec)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: what the draft made so far couldn't be noted ({e.__class__.__name__})")


def _reel_print(kit, vid):
    try:
        import hashlib
        import reel_page
        rec = reel_page.load(kit)
        r = reel_page.as_reel(rec, vid)
        own = {k: r[k] for k in reel_page.REEL_KEYS if k in r}
        made = [m for m in rec.get("made") or [] if isinstance(m, dict) and reel_page.made_for(m) == vid]
        blob = json.dumps({"own": own, "made": made}, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha1(blob.encode("utf-8")).hexdigest()
    except (Exception, SystemExit):
        return None


def _note_reel_print(kit, idea_id, left):
    vid = left.get("reel")
    fp = _reel_print(kit, vid) if isinstance(vid, str) and vid else None
    if fp is not None:
        left["reel_print"] = fp
        _drafting_note(kit, idea_id, "reel_print", fp)


def _reel_untouched(kit, vid, fp):
    if not isinstance(fp, str) or not fp:
        return False
    try:
        import reel_page
        if _reel_print(kit, vid) != fp:
            return False
        rec = reel_page.load(kit)
        r = reel_page.as_reel(rec, vid)
        saved = r.get("saved")
        saved = saved if isinstance(saved, dict) else {}
        if saved.get("mine") and (saved.get("picks") or saved.get("mine_picks")):
            return False
        if saved.get("song"):
            return False
        for m in r.get("moments") or []:
            if isinstance(m, dict) and (m.get("by") == "you" or m.get("set") is True):
                return False
        for m in rec.get("made") or []:
            if isinstance(m, dict) and (m.get("project") or m.get("video")) and reel_page.made_for(m) == vid:
                return False
        return True
    except (Exception, SystemExit):
        return False


def _talk_print(kit, vid):
    try:
        import hashlib
        import reels
        import talking_rec as TR
        d = reels.data_of(TR._slim(kit), vid, TR.TALK_LIVE, TR.TALK_FIRST)
        own = {k: v for k, v in d.items() if k not in TR.WORD_FIELDS}
        blob = json.dumps(own, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha1(blob.encode("utf-8")).hexdigest()
    except (Exception, SystemExit):
        return None


def _note_talk_print(kit, idea_id, left):
    vid = left.get("talk")
    fp = _talk_print(kit, vid) if isinstance(vid, str) and vid else None
    if fp is not None:
        left["talk_print"] = fp
        _drafting_note(kit, idea_id, "talk_print", fp)


def _talk_untouched(kit, vid, fp):
    if not isinstance(fp, str) or not fp:
        return False
    try:
        import reels
        import talking_rec as TR
        if _talk_print(kit, vid) != fp:
            return False
        d = reels.data_of(TR._slim(kit), vid, TR.TALK_LIVE, TR.TALK_FIRST)
        if d.get("video") or d.get("cut") or d.get("photo_mode") == "me":
            return False
        if any(isinstance(m, dict) and m for m in (d.get("made") if isinstance(d.get("made"), list) else [])):
            return False
        return True
    except (Exception, SystemExit):
        return False


def _release_claim(kit, idea_id, left):
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
            if x is None:
                return
            keep = {k: v for k, v in left.items() if isinstance(v, str) and v}
            if keep:
                x["drafting"] = keep
            else:
                x.pop("drafting", None)
            save_ideas(kit, rec)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: a draft's claim couldn't be let go ({e.__class__.__name__})")


def _layout_key(st):
    if not isinstance(st, dict):
        return None
    bl = [b for b in (st.get("blocks") or []) if isinstance(b, dict) and b.get("type") != "text"]
    bl.sort(key=lambda b: (b.get("slot") or b.get("id") or 0))
    return (int(st.get("slides") or 0), [b.get("n") for b in bl])


def _no_clips_yet(kit, vid):
    try:
        import reel_page
        with arrange.locked(reel_page.lock_path(kit)):
            rec, rows, stamp = reel_page.sync(kit)
            if not stamp or reel_page.reels.current(rec, reel_page.REEL_FIRST) != vid:
                return
            if reel_page.shares(kit):
                sv = rec.get("saved") if isinstance(rec.get("saved"), dict) else {}
                sel = sv.get("sel") if isinstance(sv.get("sel"), dict) else {}
                style = reel_page.style_of(sv)
                if isinstance(sel.get(style), list):
                    return
                rec["saved"] = dict(sv, sel=dict(sel, **{style: []}))
            else:
                ms = [m for m in (rec.get("moments") or []) if isinstance(m, dict) and m.get("by") == "you"]
                if ms == rec.get("moments"):
                    return
                rec["moments"] = ms
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            reel_page.save(kit, rec)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: a clip draft's found clips couldn't be set aside ({e.__class__.__name__})")


def make_draft(kit, idea_id, order=None, by="claude", moments_file=None, layout=None, again=False):
    rows = kit_rows(kit)
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        idea = next((x for x in rec["ideas"] if x["id"] == idea_id), None)
    if idea is None:
        return False, f"there's no idea {idea_id} in {shown(kit)} (ideas.py show lists them)"
    if isinstance(idea.get("draft"), dict) and idea["draft"] and not again:
        return True, f"\"{idea['title']}\" already has its draft. Nothing was changed. (ideas.py draft ... --again makes a new one and keeps this one, renamed.)"
    kind0 = idea.get("kind")
    if layout is not None and by == "claude" and kind0 in DESIGN_KINDS:
        try:
            given = layout if isinstance(layout, list) else (json.loads(layout) if isinstance(layout, str) and layout.strip().startswith("[")
                     else json.loads(Path(layout).read_text(encoding="utf-8-sig")) if isinstance(layout, str) and layout else None)
        except (OSError, ValueError):
            given = None
        why = our_carousel_layouts(kind0, given)
        if why:
            return False, why
    if again and isinstance(idea.get("draft"), dict) and idea["draft"] and kind0 in ("carousel", "stories") and layout is None and by == "claude":
        return False, "give the new design (--design)"
    saved_why = ""
    if kind0 in DESIGN_KINDS and layout is None and isinstance(idea.get("design"), list) and idea["design"]:
        try:
            design_state(kind0, idea["design"], rows)
            layout = [dict(p_) for p_ in idea["design"]]
        except ValueError as e:
            saved_why = str(e)
            arrange.log(f"ideas: {idea_id}'s own design no longer fits the sheet ({saved_why}); left aside")
    if kind0 in ("carousel", "stories") and by == "claude" and not layout:
        return False, ((f"the design chosen with the idea no longer fits ({saved_why}). " if saved_why else "")
                       + f"\"{idea['title']}\" is {'a set of stories' if kind0 == 'stories' else 'a carousel'}: its draft is designed with "
                       f"the designer's own layouts, never one flat photo after another. ideas.py layouts --kind {kind0} lists them; "
                       f"then ideas.py draft \"{kit.name}\" --idea {idea_id} --design <file> (a UTF-8 JSON list: [{{\"layout\": \"...\", \"photos\": [...]}}, ...]).")
    moments = None
    if not moments_file and isinstance(idea.get("clips"), list) and idea["clips"]:
        trouble = record_trouble(kit)
        if trouble:
            return False, trouble
        facts = _clip_facts(kit)
        moments = _OwnClips()
        for c in idea["clips"]:
            try:
                a_, b_ = float(c["start"]), float(c["end"])
                f = facts.get(arrange._nfc(str(c["video"])).casefold()) if facts else {}
                if f is None or f.get("refused"):
                    continue
                if float(f.get("length") or 0) > 0:
                    b_ = min(b_, float(f["length"]))
                if b_ - a_ < CLIP_SHORTEST - 0.005 and not (a_ <= 0.02 and 0 < float(f.get("length") or 0) < CLIP_SHORTEST):
                    continue
                moments.append({"video": c["video"], "start": round(a_, 2), "end": round(b_, 2), "label": ""})
            except (KeyError, TypeError, ValueError):
                continue
        moments = moments or None
    if moments_file:
        trouble = record_trouble(kit)
        if trouble:
            return False, trouble
        try:
            moments = _load_moments(moments_file)
        except ValueError as e:
            return False, str(e)
    gone = []
    try:
        if order:
            nums, text = parse_order(order, rows)
        else:
            nums, text, gone = idea_order(idea, rows)
    except ValueError as e:
        return False, str(e)
    needs_photos = kind0 not in ("talk", "voice") and not (kind0 in ("carousel", "stories") and layout) \
        and (kind0 in ("carousel", "stories") or (reel_kind_of(idea) or "photos") != "broll")
    if needs_photos and not nums:
        return False, (f"none of \"{idea['title']}\"'s photos are on {shown(kit)}'s sheet anymore, so its draft can't be made"
                       " from them. Nothing was made")
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
        if x is None:
            return False, "the idea went while its draft was being made"
        if isinstance(x.get("draft"), dict) and x["draft"] and not again:
            return True, f"\"{x['title']}\" already has its draft. Nothing was changed. (ideas.py draft ... --again makes a new one and keeps this one, renamed.)"
        d0 = x.get("drafting") if isinstance(x.get("drafting"), dict) else {}
        if d0.get("at") and _age_minutes(d0["at"]) <= DRAFTING_MINUTES:
            return False, f"\"{x['title']}\"'s draft is being made right now. Give it a few minutes"
        left = {k: d0[k] for k in ("reel", "talk") if isinstance(d0.get(k), str) and d0[k]}
        if isinstance(d0.get("reel_print"), str) and d0["reel_print"]:
            left["reel_print"] = d0["reel_print"]
        if isinstance(d0.get("talk_print"), str) and d0["talk_print"]:
            left["talk_print"] = d0["talk_print"]
        x["drafting"] = dict(left, at=now(), by=by)
        save_ideas(kit, rec)
        idea = x
    done = False
    try:
        ok, words = _make_draft(kit, idea, idea_id, nums, text, rows, by, moments, layout, again, left)
        done = ok
        if ok and gone:
            words += (f" (Photo{'s' if len(gone) != 1 else ''} {', '.join(str(n) for n in gone)} of the idea "
                      f"{'are' if len(gone) != 1 else 'is'} no longer on the sheet, so {'they were' if len(gone) != 1 else 'it was'} left out.)")
        return ok, words
    finally:
        if not done:
            _release_claim(kit, idea_id, left)


def _make_draft(kit, idea, idea_id, nums, text, rows, by, moments, layout, again, left):
    kind = idea.get("kind")
    aside = ""
    if again and isinstance(idea.get("draft"), dict) and idea["draft"]:
        try:
            aside = set_aside(kit, idea)
        except ValueError as e:
            return False, str(e)
        with arrange.locked(lock_of(kit)):
            rec_a = load_ideas(kit)
            x = next((y for y in rec_a["ideas"] if y["id"] == idea_id), None)
            if x is not None:
                x.setdefault("earlier_drafts", []).append(dict(x.get("draft") or {}, set_aside=now()))
                x.pop("draft", None)
                save_ideas(kit, rec_a)
        idea = dict(idea)
        idea.pop("draft", None)
    draft = {"at": now(), "by": by}
    note = ""
    reused = False
    no_video = True
    if kind in ("talk", "voice"):
        import talking_rec as TR
        import reels
        info = TR.reel_info(kit)
        vid = name = None
        if left.get("talk"):
            old = next((v for v in info["versions"] if v["id"] == left["talk"]), None)
            if old is not None and _talk_untouched(kit, old["id"], left.get("talk_print")):
                code, out = TR.version_op(kit, {"op": "switch", "id": old["id"]})
                if code == 200:
                    vid, name = old["id"], old["name"]
                    reused = True
                    _note_talk_print(kit, idea_id, left)
            elif old is not None:
                note = f" (A talking reel made for this idea before, \"{old['name']}\", is kept as it was.)"
        if vid is None:
            names = {v["name"].casefold() for v in info["versions"]}
            base = reels.clean_name(re.sub(r"^you could (film|record) this\s*[:\-–—]?\s*", "", idea["title"], flags=re.I)) or "Idea"
            base = base[:1].upper() + base[1:]
            name, k = base, 2
            while name.casefold() in names:
                name = base[:reels.NAME_MAX - len(f" {k}")].rstrip() + f" {k}"
                k += 1
            empty = None
            if len(info["versions"]) == 1:
                r0 = TR.load(kit)
                if not r0.get("video") and not r0.get("made") and not r0.get("idea"):
                    empty = info["versions"][0]["id"]
            if empty:
                code, out = TR.version_op(kit, {"op": "rename", "id": empty, "name": name})
                out["current"] = empty
            else:
                code, out = TR.version_op(kit, {"op": "new", "name": name})
            if code != 200 or not out.get("ok"):
                return False, f"the talking reel couldn't be started: {out.get('words')}"
            vid = out["current"]
            left["talk"] = vid
            _drafting_note(kit, idea_id, "talk", vid)
            _note_talk_print(kit, idea_id, left)

        def fn(rec):
            rec["photo_mode"] = "assistant"
            rec["idea_photos"] = list(nums)
            rec["idea"] = idea_id
            rec["idea_title"] = idea["title"]
            if kind == "voice":
                rec["voiceover"] = True
        got = TR.change(kit, fn)
        _note_talk_print(kit, idea_id, left)
        no_video = not (got or {}).get("video")
        draft["talk"] = vid
        draft["name"] = name
        draft["photos"] = nums
    elif kind == "carousel" or kind == "stories":
        import design
        stories = kind == "stories"
        dk = design.STORIES if stories else design.CAROUSEL
        try:
            parts = layout if isinstance(layout, list) else (json.loads(layout) if isinstance(layout, str) and layout.strip().startswith("[")
                     else json.loads(Path(layout).read_text(encoding="utf-8-sig")) if isinstance(layout, str) and layout else None)
        except (OSError, ValueError) as e:
            return False, f"couldn't read the design ({e.__class__.__name__}): give it as JSON, or a file of it"
        if parts is None:
            parts = auto_design(kind, nums)
        try:
            state = design_state(kind, parts, rows)
        except ValueError as e:
            return False, str(e)
        token = f"idea-{idea_id}" + (f"-{int(time.time())}" if again else "")
        try:
            earlier = next((d for d in design.list_designs(kit, dk) if d.get("made_by") == token), None)
        except (Exception, SystemExit):
            earlier = None
        if earlier is not None and _layout_key(earlier.get("state")) != _layout_key(state):
            token = f"idea-{idea_id}-{int(time.time())}"
            note = f" (A design made for this idea before, \"{earlier.get('name')}\", is kept as it was.)"
        code, out = design.new_design(kit, state=state, name=idea["title"][:60], kind=dk, token=token)
        if code != 200 or not out.get("ok"):
            return False, f"the {'set of stories' if stories else 'design'} couldn't be made: {out.get('words')}"
        did = out["design"]["id"]
        nums = [n for p_ in parts for n in p_["photos"]]
        draft["stories" if stories else "design"] = did
        draft["layouts"] = [p_["layout"] for p_ in parts]
    else:
        import reel_page
        rk = reel_kind_of(idea) or "photos"
        vid = name = None
        if left.get("reel"):
            vs, _ = reel_page.reel_names(kit)
            old = next((v for v in vs if v["id"] == left["reel"]), None)
            if old is not None and _reel_untouched(kit, old["id"], left.get("reel_print")):
                code, out = reel_page.version_from_page({"op": "switch", "id": old["id"], "kit": kit.name})
                if code == 200 and out.get("ok"):
                    vid, name = old["id"], old["name"]
                    reused = True
                    _note_reel_print(kit, idea_id, left)
            elif old is not None:
                note = f" (A reel made for this idea before, \"{old['name']}\", is kept as it was.)"
        if vid is None:
            name = _unique_reel_name(kit, idea["title"])
            code, out = reel_page.version_from_page({"op": "new", "name": name, "kind": rk, "kit": kit.name})
            if code != 200 or not out.get("ok"):
                return False, f"the reel couldn't be started: {out.get('words')}"
            vid = out["current"]
            left["reel"] = vid
            _drafting_note(kit, idea_id, "reel", vid)
            _note_reel_print(kit, idea_id, left)
        if rk != "broll":
            r = subprocess.run([sys.executable, str(HERE / "kit.py"), "picks", kit.name, "--reel", text, "--for-reel", vid],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            if r.returncode != 0:
                return False, "the reel's photos couldn't be saved: " + (r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]
            _note_reel_print(kit, idea_id, left)
        if rk in CLIP_KINDS and not moments:
            _no_clips_yet(kit, vid)
            _note_reel_print(kit, idea_id, left)
        if moments:
            import tempfile
            own_clips = isinstance(moments, _OwnClips)
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
                json.dump({"moments": moments}, tf)
            cmd = [sys.executable, str(HERE / "footage.py")]
            if own_clips:
                cmd = [sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import footage; "
                       "footage.MOMENT_SECONDS = (float(sys.argv[2]), float(sys.argv[3])); sys.argv = ['footage.py'] + sys.argv[4:]; "
                       "sys.exit(footage.main())", str(HERE), str(CLIP_SHORTEST), str(CLIP_LONGEST)]
            r = subprocess.run(cmd + ["moments", kit.name, "--file", tf.name, "--reel", name],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            try:
                os.unlink(tf.name)
            except OSError:
                pass
            if r.returncode != 0:
                return False, ("the reel was started, but its clips couldn't be saved: "
                               + ((r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]) + f" (the reel is \"{name}\"; run footage.py moments --reel on it)")
        _draft_choices(kit, vid, vibe_for(idea), use_pick=rk != "broll", clips_style=("broll" if rk == "broll" else "backforth") if moments else None, clips=moments)
        draft["reel"] = vid
        draft["name"] = name
        fill_notes(kit, vid, idea)
        _note_reel_print(kit, idea_id, left)
        if moments:
            draft["clips"] = len(moments)
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
        if x is None:
            return False, "the idea went while its draft was being made"
        if isinstance(x.get("draft"), dict) and x["draft"]:
            return False, f"\"{x['title']}\" got its draft another way while this one was being made. Nothing more was recorded"
        x["draft"] = draft
        x.pop("drafting", None)
        save_ideas(kit, rec)
        idea = x
    new_word = "the talking reel an earlier try started for it" if reused else "a new talking reel"
    first = no_video if draft.get("talk") else False
    what = ((new_word + " for the voiceover, \"" + draft["name"] + "\", its whole voice to be covered by the clips and these photos" + (" (they record it first)" if first else "")) if draft.get("talk") and kind == "voice" else
           (new_word + ", \"" + draft["name"] + "\", set to Cuts and visuals with these photos" + (" (they film it first)" if first else "")) if draft.get("talk") else
           (("the reel an earlier try started for it, \"" if reused else "a new reel, \"") + draft["name"] + "\"") if draft.get("reel") else
           "a new carousel design" if draft.get("design") else "a new set of stories")
    return True, (f"DRAFT: \"{idea['title']}\": {what}" + (f", {len(nums)} photos in order" if not draft.get("talk") else f", {len(nums)} photos") + "."
                  + (f" ({aside[0].upper() + aside[1:]}; the calendar post now opens the new draft.)" if aside else "") + note)


def _draft_choices(kit, vid, vibe, use_pick=True, clips_style=None, clips=None):
    import reel_page
    import reels
    if vibe not in reel_page.VIBES:
        return
    try:
        with arrange.locked(reel_page.lock_path(kit)):
            rec = reel_page.load_strict(kit)
            with reels.turned(rec, vid, reel_page.REEL_LIVE, reel_page.REEL_FIRST):
                saved = rec.setdefault("saved", {})
                saved["vibe"] = vibe
                claude = rec.get("claude") if isinstance(rec.get("claude"), list) else []
                if use_pick and claude:
                    reel_page.to_assistant_pick(saved, claude)
                if clips_style:
                    ids = [i for i in _clip_moment_ids({"clips": list(clips or [])}, reel_page.moments_of(rec)) if i][:reel_page.MAX_CLIPS]
                    if ids:
                        saved["style"] = clips_style
                        saved["footage"] = True
                        sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else {}
                        sel[clips_style] = ids
                        saved["sel"] = sel
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            reel_page.save(kit, rec)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the draft's vibe couldn't be set ({e.__class__.__name__})")


def fill_notes(kit, vid, idea):
    import reel_page
    import reels
    why = re.sub(r"\s+", " ", str(idea.get("why") or "")).strip()[:600]
    if not why or idea.get("notes_filled") == vid:
        return False
    keys = ["photo_ask"] + (["ask"] if idea.get("kind") in ("bts", "broll") or needs_video(idea) else [])
    try:
        with arrange.locked(reel_page.lock_path(kit)):
            rec = reel_page.load_strict(kit)
            if reels.current(rec, reel_page.REEL_FIRST) != vid:
                return False
            saved = rec.setdefault("saved", {})
            changed = False
            for k in keys:
                if not str(saved.get(k) or "").strip():
                    saved[k] = why
                    changed = True
            tx = _idea_texts(idea, _clip_moment_ids(idea, reel_page.moments_of(rec)))
            if tx and "texts" not in saved:
                has = {int(x["n"]) for x in saved.get("picks") or [] if isinstance(x, dict) and type(x.get("n")) is int}
                no_photos = idea.get("kind") == "broll" or saved.get("kind") == "broll"
                if has or no_photos:
                    tx["lines"] = [ln for ln in tx["lines"] if not ln["from"].startswith("p:")
                                   or (int(ln["from"][2:]) in has and int(ln["to"][2:]) in has)]
                if tx["lines"]:
                    saved["texts"] = tx
                    changed = True
            if changed:
                rec["rev"] = int(rec.get("rev") or 0) + 1
                rec.pop("from", None)
                reel_page.save(kit, rec)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: the idea's words couldn't go in the reel's notes ({e.__class__.__name__})")
        return False
    _notes_filled(kit, idea, vid)
    return changed


def _clip_moment_ids(idea, moments):
    def name(v):
        return arrange._nfc(re.sub(r"^Footage/", "", str(v or "")).replace("\\", "/").rsplit("/", 1)[-1]).casefold()
    out, used = [], set()
    for c in idea.get("clips") if isinstance(idea.get("clips"), list) else []:
        mid = None
        try:
            v, a = name(c.get("video")), float(c.get("start"))
            near = [m for m in moments or [] if m.get("id") not in used and name(m.get("video")) == v and abs(float(m.get("start")) - a) < 0.02]
            near.sort(key=lambda m: (c.get("end") is not None and abs(float(m.get("end")) - float(c["end"])) >= 0.02, m.get("by") == "you"))
            mid = near[0]["id"] if near else None
        except (AttributeError, TypeError, ValueError):
            mid = None
        if mid:
            used.add(mid)
        out.append(mid)
    return out


def _idea_texts(idea, clip_ids=None):
    ph, lines = idea.get("photos") or [], idea.get("text") or []
    clip_ids = list(clip_ids or [])
    out = []
    for w in lines:
        if not isinstance(w, dict) or not str(w.get("text") or "").strip():
            continue
        if "ca" in w:
            try:
                ca, cb = int(w["ca"]), int(w["cb"])
            except (KeyError, TypeError, ValueError):
                continue
            got = [(k, clip_ids[k]) for k in range(max(0, ca), min(cb, len(clip_ids) - 1) + 1) if clip_ids[k]]
            if not got:
                continue
            sp, a, b, fr, to = "c", got[0][0], got[-1][0], f"c:{got[0][1]}", f"c:{got[-1][1]}"
        else:
            try:
                a, b = int(w["a"]), int(w["b"])
                if not (0 <= a <= b < len(ph)):
                    continue
            except (KeyError, TypeError, ValueError):
                continue
            sp, fr, to = "p", f"p:{ph[a]}", f"p:{ph[b]}"
        r = 0
        while any(o["r"] == r and (o["_s"] != sp or not (o["_b"] < a or o["_a"] > b)) for o in out):
            r += 1
        out.append({"t": str(w["text"]).strip()[:80], "from": fr, "to": to, "r": r, "_a": a, "_b": b, "_s": sp})
    for o in out:
        o.pop("_a"), o.pop("_b"), o.pop("_s")
    return {"lines": out, "x": 0.5, "y": 0.5, "size": 1.0, "font": "clean"} if out else None


def _notes_filled(kit, idea, vid):
    idea["notes_filled"] = vid
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            x = next((y for y in rec["ideas"] if y["id"] == idea.get("id")), None)
            if x is not None and x.get("notes_filled") != vid:
                x["notes_filled"] = vid
                save_ideas(kit, rec)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: that the reel's notes were filled couldn't be noted ({e.__class__.__name__})")


CARDS = "cards"
CARD_SCALE = {"carousel": 0.5, "stories": 0.36}
CARD_FILE = re.compile(r"[a-z]\d+-[0-9a-f]{10}-\d{1,2}\.jpg")
_CARD_MAKING = set()
_CARD_FAILED = {}
CARD_RETRY = 120


def card_slides(kit, x, cache=None, make=False):
    return card_slides_design(kit, x["id"], x["kind"], x["design"], make=make)


def card_slides_design(kit, key, kind, design_parts, make=False):
    import hashlib
    x = {"id": key, "kind": kind, "design": design_parts}
    try:
        fp = hashlib.sha1(json.dumps([x["kind"], x["design"]], sort_keys=True).encode()).hexdigest()[:10]
        stem = f"{x['id']}-{fp}"
        d = kit / ".kit" / CARDS
        have = sorted(d.glob(stem + "-*.jpg"), key=lambda f: int(f.stem.rsplit("-", 1)[1])) if d.is_dir() else []
        n_need = None
    except (Exception, SystemExit):
        return None

    def work():
        try:
            rows = kit_rows(kit)
            st = design_state(x["kind"], x["design"], rows)
            import look_closer as lc
            for old in ([*d.glob(f"{x['id']}-*.jpg"), *d.glob(f".{x['id']}-*.done")] if d.is_dir() else []):
                if not (CARD_FILE.fullmatch(old.name) or re.fullmatch(r"\.[a-z]\d+-[0-9a-f]{10}\.done", old.name)):
                    continue
                if not old.name.startswith((stem + "-", f".{stem}.")):
                    try:
                        old.unlink()
                    except OSError:
                        pass
            _CARD_FAILED.pop((str(kit), stem), None)
            lc.slide_jpegs(kit, x["kind"], st, d, stem, CARD_SCALE.get(x["kind"], 0.5))
        except (Exception, SystemExit) as e:
            _CARD_FAILED[(str(kit), stem)] = time.time()
            arrange.log(f"ideas: {x.get('id')}'s card slides couldn't be drawn ({e.__class__.__name__}: {str(e)[:120]})")
        finally:
            _CARD_MAKING.discard((str(kit), stem))

    done = (d / ".done-" ).with_name(f".{stem}.done")
    if have and done.exists():
        kq = quote(kit.name)
        return {"slides": len(have), "urls": [f"/idea-card?kit={kq}&f={quote(f.name)}" for f in have]}
    if (str(kit), stem) in _CARD_MAKING:
        return None
    if not make and time.time() - _CARD_FAILED.get((str(kit), stem), 0) < CARD_RETRY:
        return None
    _CARD_MAKING.add((str(kit), stem))

    def work_and_mark():
        work()
        try:
            if sorted(d.glob(stem + "-*.jpg")) and not _card_failed(kit, stem):
                d.mkdir(parents=True, exist_ok=True)
                done.write_text("", encoding="utf-8")
                _CARD_FAILED.pop((str(kit), stem), None)
        except OSError:
            pass
    if make:
        work_and_mark()
        return card_slides_design(kit, key, kind, design_parts)
    threading.Thread(target=work_and_mark, daemon=True).start()
    return None


def _card_failed(kit, stem):
    return (str(kit), stem) in _CARD_FAILED


def card_design(kit, x, cache=None):
    try:
        rows = (cache or {}).get("_rows")
        if rows is None:
            rows = kit_rows(kit)
            if cache is not None:
                cache["_rows"] = rows
        st = design_state(x["kind"], x["design"], rows)
        import design
        K = design.KINDS[design.STORIES if x["kind"] == "stories" else design.CAROUSEL]
    except (Exception, SystemExit):
        return None
    out = []
    for b in st.get("blocks") or []:
        if b.get("type") == "text" or b.get("n") is None or b.get("logo"):
            continue
        bd = b.get("border") if isinstance(b.get("border"), dict) else {}
        out.append({"n": b["n"], "x": b["x"], "y": b["y"], "w": b["w"], "h": b["h"],
                    "ox": b.get("ox", 0.5), "oy": b.get("oy", 0.5), "bd": bd.get("w") or 0, "bc": bd.get("color") or ""})
    return {"slides": int(st["slides"]), "bg": st.get("bg") or "#ffffff", "w": K["w"], "h": K["h"], "blocks": out}


def clip_urls(kit, clips, cache=None):
    import kit_points
    if kit_points.is_pointing(kit):
        out = []
        vids = (cache or {}).get("_vids")
        if vids is None:
            vids = kit_points.videos(kit)
            if cache is not None:
                cache["_vids"] = vids
        by = {arrange._nfc(v["name"]).casefold(): v for v in vids}
        for i, c in enumerate(clips):
            v = by.get(arrange._nfc(re.sub(r"^Footage/", "", str(c.get("video") or ""))).casefold())
            if v is not None and (v["state"] == "here" or kit_points.kept_video(kit, v["key"]) is not None):
                out.append({"u": f"/reel-video?kit={quote(kit.name)}&key={quote(v['key'])}", "s": c.get("start", 0), "e": c.get("end", 0), "i": i})
        return out
    try:
        import reel_page
        vids = (cache or {}).get("_vids")
        if vids is None:
            vids = reel_page.list_videos(kit)
            if cache is not None:
                cache["_vids"] = vids
    except (Exception, SystemExit):
        return []
    out = []
    for i, c in enumerate(clips):
        v = reel_page.video_by_name(kit, c.get("video"), vids)
        if v is not None:
            try:
                if not (v.get("facts") or {}).get("plays_as_is") and not v.get("away"):
                    reel_page.preview_state(kit, v)
            except (Exception, SystemExit):
                pass
            out.append({"u": f"/reel-video?kit={quote(kit.name)}&key={quote(v['key'])}", "s": c.get("start", 0), "e": c.get("end", 0), "i": i})
    return out


def drafts_needed(kit):
    cal = load_cal()
    on = {c.get("idea"): c for c in cal["posts"] if kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name}
    rec = load_ideas(kit)
    return [(x, on[x["id"]]) for x in rec["ideas"] if x["id"] in on and not (isinstance(x.get("draft"), dict) and x["draft"])]


def kit_state(kit):
    unread = None
    try:
        rec = load_ideas(kit)
    except Unreadable:
        rec = {"ideas": [], "batches": []}
        unread = "ideas"
    try:
        cal = load_cal()
    except Unreadable:
        cal = {"posts": []}
        unread = unread or "calendar"
    on = {c.get("idea"): c for c in cal["posts"] if kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name}
    cache = {}
    vcache = {}
    ideas = []
    for x in rec["ideas"]:
        c = on.get(x["id"])
        stage, words = stage_of(kit, x, bool(c and c.get("posted_at")), cache) if c else ("", "")
        y = {k: x.get(k) for k in ("id", "kind", "feel", "title", "why", "photos", "cover", "cover2", "film", "picked", "whole",
                                   "marks", "trend", "sound", "text", "design")}
        if x.get("clips"):
            y["clips"] = clip_urls(kit, x["clips"], vcache)
        if x.get("kind") in ("carousel", "stories") and isinstance(x.get("design"), list) and x["design"]:
            y["dcard"] = card_slides(kit, x, vcache)
        y["tag"] = KINDS.get(x["kind"], KINDS["photos"])["tag"]
        y["short"] = KINDS.get(x["kind"], KINDS["photos"])["short"]
        y["at"] = str(x.get("at") or "")[:10] if re.match(r"\d{4}-\d\d-\d\d", str(x.get("at") or "")) else ""
        y["batch"] = x.get("batch") if isinstance(x.get("batch"), int) else 0
        y["group"] = group_of(x)
        y["on"] = c["date"] if c else None
        y["stage"], y["words"] = stage, words
        if x.get("kind") == "trend":
            y["trend"] = x.get("trend") or {}
        ideas.append(y)
    picked_trends = {x["trend"].get("id"): x for x in ideas if x.get("kind") == "trend" and isinstance(x.get("trend"), dict) and (x.get("picked") or x.get("on"))}
    trends = [dict(t, picked=t["id"] in picked_trends, on=(picked_trends.get(t["id"]) or {}).get("on"),
                   seen_words=_seen_words(t.get("seen")),
                   words=t.get("words"), stage_words=(picked_trends.get(t["id"]) or {}).get("words") or "") for t in fresh_trends()]
    fresh_ids = {t["id"] for t in trends}
    trends += [dict(x["trend"], picked=True, on=None, seen_words=_seen_words(x["trend"].get("seen")), stage_words="")
               for tid, x in picked_trends.items() if tid and tid not in fresh_ids and not x.get("on")]
    t0 = today()
    asked = load_asked()
    ai = (asked.get("ideas") or {}).get(kit.name) or {}
    st_ideas = copy_state(ai, len([x for x in ideas if x.get("kind") != "trend"]) <= int(ai.get("before") or 0))
    making_ideas, copied_ideas = st_ideas == "making", st_ideas == "copied"
    at = asked.get("trends") or {}
    if not isinstance(at, dict) or at.get("kit") != kit.name:
        at = {}
    try:
        trends_at = str(load_trends().get("at") or "")
    except Unreadable:
        trends_at = ""
    st_trends = copy_state(at, trends_at == str(at.get("before") or ""))
    making_trends, copied_trends = st_trends == "making", st_trends == "copied"
    popup = False if unread == "ideas" else popup_due(kit, rec, ideas)
    ready = ready_of(kit, rec) if unread != "ideas" else None
    try:
        n_photos = len(arrange.sheet_rows(kit))
    except (Exception, SystemExit):
        n_photos = 0
    return {"ideas": ideas, "trends": trends, "week": this_computer.strftime(t0, "%b %-d"),
            "making_ideas": making_ideas, "making_trends": making_trends, "popup": popup,
            "copied_ideas": copied_ideas, "copied_trends": copied_trends,
            "ready": ready, "photo_count": n_photos, "look": look_sample(kit) if making_ideas else [],
            "big": f"{IDEAS_PAGE}?kit={quote(kit.name)}",
            "short": short_of(kit), "kit": kit.name, "today": t0.isoformat(), "unreadable": unread,
            "stamp": hashlib.sha1(json.dumps([ideas, [t["id"] for t in trends], making_ideas, making_trends, copied_ideas, copied_trends, unread, ready],
                                             default=str).encode("utf-8")).hexdigest()[:16]}


def _seen_words(day):
    try:
        return this_computer.strftime(date.fromisoformat(day), "%b %-d, %Y")
    except (TypeError, ValueError):
        return str(day or "")


POPUP_NEW_HOURS = 24


def popup_off_for_tests():
    return (os.environ.get("STUDIO_IDEAS_POPUP_FOR_TESTS") or "").strip().lower() == "off"


def popup_due(kit, rec, ideas):
    if popup_off_for_tests():
        return False
    return False
    if rec.get("popup") or [x for x in ideas if x.get("kind") != "trend"]:
        return False
    try:
        import kit as kit_mod
        krec = kit_mod.load_rec(kit)
        if krec.get("singles") is True or krec.get("vault") is True or kit_mod.is_single(krec):
            return False
        return _age_minutes(krec.get("made")) <= POPUP_NEW_HOURS * 60
    except (Exception, SystemExit):
        return False


def popup_done(kit, how):
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        if not rec.get("popup"):
            rec["popup"] = {"at": now(), "how": how}
            save_ideas(kit, rec)
    if how == "copy":
        note_asked("ideas", kit)


def pick(kit, idea_id, on=True):
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
        if x is None and idea_id.startswith("t-"):
            x = next((y for y in rec["ideas"] if y.get("kind") == "trend" and (y.get("trend") or {}).get("id") == idea_id), None)
            if x is None:
                if not on:
                    return True, None
                t = next((t for t in fresh_trends() if t["id"] == idea_id), None)
                if t is None:
                    return False, "That trend isn't fresh anymore."
                top = max([int(y["id"][1:]) for y in rec["ideas"] if re.fullmatch(r"i\d+", y["id"])] or [0]) + 1
                x = {"id": f"i{top}", "kind": "trend", "feel": "", "title": t["title"], "why": t["how"],
                     "photos": [], "cover": None, "cover2": None, "film": bool(t.get("steps")), "picked": True,
                     "at": now(), "batch": 0, "trend": t}
                rows = sorted(kit_rows(kit))
                if rows:
                    x["photos"] = rows[: min(14, len(rows))]
                rec["ideas"].append(x)
                save_ideas(kit, rec)
                return True, None
        if x is None:
            return False, "That idea isn't there anymore."
        x["picked"] = bool(on)
        save_ideas(kit, rec)
    return True, None


GET_PATHS = ("/ideas-state", "/calendar-state", "/idea-open", CALENDAR_PAGE, "/calendar-cover",
             "/put-day.js", "/put-day-state", "/made-posts", "/idea-card")
POST_PATHS = ("/ideas",)


def _json(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError):
        pass


def _redirect(handler, where):
    handler.send_response(303)
    handler.send_header("Location", where)
    handler.send_header("Content-Length", "0")
    handler.end_headers()


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site")


def _one(q, k):
    from urllib.parse import parse_qs
    v = parse_qs(q or "").get(k) or [""]
    return v[0]


def open_address(kit, idea):
    dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
    if dr.get("reel"):
        import reel_page
        code, out = reel_page.version_from_page({"op": "switch", "id": dr["reel"], "kit": kit.name})
        if code == 200:
            fill_notes(kit, dr["reel"], idea)
        k = reel_kind_of(idea) or "photos"
        return reel_page.kind_address(kit.name, k) + "&idea=" + quote(idea["id"])
    if dr.get("design"):
        return f"/design.html?kit={quote(kit.name)}&design={quote(dr['design'])}&idea={quote(idea['id'])}"
    if dr.get("stories"):
        return f"/design.html?kit={quote(kit.name)}&kind=stories&design={quote(dr['stories'])}&idea={quote(idea['id'])}"
    if dr.get("talk"):
        if isinstance(dr["talk"], str):
            import talking_rec as TR
            TR.version_op(kit, {"op": "switch", "id": dr["talk"]})
        return f"/talking.html?kit={quote(kit.name)}&idea={quote(idea['id'])}"
    return None


def open_post(kit, post):
    reel, carousel = None, False
    if post.startswith("q:"):
        try:
            import posting_queue as pq
            x = next((y for y in pq.load()["pieces"] if isinstance(y, dict) and y.get("id") == post[2:]), None)
        except (Exception, SystemExit):
            x = None
        if x is None:
            return None
        role = pq.kit_role(x)
        reel = pq.reel_version(x) if role == "reel" else None
        carousel = role == "carousel"
    else:
        c = next((y for y in load_cal()["posts"] if y["id"] == post), None)
        if c is None:
            return None
        reel, carousel = c.get("reel"), c.get("piece") == "carousel"
        if c.get("design") and c.get("piece") in ("design", "stories"):
            return f"/design.html?kit={quote(kit.name)}" + ("&kind=stories" if c["piece"] == "stories" else "") + f"&design={quote(c['design'])}"
        if c.get("talk"):
            try:
                import talking_rec as TR
                TR.version_op(kit, {"op": "switch", "id": c["talk"]})
            except (Exception, SystemExit):
                pass
            return f"/talking.html?kit={quote(kit.name)}"
    if reel:
        import reel_page
        reel_page.version_from_page({"op": "switch", "id": reel, "kit": kit.name})
        try:
            kind = reel_page.kinds_of(reel_page.load(kit)).get(reel) or "photos"
        except (Exception, SystemExit):
            kind = "photos"
        if reel in reel_page._post_reels(kit):
            return reel_page.post_address(kit.name, kind, reel)
        return reel_page.kind_address(kit.name, kind)
    if carousel:
        if plain_slides(kit):
            try:
                import design
                import kit as kit_mod
                import kit_covers
                go = kit_covers.slides_door(kit, kit_mod.carousel_files(kit), bool(design.count_worked_on(kit)))
                if go.startswith("/"):
                    return go
            except (Exception, SystemExit):
                pass
        return f"/design.html?kit={quote(kit.name)}"
    return f"/content/{quote(kit.name)}/Post%20kit.html"


def handle_get(handler, path, query):
    try:
        if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return _json(handler, {"ok": False}, 403)
        if path == CALENDAR_PAGE:
            import ideas_page
            _remind_soon()
            code = 200
            try:
                body = ideas_page.calendar_page_html(view="grid" if _one(query, "view") == "grid" else "cal",
                                                     move=_one(query, "move") or None).encode("utf-8")
            except Unreadable:
                code = 503
                body = ideas_page.calendar_unreadable_html().encode("utf-8")
            handler.send_response(code)
            handler.send_header("Content-Type", "text/html; charset=utf-8")
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            handler.wfile.write(body)
            return
        if path == "/calendar-state":
            first = _one(query, "first")
            mo = _one(query, "month")
            if mo and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", mo):
                return _json(handler, calendar_state(month=(int(mo[:4]), int(mo[5:]))))
            try:
                f = date.fromisoformat(first) if first else None
            except ValueError:
                f = None
            return _json(handler, calendar_state(f) if f else calendar_state())
        if path == "/put-day.js":
            import ideas_page
            body = ideas_page.PUTDAY_JS.encode("utf-8")
            handler.send_response(200)
            handler.send_header("Content-Type", "text/javascript; charset=utf-8")
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            handler.wfile.write(body)
            return
        if path == "/made-posts":
            return _json(handler, {"ok": True, "posts": made_posts()})
        if path == "/put-day-state":
            k = arrange.kit_by_name(_one(query, "kit"))
            if k is None:
                return _json(handler, {"ok": False}, 404)
            try:
                fst = date.fromisoformat(_one(query, "first")) if _one(query, "first") else None
                wk = int(_one(query, "weeks") or 2)
            except ValueError:
                return _json(handler, {"ok": False}, 400)
            what = _one(query, "what") or None
            stt = day_picker_state(k, reel=_one(query, "reel") or None, what=what, design=_one(query, "design") or None,
                                   stories=what == "stories", talk=_one(query, "talk") or None, first=fst, weeks=wk)
            return _json(handler, dict(stt, ok=True))
        if path == "/calendar-cover":
            pid = _one(query, "id")
            if not re.fullmatch(r"c\d{1,6}", pid or ""):
                return _json(handler, {"ok": False}, 400)
            return _json(handler, cover_choices(pid))
        if path == "/ideas-ready":
            return _json(handler, {"ok": True, "ready": ready_all()})
        if path == "/ideas-note.js":
            import ideas_page
            body = ideas_page.NOTE_JS.encode("utf-8")
            handler.send_response(200)
            handler.send_header("Content-Type", "text/javascript; charset=utf-8")
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            handler.wfile.write(body)
            return
        kit = arrange.kit_by_name(_one(query, "kit"))
        if kit is None:
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
        if path == IDEAS_PAGE:
            import ideas_page
            try:
                mark_seen(kit)
            except (Exception, SystemExit):
                pass
            body = ideas_page.big_page_html(kit).encode("utf-8")
            handler.send_response(200)
            handler.send_header("Content-Type", "text/html; charset=utf-8")
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            handler.wfile.write(body)
            return
        if path == "/idea-card":
            f = _one(query, "f")
            p_ = kit / ".kit" / CARDS / f if CARD_FILE.fullmatch(f or "") else None
            try:
                body = p_.read_bytes() if p_ is not None and p_.is_file() and not p_.is_symlink() else None
            except OSError:
                body = None
            if body is None:
                return _json(handler, {"ok": False}, 404)
            handler.send_response(200)
            handler.send_header("Content-Type", "image/jpeg")
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "private, max-age=86400")
            handler.end_headers()
            handler.wfile.write(body)
            return
        if path == "/ideas-state":
            st = kit_state(kit)
            return _json(handler, st, 503 if st.get("unreadable") == "ideas" else 200)
        if path == "/idea-open":
            if _cross_site(handler):
                return _json(handler, {"ok": False}, 403)
            post = _one(query, "post")
            if post:
                return _redirect(handler, open_post(kit, post) or CALENDAR_PAGE)
            iid = _one(query, "idea")
            idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == iid), None)
            if idea is None:
                return _redirect(handler, CALENDAR_PAGE)
            if not (isinstance(idea.get("draft"), dict) and idea["draft"]):
                ok, words = make_draft(kit, iid, by="page")
                if not ok:
                    arrange.log(f"ideas: the draft couldn't be made on open ({words})")
                idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == iid), idea)
            where = open_address(kit, idea)
            return _redirect(handler, where or CALENDAR_PAGE)
        return _json(handler, {"ok": False}, 404)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": WORDS["didnt"]}, 500)
        except (Exception, SystemExit):
            pass


ACTIONS = {"pick", "unpick", "place", "add", "move", "posted", "unposted", "off", "back", "asked", "popup", "seen",
           "reorder", "often", "cover", "remind", "put", "day"}


def handle_post(handler, path, query):
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and _cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _json(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if not isinstance(body, dict) or body.get("action") not in ACTIONS or set(body) - {"action", "kit", "id", "how", "day", "what", "ids", "moved", "onto", "n", "time", "reel", "design", "talk"}:
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        a = body["action"]
        pid = body.get("id")
        if pid is not None and (not isinstance(pid, str) or not re.fullmatch(r"(q:[^\s]{1,200}|c\d{1,6}|i\d{1,6}|t-[a-z0-9-]{1,40})", pid)):
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if a == "popup":
            kit = arrange.kit_by_name(body.get("kit"))
            if kit is None or body.get("how") not in ("copy", "mine"):
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            popup_done(kit, body["how"])
            return _json(handler, {"ok": True})
        if a == "seen":
            kit = arrange.kit_by_name(body.get("kit"))
            if kit is None:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
            mark_seen(kit)
            return _json(handler, {"ok": True})
        if a == "asked":
            what = body.get("what")
            if what not in ("drafts", "ideas", "trends"):
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            kit = arrange.kit_by_name(body.get("kit")) if what != "trends" or body.get("kit") else None
            if what != "trends" and kit is None:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
            note_asked(what, kit)
            return _json(handler, {"ok": True})
        if a == "day":
            ok, why = day_hint(body.get("day"), body.get("what"))
            return _json(handler, {"ok": ok, "words": why}, 200 if ok else 409)
        if a == "often":
            ok, why = set_often(body.get("how"))
            return _json(handler, {"ok": ok, "words": why, "cal": calendar_state()}, 200 if ok else 409)
        if a == "reorder":
            ids = body.get("ids")
            if not isinstance(ids, list) or len(ids) > 400:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            mv, onto = body.get("moved"), body.get("onto")
            ok, why = reorder(ids, mv if isinstance(mv, str) else None, onto if isinstance(onto, str) else None)
            return _json(handler, {"ok": ok, "words": why, "cal": calendar_state()}, 200 if ok else 409)
        if a in ("cover", "remind"):
            if not pid or not re.fullmatch(r"c\d{1,6}", pid):
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            ok, why = set_cover(pid, body.get("n")) if a == "cover" else set_remind(pid, body.get("time"))
            return _json(handler, {"ok": ok, "words": why, "cal": calendar_state()}, 200 if ok else 409)
        if a == "put":
            kit = arrange.kit_by_name(body.get("kit"))
            if kit is None:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
            c, why = put_piece(kit, reel=body.get("reel"), piece=body.get("what"), day=body.get("day"),
                               design=body.get("design"), talk=body.get("talk"))
            if c is None:
                return _json(handler, {"ok": False, "words": why}, 409)
            day = this_computer.strftime(date.fromisoformat(c["date"]), "%a, %b %-d")
            return _json(handler, {"ok": True, "day": day, "date": c["date"], "words": f"On your calendar {day}."})
        if a in ("move", "posted", "unposted", "off", "back"):
            if not pid:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if a == "move":
                ok, why = move(pid, body.get("day"))
            elif a == "off":
                title, why = take_off(pid)
                ok = title is not None
            elif a == "back":
                ok, why = put_back(pid, body.get("day"))
                ok = bool(ok)
            else:
                ok, why = set_posted(pid, a == "posted")
            return _json(handler, {"ok": ok, "words": why, "cal": calendar_state()}, 200 if ok else 409)
        kit = arrange.kit_by_name(body.get("kit"))
        if kit is None:
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
        if a in ("pick", "unpick"):
            ok, why = pick(kit, pid or "", a == "pick")
            return _json(handler, {"ok": ok, "words": why, "state": kit_state(kit)}, 200 if ok else 409)
        if a == "place":
            how = body.get("how")
            if how not in ("soon", "spread"):
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            placed, words = place(kit, how)
            first = min((d for _, d in placed), default=today())
            said = f"{words} {WORDS['on_cal_drafts']}" if placed else words
            got = {x["id"] for x, _ in placed}
            just = [c["id"] for c in load_cal()["posts"]
                    if c.get("idea") in got and kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name]
            return _json(handler, {"ok": True, "placed": len(placed), "words": words,
                                   "go": f"{CALENDAR_PAGE}?kit={quote(kit.name)}&placed={len(placed)}&said={quote(said)}"
                                         f"&first={week_start(first).isoformat()}"
                                         + (f"&just={quote(','.join(just))}" if just else "")})
        if a == "add":
            day = None
            if body.get("day") is not None:
                try:
                    day = date.fromisoformat(str(body["day"]))
                except ValueError:
                    return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
                if day < today():
                    return _json(handler, {"ok": False, "words": "That day has already gone by. Pick today or a day after it."}, 409)
            c, why = add_one(kit, pid or "", day=day)
            if c is None:
                return _json(handler, {"ok": False, "words": why}, 409)
            day = this_computer.strftime(date.fromisoformat(c["date"]), "%A, %b %-d")
            idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == pid), {})
            return _json(handler, {"ok": True, "words": WORDS["added"].format(title=idea.get("title", ""), day=day),
                                   "state": kit_state(kit)})
        return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
    except (arrange.Busy, Unreadable):
        return _json(handler, {"ok": False, "words": WORDS["didnt"]}, 409)
    except (Exception, SystemExit) as e:
        arrange.log(f"ideas: POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": WORDS["didnt"]}, 500)
        except (Exception, SystemExit):
            pass


def cmd_look(kit, notes=False):
    try:
        if not notes:
            note_started("ideas", kit)
    except (Exception, SystemExit):
        pass
    rows = arrange.sheet_rows(kit)
    clips = footage_clips(kit)
    say(f"{shown(kit)}  ({kit.name})")
    try:
        import about_you
        say("ABOUT THEM (about_you.py show):\n" + about_you.show_text())
    except (Exception, SystemExit):
        pass
    say(f"PHOTOS: {len(rows)} numbered" + ("" if rows else " (none yet: run kit.py sheet first)"))
    wide = [x["n"] for x in rows if x.get("way") == "wide"]
    if rows:
        say(f"WIDE PHOTOS: {', '.join(str(n) for n in wide) if wide else 'none'} (the rest are tall or square)")
    say(f"SHEETS: ideas.py closer \"{kit.name}\" draws every photo big, 12 to a sheet (kit.py sheet's 48 to a sheet are"
        " too small to pick a carousel from). Ideas come only from what is really in the photos."
        + (" Give it a 10-minute timeout; run again, it carries on." if len(rows) > 150 else ""))
    trouble = record_trouble(kit)
    if trouble:
        say(f"CLIPS: not known right now. {trouble}")
    else:
        say(f"CLIPS: {len(clips)}" + (": " + ", ".join(clips) if clips else " (none: no behind the scenes reel ideas from clips; a 'You could film this' idea is fine)"))
        import kit_points
        if clips and kit_points.is_pointing(kit):
            g = kit_points.check(kit, numbers=[], vnames=clips, ask_cloud=False, strict=False)
            if not g["ok"]:
                say(f"  RIGHT NOW: {g['words']} (The clips are still this shoot's, and everything else here works without them; only a"
                    " new look at the videos themselves, steady.py, waits. Say that line to them if an idea needs one.)")
    if not notes:
        try:
            rec = load_ideas(kit)
            if rec["ideas"]:
                say(f"ALREADY IN THIS POST KIT ({len(rec['ideas'])}):")
                for x in rec["ideas"]:
                    say(f"  {x['id']}  {KINDS.get(x['kind'], {}).get('tag', x['kind'])}: {x['title']}")
            g = load_given()["given"]
            others = [x for x in g if isinstance(x, dict) and x.get("kit") != kit.name]
            if others:
                say(f"GIVEN BEFORE, OTHER SHOOTS ({len(others)}; never repeat one, say it differently and point it at what THIS shoot has):")
                for x in others[-60:]:
                    say(f"  {x.get('shoot') or x.get('kit')}: {x.get('title')}")
        except Unreadable as e:
            say(f"(couldn't read {e} just now)")
        fresh = fresh_trends()
        say(f"TRENDS THIS WEEK: {len(fresh)}" + ("" if fresh else " (none saved)"))
        say("ALWAYS: the FIRST three ideas are the whole shoot, in this order: a Photo reel, a Carousel,"
            " Stories, each marked \"whole\": true (their titles are set for you). Pick and order each the shared/carousels.md and curating.md way (the most dynamic"
            " photo first, a story that flows, variety), the reel too; each opens on a DIFFERENT photo. Then the detail and side ideas.")
        say("WORDS: never assume anyone's gender: \"her little one\", \"her baby\", \"their kids\", unless the photographer has said who's who.")
        say("READY TO BE THE DRAFT (a tap on the calendar makes the draft from the idea alone, so write it finished):")
        say("  PHOTO REEL (and a behind the scenes reel's photos): the photos in the reel's order with the reel skill's marks,"
            " + Longer on about a third, - Quicker on about a quarter, never three of one in a row, quicker when the photos"
            " are alike: \"photos\": [\"12+\", 13, \"14-\", ...]")
        say("  CAROUSEL / STORIES: a \"design\" too, chosen now. Run ideas.py layouts --kind carousel and ideas.py layouts --kind"
            " stories once; fit a wide photo to a wide frame and a tall one to a tall frame; the design is made of the idea's"
            " photos, every one once: \"design\": " + CAROUSEL_EXAMPLE + ". " + CAROUSEL_MAY +
            " " + STORIES_MAY +
            " Choose and build a carousel the shared/carousels.md way, and before you save, draw every design with"
            " ideas.py proof \"" + kit.name + "\" --file <that file> and fix any cut face or seam.")
        say("  BEHIND THE SCENES / B-ROLL / VOICEOVER clips: when CLIPS above lists any, read the one sheet of their steadiest seconds"
            " (steady.py, parts/ideas.md step 2) and give the idea its \"clips\": [{\"video\": \"<file name>\", \"start\": 13.4, \"end\": 17.9}, ...],"
            f" each {CLIP_SHORTEST:g} to {CLIP_LONGEST:g} seconds that are in the video, {CLIPS_MOST} at the most. No footage look now; that comes when they open that reel and ask.")
        say("THEN: write the ideas to a file (UTF-8 JSON, the shape in parts/ideas.md) and run: ideas.py save \"" + kit.name + "\" --file <that file>")
    try:
        import photo_words
        nt = photo_words.read_notes(kit)
        pw = photo_words.read(kit)
        none = [x["n"] for x in rows if not (pw.get(str(x["n"])) or {}).get("words")]
        if nt.get("closer_at") and nt.get("about") and not none:
            say(f"NOTES (the closer look was saved {nt['closer_at'][:10]}): read these, not the photos; open a closer sheet"
                " (ideas.py closer) only to settle a close call or check a crop.")
            say(f"  ABOUT: {nt['about']}")
            say(f"  BEST: {', '.join(str(n) for n in nt.get('best') or [])}")
            say("  TWINS (keep the first, never both): " + (", ".join(f"{a} over {b}" for a, b in nt["twins"]) or "none"))
            say("  IN-BETWEEN BLINKS (leave out): " + (", ".join(str(n) for n in nt["blinks"]) or "none"))
            for x in rows:
                say(f"  {x['n']} ({x.get('way', '')}): {(pw.get(str(x['n'])) or {}).get('words', '')}")
            return 0
        say("LOOK CLOSER, once per shoot (parts/ideas.md step 2): ideas.py closer \"" + kit.name + "\" draws every photo"
            " 12 to a sheet and lists the likely twins. Read every closer sheet before choosing.")
        if nt.get("about") and nt.get("best") and not none:
            say("NOTES: this shoot already has its notes (a line for every photo, its paragraph, its best frames); add only"
                " what the closer look saw (\"twins\", \"blinks\") with photo_words.py notes.")
        else:
            say("AND THE SHOOT'S NOTES, once (parts/ideas.md step 5): photo_words.py notes \"" + kit.name + "\" --file <file>, with"
                + (f" a line for {len(none)} photo{'s' if len(none) != 1 else ''} with none ({photo_words.spans(none)})" if none else " no photo lines needed")
                + ("" if nt.get("about") else ", its paragraph") + ("" if nt.get("best") else ", its best frames")
                + ", and what the closer look saw (\"twins\": [[keep, leave out]], \"blinks\").")
    except Exception:
        pass
    return 0


def cmd_show(kit):
    rec = load_ideas(kit)
    cal = load_cal()
    on = {c.get("idea"): c for c in cal["posts"] if kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name}
    say(f"{shown(kit)}: {len(rec['ideas'])} idea{'s' if len(rec['ideas']) != 1 else ''}")
    cache = {}
    for x in rec["ideas"]:
        c = on.get(x["id"])
        st = stage_of(kit, x, bool(c and c.get("posted_at")), cache)[1] if c else ""
        say(f"  {x['id']:>4}  {'[x]' if x.get('picked') else '[ ]'}  {KINDS.get(x['kind'], {}).get('tag', x['kind'])}: {x['title']}"
            + (f"  ·  on the calendar {c['date']} ({c['id']}), {st}" if c else ""))
    return 0


def cmd_drafts(kit):
    try:
        need = drafts_needed(kit)
    except Unreadable as e:
        say(f"STOP: {e} couldn't be read just now. Try again in a moment.")
        return 1
    if not need:
        n = len(load_ideas(kit)["ideas"])
        on = any(c.get("idea") and kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name for c in load_cal()["posts"])
        if not n:
            say(f"{shown(kit)} has no ideas yet, so there is no draft to make.")
        elif not on:
            say(f"None of {shown(kit)}'s ideas {'is' if n == 1 else 'are'} on the calendar yet ({n} waiting), so there is no draft to make: they tick the ones"
                " they love on the post kit's page and press Put them on my calendar.")
        else:
            say(f"Every {shown(kit)} idea on the calendar has its draft. Nothing to make.")
        return 0
    note_started("drafts", kit)
    say(f"{len(need)} draft{'s' if len(need) != 1 else ''} to make for {shown(kit)} (each opens on the calendar as it is done):")
    for x, c in need:
        k = KINDS.get(x["kind"], {}).get("tag", x["kind"])
        say(f"  {x['id']}  {c['date']}  {k}: {x['title']}" + (f"  · feeling: {x['feel']}" if x.get("feel") else ""))
        say(f"        example photos: {x.get('marks') or ','.join(str(n) for n in x.get('photos') or [])}"
            + (f"  · layouts chosen with the idea: {', '.join(p_['layout'] for p_ in x['design'])}" if isinstance(x.get("design"), list) and x["design"] else ""))
    say("FOR EACH, by its kind (good enough to keep, never basic):")
    say("  PHOTO REEL: pick and order the photos (read the sheets; the reel skill's marks, + Longer, - Quicker), then")
    say(f"     ideas.py draft \"{kit.name}\" --idea <id> --photos \"7+,2,11-,4\"")
    say("  BEHIND THE SCENES / B-ROLL: no footage look: an idea saved with its own clips is made with them; one with none is made"
        " with its photos and waits at \"Draft · add your"
        " video\"; the reel page's own \"Look through my footage\" line is how they ask for one, when they open it.")
    say(f"     ideas.py draft \"{kit.name}\" --idea <id> --photos \"7+,2,11-\"   (B-roll: no photos; its clips come later)")
    say("  CAROUSEL / STORIES: designed with the designer's own layouts (ideas.py layouts --kind carousel|stories): choose the"
        " layouts that fit the idea and the photos, a wide photo in a wide frame, an opener that stops the scroll, variety, a closer, then")
    say(f"     ideas.py draft \"{kit.name}\" --idea <id> --design <file>   (UTF-8 JSON: {CAROUSEL_EXAMPLE})")
    say("     " + CAROUSEL_MAY + " " + STORIES_MAY)
    say("  TALKING / VOICEOVER: no order needed (they record first): ideas.py draft ... --idea <id> --photos \"the photos to lay over\".")
    return 0


def _lib_number(kit, x):
    if not isinstance(x, str) or "#" not in x:
        return x
    try:
        nums = json.loads((kit / ".kit" / "vault.json").read_text(encoding="utf-8")).get("numbers") or {}
    except (OSError, ValueError):
        return x
    m = re.fullmatch(r"(.+)#([0-9]{1,6})[+-]?", x.strip())
    n = nums.get(f"{m.group(1)}#{int(m.group(2))}") if m else None
    return n if isinstance(n, int) else x


def cmd_closer(kit, a):
    import look_closer as lc
    if a.cmd == "closer":
        note_started("ideas", kit, only_after_copy=True)
        code, lines = lc.closer(kit)
        for line in lines:
            say(line)
        if code == 0:
            say("Read every closer sheet. Then save what you saw in the shoot's notes, once (parts/describing-photos.md):"
                " the twins (which of each to keep) and the in-between blinks, so later ideas read the notes, not the photos.")
        return code
    if a.cmd == "twins":
        away, _wait, words = lc.out_of_reach(kit)
        if away:
            say(f"STOP: {words or 'Try again in a moment.'}")
            return 1
        for line in lc.twin_lines(lc.twins(kit)):
            say(line)
        return 0
    rows = kit_rows(kit)
    todo = []
    if a.file:
        try:
            data = json.loads(Path(a.file).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            say(f"STOP: couldn't read {Path(a.file).name} as JSON ({e.__class__.__name__}).")
            return 1
        items = data if isinstance(data, list) and data and isinstance(data[0], dict) and "layout" in data[0] else None
        if items is not None:
            todo.append(("stories" if a.stories else "carousel", items, "design"))
        else:
            for i, x in enumerate((data.get("ideas") if isinstance(data, dict) else None) or [], 1):
                if isinstance(x, dict) and isinstance(x.get("design"), list) and x["design"]:
                    todo.append(("stories" if kind_of(x.get("kind")) == "stories" else "carousel", x["design"], f"idea {i}"))
    elif a.idea:
        x = next((y for y in load_ideas(kit)["ideas"] if y["id"] == a.idea), None)
        if x is None or not isinstance(x.get("design"), list) or not x["design"]:
            say(f"STOP: no idea {a.idea} with a design in this post kit (ideas.py show lists them).")
            return 1
        todo.append(("stories" if kind_of(x.get("kind")) == "stories" else "carousel", x["design"], f"idea {a.idea}"))
    elif a.design:
        import design as dmod
        d = dmod.load_design(kit, a.design, dmod.STORIES if a.stories else dmod.CAROUSEL)
        if d is None:
            say(f"STOP: no {'stories set' if a.stories else 'design'} {a.design} in this post kit.")
            return 1
        todo.append(("stories" if a.stories else "carousel", d["state"], d.get("name") or a.design))
    else:
        say("STOP: proof needs --file <your ideas or design file>, --idea <id> or --design <id> (--stories for a set).")
        return 1
    if not todo:
        say("Nothing to draw: no design in that file.")
        return 1
    import look_closer as lc
    stopped = False
    for n, (kind, des, what) in enumerate(todo, 1):
        if isinstance(des, list):
            des = [dict(pt, photos=[int(x[1:]) if isinstance(x, str) and re.fullmatch(r"p[1-9][0-9]*", x) else _lib_number(kit, x)
                                     for x in pt.get("photos") or []]) if isinstance(pt, dict) else pt for pt in des]
        try:
            st = des if isinstance(des, dict) else design_state(kind, des, rows)
        except ValueError as e:
            say(f"{what}: STOP: {e}")
            stopped = True
            continue
        away, _wait, words = lc.out_of_reach(kit, {b.get("n") for b in st.get("blocks") or [] if isinstance(b, dict)})
        if away:
            say(f"{what}: STOP: {words or 'Try again in a moment.'}")
            stopped = True
            continue
        pages = lc.proof(kit, kind, st, lc.closer_dir(kit) / f"proof-{n}")
        say(f"{what} ({kind}, {st['slides']} {'stories' if kind == 'stories' else 'slides'}):")
        for pg in pages:
            say(f"  Proof: {pg}")
    if False:
        say("Look at every slide large: a face, a body or a hand cut by a frame's edge or a seam, a head too close to the edge."
            " Fix the design (another order, another photo in that frame, a full slide in place of a Four) and draw it again before you save.")
    else:
        say("Look at every slide large: a face, a body or a hand cut by a frame's edge or a seam, a head too close to the edge,"
            " the photo that should lead a stack not in the middle. Fix the design (another layout, another order,"
            " another photo in that frame) and draw it again before you save. " + CAROUSEL_MAY)
    return 1 if stopped else 0


def cmd_calendar():
    st = calendar_state(weeks=8)
    if st["away"]:
        say(st["away"])
    elif not st["posts"]:
        say("Nothing on the calendar yet.")
    for p in st["posts"]:
        say(f"  {p['date']}  {p['id']:>8}  {p['short']}: {p['title']}  ·  {p['words']}")
    return 0


def _queue_calendar_in_step():
    try:
        import posting_queue as pq
        pq.calendar_in_step()
    except (Exception, SystemExit):
        pass


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nm in ("look", "show", "drafts"):
        s = sub.add_parser(nm)
        s.add_argument("kit")
        if nm == "look":
            s.add_argument("--notes", action="store_true")
    s = sub.add_parser("save"); s.add_argument("kit"); s.add_argument("--file", required=True)
    sub.add_parser("given")
    s = sub.add_parser("trends"); s.add_argument("--file")
    s = sub.add_parser("pick"); s.add_argument("kit"); s.add_argument("id"); s.add_argument("--off", action="store_true")
    s = sub.add_parser("place"); s.add_argument("kit"); s.add_argument("--how", choices=("soon", "spread"), required=True); s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("draft"); s.add_argument("kit"); s.add_argument("--idea", required=True); s.add_argument("--photos")
    s.add_argument("--moments-file"); s.add_argument("--design"); s.add_argument("--again", action="store_true")
    s = sub.add_parser("layouts"); s.add_argument("--kind", choices=("carousel", "stories"), default="carousel")
    sub.add_parser("calendar")
    s = sub.add_parser("move"); s.add_argument("id"); s.add_argument("--to", required=True)
    s = sub.add_parser("posted"); s.add_argument("id"); s.add_argument("--off", action="store_true")
    sub.add_parser("off").add_argument("id")
    sub.add_parser("grid-sheet")
    s = sub.add_parser("grid-notes"); s.add_argument("--file")
    for nm in ("closer", "twins"):
        sub.add_parser(nm).add_argument("kit")
    s = sub.add_parser("proof"); s.add_argument("kit"); s.add_argument("--file"); s.add_argument("--idea")
    s.add_argument("--design"); s.add_argument("--stories", action="store_true")
    a = ap.parse_args()
    try:
        if a.cmd == "given":
            g = load_given()["given"]
            say(f"{len(g)} idea{'s' if len(g) != 1 else ''} given so far:")
            for x in g:
                say(f"  {str(x.get('at') or '')[:10]}  {x.get('shoot') or x.get('kit')}: {x.get('title')}")
            return 0
        if a.cmd == "trends":
            if a.file:
                try:
                    data = json.loads(Path(a.file).read_text(encoding="utf-8-sig"))
                except (OSError, ValueError) as e:
                    say(f"STOP: couldn't read {Path(a.file).name} as JSON ({e.__class__.__name__}). Nothing was saved.")
                    return 1
                ts, why = check_trends(data)
                if ts is None:
                    say(f"STOP: {why}. Nothing was saved.")
                    return 1
                with arrange.locked(home_lock()):
                    _write(HOME / TRENDS, {"found": today().isoformat(), "at": now(), "trends": ts})
                say(f"SAVED: {len(ts)} trend{'s' if len(ts) != 1 else ''} for the week of {today().isoformat()}. Every shoot's ideas page shows them under Trending ideas.")
                return 0
            note_started("trends")
            ts = fresh_trends()
            say(f"{len(ts)} fresh trend{'s' if len(ts) != 1 else ''}:" if ts else "No fresh trends saved (only the last two weeks count).")
            for t in ts:
                say(f"  {t['id']}  {t['title']}  ·  {t['sound']}  ·  seen {t['seen']} ({t['source']})")
            return 0
        if a.cmd == "calendar":
            return cmd_calendar()
        if a.cmd == "grid-sheet":
            return cmd_grid_sheet()
        if a.cmd == "grid-notes":
            if not a.file:
                ns = grid_notes()
                say(f"{len(ns)} note{'s' if len(ns) != 1 else ''} on how your grid looks:" if ns else "No notes on how your grid looks yet.")
                for x in ns:
                    say(f"  {x['title']} {x['text']}  ({', '.join(x['posts'])})")
                return 0
            try:
                data = json.loads(Path(a.file).read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as e:
                say(f"STOP: couldn't read {Path(a.file).name} as JSON ({e.__class__.__name__}). Nothing was saved.")
                return 1
            ns, why = check_grid_notes(data)
            if ns is None:
                say(f"STOP: {why}. Nothing was saved.")
                return 1
            with arrange.locked(home_lock()):
                _write(HOME / GRID_NOTES, {"at": now(), "notes": ns})
            say(f"SAVED: {len(ns)} note{'s' if len(ns) != 1 else ''} on how your grid looks. The Grid view shows them under the selected post.")
            return 0
        if a.cmd == "layouts":
            say(f"The {'stories' if a.kind == 'stories' else 'carousel'} designer's layouts (id, name, slides, photos: each frame's shape and slide, in the order photos fill them):")
            for line in layouts_text(a.kind):
                say(line)
            if a.kind != "stories":
                say(CAROUSEL_MAY + " The rest of the list is the photographer's own to pick in the designer.")
                say("A design is a list of these in slide order, each with exactly as many photos as it has frames: " + CAROUSEL_EXAMPLE + ". "
                    "Open on the photo that stops the scroll, end on a closer.")
                return 0
            say(STORIES_MAY + " The rest of the list is the photographer's own to pick in the designer.")
            say("A design is a list of these in slide order, each with exactly as many photos as it has frames: " + STORIES_EXAMPLE + ". "
                "Put a wide photo in a wide frame and a tall one in a tall frame; open on the photo that stops the scroll, end on a closer.")
            return 0
        if a.cmd == "move":
            ok, why = move(a.id, a.to)
            say(f"Moved {a.id} to {a.to}." if ok else f"STOP: {why}")
            if ok:
                _queue_calendar_in_step()
            return 0 if ok else 1
        if a.cmd == "posted":
            ok, why = set_posted(a.id, not a.off)
            say((f"{a.id}: posted." if not a.off else f"{a.id}: not posted.") if ok else f"STOP: {why}")
            if ok:
                _queue_calendar_in_step()
            return 0 if ok else 1
        if a.cmd == "off":
            title, why = take_off(a.id)
            say(f"Off the calendar: {title}. It's still in its post kit." if title else f"STOP: {why}")
            if title:
                _queue_calendar_in_step()
            return 0 if title else 1
        kit = kit_by_words(a.kit)
        if kit is None:
            say(f"STOP: no post kit matches \"{a.kit}\" (posts.py list names them).")
            return 1
        if a.cmd == "look":
            return cmd_look(kit, a.notes)
        if a.cmd == "show":
            return cmd_show(kit)
        if a.cmd == "drafts":
            return cmd_drafts(kit)
        if a.cmd in ("closer", "twins", "proof"):
            return cmd_closer(kit, a)
        if a.cmd == "save":
            code, words = save_from_file(kit, a.file)
            say(words)
            return code
        if a.cmd == "pick":
            ok, why = pick(kit, a.id, not a.off)
            say(("Picked." if not a.off else "Not picked.") if ok else f"STOP: {why}")
            return 0 if ok else 1
        if a.cmd == "place":
            placed, words = place(kit, a.how, dry=a.dry_run)
            for x, d in placed:
                say(f"  {d.isoformat()}  {KINDS[x['kind']]['short']}: {x['title']}")
            say(("DRY RUN, nothing saved: " if a.dry_run else "PLACED: ") + words if placed else "Nothing picked that isn't on the calendar already.")
            return 0
        if a.cmd == "draft":
            ok, words = make_draft(kit, a.idea, a.photos, moments_file=a.moments_file, layout=a.design, again=a.again)
            say(words if ok else f"STOP: {words.rstrip('.')}. Nothing was changed.")
            return 0 if ok else 1
    except Unreadable as e:
        say(f"STOP: {e} couldn't be read just now. Nothing was changed; try again in a moment.")
        return 1
    except (arrange.Busy, OSError) as e:
        say(f"STOP: that couldn't be saved just now ({e.__class__.__name__}). Try again in a moment.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
