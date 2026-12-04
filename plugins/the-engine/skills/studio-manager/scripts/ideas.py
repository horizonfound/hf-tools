#!/usr/bin/env python3
"""Ideas for this shoot, trending right now, and the posting calendar (Nicole's v38 section 5, Dec 2, 2026).

A photographer opens a post kit and asks for ideas ("Give me ideas for Katie"). Claude looks at everything in the
kit (the numbered sheets, the clips) and writes as many ideas as the shoot really allows; this file checks them and
keeps them. The post kit page shows them as cards ("Ideas for this shoot"), with this week's trends under them.
They tick the ones they love, press "Put them on my calendar", and the picked ones are placed on the posting
calendar (the posting queue page's Calendar tab) in the next 2 to 3 weeks, around what is already planned. Then
drafts: Claude picks and orders the photos for each ("Make drafts of my Katie ideas"), each draft is a real reel
(a new reel in the kit, its pick saved the kit.py way) or a real carousel or set of stories in its designer, and
a calendar post opens the real page with its draft. Nothing is ever posted or sent, and no words are written:
no captions, no hooks (Nicole: "I would rather just create the content for them").

    python3 ideas.py look "katie"                     what Claude needs before writing ideas: the photos, the clips,
                                                      the sheets, the ideas already given (never the same twice)
    python3 ideas.py save "katie" --file ideas.json   Claude's ideas, checked line by line first: one wrong line and
                                                      nothing is saved. The version before is kept beside it
    python3 ideas.py show "katie"                     the kit's ideas: picked or not, on the calendar or not, drafts
    python3 ideas.py given                            every idea already given to this photographer, every shoot
    python3 ideas.py trends [--file trends.json]      this week's trends (from web searches, the last 1 to 2 weeks)
    python3 ideas.py pick "katie" <idea id> [--off]   tick or untick an idea (the page does this too)
    python3 ideas.py place "katie" --how soon|spread [--dry-run]
                                                      put the picked ideas on the calendar (the page's button)
    python3 ideas.py drafts "katie"                   "Make drafts of my Katie ideas": the calendar's posts from this
                                                      kit that have no draft yet, each with its example photos
    python3 ideas.py draft "katie" --idea i3 [--photos "7+,2,11-,4"]
                                                      make one draft: Claude's order of photos for that idea (a reel
                                                      takes the reel marks, + Longer, - Quicker). No --photos: the
                                                      idea's own example photos, in their order
    python3 ideas.py calendar                         every post on the calendar, by day, with its stage
    python3 ideas.py move <post id> --to 2026-12-09   move a post to another day (the page's drag)
    python3 ideas.py posted <post id> [--off]         the tick on a calendar post (and the posting queue's own
                                                      posted / unposted, when it is a queue post)

Records (<kit> a shoot's folder in Your Content; <studio> is STUDIO_HOME, ~/.studio unless set):
  <kit>/.kit/ideas.json        {"v": 1, "ideas": [{id, kind, feel, title, why, photos, cover, cover2, film, picked,
                               at, batch, draft?, trend?}], "batches": [{n, at, count}]}. The version before beside it
                               (ideas.prev.json). A trend picked in this kit is kept here as an idea of kind "trend"
                               with what the trend said (so a calendar post keeps its words when the week's trends
                               change). "draft" says what the draft is: {"reel": "v4"} | {"design": "d..."} |
                               {"stories": "d..."} | {"talk": true}, with when it was made and by whom.
  <studio>/ideas-given.json    {"given": [{title, kind, kit, at}]}: every idea ever saved for this photographer, so
                               none is given twice (save refuses a title already given)
  <studio>/trends.json         {"found": day, "trends": [...]}: this week's trends (trends.prev.json beside it)
  <studio>/calendar.json       {"v": 1, "posts": [{id, kit (the folder), idea, date, added, by, posted_at?}]}: the
                               posting calendar's own posts. A post of the posting queue (a reel or carousel that is
                               ready to post) is shown on the calendar by its own date from posting.json; moving one
                               there moves its date in the queue, so the calendar and the grid are one plan.
  Every record is written whole, under a lock (arrange.locked), with the version before kept.
"""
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
import arrange  # noqa: E402
import this_computer  # noqa: E402

HOME = arrange.HOME
GIVEN = "ideas-given.json"
TRENDS = "trends.json"
CALENDAR = "calendar.json"
ASKED = "ideas-asked.json"         # when a line was copied ("Give me ideas", "Make drafts", "What's trending"): the "being made" sign
MAKING_MINUTES = 10                # Nicole, Dec 2: after about 10 minutes with nothing back, the sign quietly goes away
STALLED_HOURS = 24                 # ...and the quiet "paste the line" line over the calendar shows for a day at most
RECORD = "ideas.json"
CALENDAR_PAGE = "/calendar"          # Your posting calendar, its own page (Nicole, Dec 2: "Yes, its own page")
POST_CAP = 65536

# What an idea can be, in the words the photographer sees (the card's first tag, the calendar's kind line). Claude
# writes the kind in any of these words; it is kept as the short code.
KINDS = {
    "photos": {"tag": "Photo reel", "short": "Reel", "group": "reel", "reel": "photos"},
    "bts": {"tag": "Behind the scenes reel", "short": "Reel · behind the scenes", "group": "reel", "reel": "bts"},
    "broll": {"tag": "B-roll reel", "short": "Reel · B-roll", "group": "reel", "reel": "broll"},
    "talk": {"tag": "Talking reel", "short": "Reel · talking", "group": "reel", "reel": None},
    "voice": {"tag": "Voiceover reel", "short": "Reel · voiceover", "group": "reel", "reel": None},   # Nicole, Dec 2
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
COLORS = {"reel": "#D9603A", "carousel": "#3F6E8C", "stories": "#C26A8D", "trend": "#B8892B"}   # Nicole's key
FILM_START = "You could film this"
RECORD_START = "You could record this"      # a voiceover (Nicole, Dec 2): they record their voice, the shoot covers it
TITLE_MOST, WHY_MOST, FEEL_MOST = 90, 700, 40
PHOTOS_MOST = {"carousel": 20, "stories": 40}          # Instagram's carousel, a set of stories (design.py's limits)
REEL_PHOTOS_MOST = 40                                   # reel_page.MAX_PICKS
TREND_FRESH_DAYS = 14                                   # Nicole: "only from the last week or two"
IDEA_FIELDS = {"kind", "feel", "title", "why", "photos", "cover", "cover2", "film", "whole"}
WHOLE_KINDS = ("photos", "carousel", "stories")   # Nicole, Dec 2: always the whole shoot as a reel, a carousel and stories
TREND_FIELDS = {"title", "what", "sound", "how", "make", "words", "getsound", "steps", "lasts", "source", "url", "seen"}
NO_WORDS_FIELDS = {"caption", "captions", "hook", "hooks", "hashtag", "hashtags", "words_on_post", "cta"}

# The feeling sets the reel's vibe (Nicole's round 7): quick and playful -> On every beat; light, sunny, real -> A
# little of everything; slow and emotional -> Calm; a year recap -> Build. The first rule that matches wins.
VIBE_RULES = (
    ("build", ("year", "recap", "month by month", "every month", "12 months")),
    ("calm", ("slow", "emotional", "soft", "quiet", "calm", "tender", "dreamy", "gentle", "moody")),
    ("beat", ("quick", "playful", "punchy", "fast", "energetic", "upbeat", "fun", "hype", "lively")),
    ("mixed", ("light", "sunny", "real", "easy", "sweet", "warm", "bouncy", "clean", "joyful", "cozy")),
)

WORDS = {
    # the post kit page (her mock-up, round 7, word for word where it has them)
    "h_ideas": "Ideas for {short}'s shoot",
    "h_a": "Ideas for", "h_b": "{short}.",
    "trend_a": "Trending", "trend_b": "right now.",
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
    # the pop-up when a post kit is first made, and the card at the top of the post kit page (Nicole, Dec 3)
    "kp_ok": "\u2713 {short}'s post kit is ready",
    "kp_h_a": "Want ideas for what to", "kp_h_b": "post from this shoot?",
    "kp_say": "I'll look through all of your content and come up with ideas catered to what you shot. Copy this into the chat:",
    "kp_said": "Paste it in the chat, and your ideas show up on this page, under Reels, Carousel and Stories.",   # ours (v38 fix): they sit under the cards now (§16)
    "unread": "Your ideas couldn't be read just now. Try again in a moment.",   # ours (v38 fix)
    "copy_by_hand": "Press Command-C (Ctrl-C on a PC) to copy it.",   # ours (v38 fix)
    "kp_mine_b": "I'll create the posts myself", "kp_mine_s": "Make your reels, carousels and stories right from this page.",
    "ak_eyebrow": "Ideas for this shoot",
    # the condensed list under the cards (Nicole, Dec 3: "it should be on the bottom... and condensed")
    "ic_h": "{n} ideas", "ic_h1": "1 idea", "ic_from": "from {short}",
    "ic_sub": "{n} are on your posting calendar. Tick more to add them.", "ic_sub1": "1 is on your posting calendar. Tick more to add it.",
    "ic_sub0": "Tick the ones you love, and I'll put them on your posting calendar.",
    "ic_cal": "Open my calendar \u2192",
    "ic_all": "Show all {n} ideas", "ic_fewer": "Show fewer",
    "on_cal_short": "On your calendar \u00b7 {day}",
    "whole_tag": "The whole shoot", "pick_it": "Pick it",
    "tr_h": "Trending this week", "tr_see": "See how to make them", "tr_hide": "Hide how to make them",
    "tr_own": "{what} \u00b7 your own audio",
    "tr_none_short": "Nothing found yet this week.", "tr_copy": "Copy \u201cWhat's trending right now?\u201d",
    "ak_note": "The ideas show up right here. The ones you pick go on your posting calendar.",
    "making_trends": "Looking for this week's trends…",
    "on_cal": "On your calendar · {day}",
    "trend_h": "Trending right now",
    "trend_note": "Found online for the week of {week}. Tap one to add it to your calendar with your ideas. Trends change every week or two, so these are only here while they're fresh.",
    "trend_none": "Want to know what's trending this week? Copy this into the chat and I'll look.",
    "trend_line": "What's trending right now?",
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
    "cal_link": "See my posting calendar →",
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
    """The shoot's name for the page's lines, whole, as the Assistant shows it (Nicole, Dec 3: "Lex Lily Film", never a first
    name like "Lex" and never the folder's "New shoot")."""
    return shown(kit)


def shown(kit):
    try:
        import kit as kit_mod
        return kit_mod.shown_name(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        return re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", kit.name)


# ---------- reading and writing records, whole, with the version before kept ----------

def _damaged(d, empty):  # ours (v38 fix)
    """ours (v38 fix) Is this what a record file held a damaged record? Not a {...}, or a list of the record's that isn't a list."""
    if not isinstance(d, dict):  # ours (v38 fix)
        return True  # ours (v38 fix)
    return any(isinstance(v, list) and k in d and not isinstance(d[k], list) for k, v in empty.items())  # ours (v38 fix)


def _parse(raw, empty):  # ours (v38 fix)
    """ours (v38 fix) The record in these bytes, or None when they are no record (damaged)."""
    try:  # ours (v38 fix)
        d = json.loads(raw.decode("utf-8"))  # ours (v38 fix)
    except (ValueError, UnicodeDecodeError):  # ours (v38 fix)
        return None  # ours (v38 fix)
    return None if _damaged(d, empty) else d  # ours (v38 fix)


_SAID_DAMAGED = set()  # ours (v38 fix): each damaged record is said once in a program


def _read(path, empty):
    """A record, whole. (v38 fix, ours) Gone: the empty record. There but not readable at this moment (a refusal, a drive
    hiccup, another program holding it on a PC): Unreadable, and the caller says to try again in a moment; never taken for
    an empty one. There and DAMAGED (not JSON, not a {...}, a list of its that isn't a list): set aside whole beside it
    as <name>.damaged-<date>.json (never deleted), and the version before (<name>.prev.json) put back in its place and
    used, said once; with no good version before, the record starts empty, the damaged file kept all the same."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return copy.deepcopy(empty)
    except OSError as e:
        raise Unreadable(path.name) from e
    d = _parse(raw, empty)
    if d is not None:
        return d
    return _recover(path, raw, empty)  # ours (v38 fix)


def _recover(path, raw, empty):  # ours (v38 fix)
    """ours (v38 fix) A damaged record: kept beside it under a dated name, the version before put back and used (as vault.py
    does with a damaged vault.json). Raises Unreadable only when the version before can't be READ right now."""
    prev = path.with_name(path.stem + ".prev.json")  # ours (v38 fix)
    try:  # ours (v38 fix)
        before = prev.read_bytes()  # ours (v38 fix)
    except FileNotFoundError:  # ours (v38 fix)
        before = None  # ours (v38 fix)
    except OSError as e:  # ours (v38 fix): the one good copy can't be read this moment: wait, change nothing
        raise Unreadable(path.name) from e  # ours (v38 fix)
    good = _parse(before, empty) if before is not None else None  # ours (v38 fix)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"  # ours (v38 fix)
    kept = None  # ours (v38 fix)
    try:  # ours (v38 fix)
        tmp = path.with_name(f".{path.stem}.damaged-{stamp}.{threading.get_ident()}.tmp")  # ours (v38 fix)
        tmp.write_bytes(raw)  # ours (v38 fix)
        for i in range(1, 100):  # ours (v38 fix): never over one already kept
            name = f"{path.stem}.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json"  # ours (v38 fix)
            if this_computer.rename_new(tmp, path.with_name(name)):  # ours (v38 fix)
                kept = name  # ours (v38 fix)
                break  # ours (v38 fix)
        else:  # ours (v38 fix)
            tmp.unlink()  # ours (v38 fix): our own scratch copy
    except OSError as e:  # ours (v38 fix): it couldn't be kept aside: nothing is put in its place
        raise Unreadable(path.name) from e  # ours (v38 fix)
    if kept is None:  # ours (v38 fix): no name for the kept copy could be made: the damaged bytes are not kept, so the
        raise Unreadable(path.name)  # ours (v38 fix): record is left exactly as it is, never replaced
    try:  # ours (v38 fix): what was damaged is replaced only if it is still exactly that (a writer may have saved since)
        if path.read_bytes() == raw:  # ours (v38 fix)
            body = before if good is not None else json.dumps(copy.deepcopy(empty), indent=1, ensure_ascii=False).encode("utf-8")  # ours (v38 fix)
            tmp2 = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")  # ours (v38 fix)
            tmp2.write_bytes(body)  # ours (v38 fix)
            this_computer.replace(tmp2, path)  # ours (v38 fix)
    except OSError:  # ours (v38 fix): the kept copy is there; the next read tries again
        pass  # ours (v38 fix)
    key = (str(path), kept)  # ours (v38 fix)
    if key not in _SAID_DAMAGED:  # ours (v38 fix)
        _SAID_DAMAGED.add(key)  # ours (v38 fix)
        line = (f"(The record {path.name} was damaged, so the version before it was used. The damaged file is kept beside it as {kept}.)"  # ours (v38 fix)
                if good is not None else  # ours (v38 fix)
                f"(The record {path.name} was damaged and there was no good version before it, so it starts again empty. The damaged file is kept beside it as {kept}.)")  # ours (v38 fix)
        say(line)  # ours (v38 fix)
        try:  # ours (v38 fix)
            arrange.log("ideas: " + line)  # ours (v38 fix)
        except Exception:  # noqa: BLE001  # ours (v38 fix)
            pass  # ours (v38 fix)
    return good if good is not None else copy.deepcopy(empty)  # ours (v38 fix)


class Unreadable(Exception):
    pass


def _same_record(old, new):
    """ours (v38 fix): the same record apart from when it was last written ("updated")."""
    try:
        a = {k: v for k, v in old.items() if k != "updated"}
        b = json.loads(json.dumps({k: v for k, v in new.items() if k != "updated"}, ensure_ascii=False))
        return a == b
    except (TypeError, ValueError, AttributeError):
        return False


def _write(path, obj):
    """Whole or not at all; the version that was there is kept beside it as <name>.prev.json. (v38 fix, ours) A record
    that is the same as the one there, apart from "updated", is not written at all, so the version before stays."""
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
        if _parse(was, {}) is not None:          # ours (v38 fix): only a record that reads as one becomes the version before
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


def norm_title(t):
    t = unicodedata.normalize("NFKD", str(t or "")).casefold()
    t = re.sub(r"^you could (film|record) this\s*[:\-–—]?\s*", "", t)   # (v38 fix: "record" too, a voiceover's)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def kit_rows(kit):
    return {x["n"]: x for x in arrange.sheet_rows(kit)}


def kit_by_words(words):
    """A kit from the chat's few words (kit.py's own finder), or None with a line said."""
    import kit as kit_mod
    try:
        return kit_mod.find_kit(words)
    except SystemExit:
        return None


def footage_clips(kit):
    """The kit's own clips (its Footage folder), by name: what an idea may lean on."""
    out = []
    d = kit / "Footage"
    try:
        for f in sorted(d.iterdir()):
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in (".mov", ".mp4", ".m4v"):
                out.append(f.name)
    except OSError:
        pass
    return out


# ---------- checking Claude's ideas ----------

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
    """One idea as Claude wrote it -> the idea as kept, or ValueError(why). Never writes."""
    if not isinstance(x, dict):
        raise ValueError("each idea is a {...} with kind, feel, title, why and photos")
    nowords = set(k.casefold() for k in x) & NO_WORDS_FIELDS
    if nowords:
        raise ValueError(f"\"{sorted(nowords)[0]}\": no captions, hooks or hashtags are ever written (Nicole, Dec 1)")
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
    ph = x.get("photos")
    if not isinstance(ph, list) or not ph or not all(type(n) is int for n in ph):
        raise ValueError("photos is a list of the photos' numbers on the kit's sheet, like [2, 12, 17]")
    if len(set(ph)) != len(ph):
        raise ValueError("a photo is in photos twice")
    bad = [n for n in ph if n not in rows]
    if bad:
        raise ValueError(f"there's no photo numbered {bad[0]} on this shoot's sheet (it has {len(rows)})")
    most = PHOTOS_MOST.get(kind, REEL_PHOTOS_MOST)
    if len(ph) > most:
        raise ValueError(f"{len(ph)} photos; a {KINDS[kind]['tag'].lower()} takes {most} at the most")
    cover = x.get("cover")
    cover2 = x.get("cover2")
    for c, nm in ((cover, "cover"), (cover2, "cover2")):
        if c is not None and (type(c) is not int or c not in rows):
            raise ValueError(f"{nm} must be one photo's number on the sheet")
    if cover is None and not film:
        cover = ph[0]
    key = norm_title(title)
    if key in given_titles:
        raise ValueError(f"\"{title}\" was already given to this photographer ({given_titles[key]}). Never the same idea twice: write a different one")
    if key in seen_titles:
        raise ValueError(f"\"{title}\" is in this file twice")
    seen_titles.add(key)
    whole = bool(x.get("whole"))
    if whole and kind not in WHOLE_KINDS:
        raise ValueError("whole (the whole shoot, told in full) is for a Photo reel, a Carousel or Stories")
    return {"kind": kind, "feel": feel, "title": title, "why": why, "photos": ph, "cover": None if film else cover,
            "cover2": cover2 if not film else None, "film": film, "whole": whole}


def check_file(kit, data):
    """Every idea checked before anything is written: ([ideas as kept], None) or (None, "line N: why")."""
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
    for x in load_ideas(kit)["ideas"]:          # ours (v38 fix): this kit's own ideas count too, whatever the list above says
        if x.get("title"):
            given.setdefault(norm_title(x["title"]), f"{shown(kit)}, {str(x.get('at') or '')[:10]}")
    clips = footage_clips(kit)
    seen, out = set(), []
    for i, x in enumerate(data["ideas"], 1):
        try:
            y = check_idea(x, rows, given, seen)
        except ValueError as e:
            return None, f"idea {i}: {e}"
        if y["kind"] in ("bts", "broll") and not y["film"] and not clips:
            # ours (v38 fix): a reel made of the shoot's clips, in a kit with no clips
            return None, (f"idea {i}: this shoot has no clips, so a {KINDS[y['kind']]['tag'].lower()} can't be made from them."
                          " Make it a \"You could film this\" idea (\"film\": true), or another kind")
        out.append(y)
    return out, None


def save_from_file(kit, path):
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
        data = json.loads(raw)
    except (OSError, ValueError) as e:
        return 1, f"STOP: couldn't read {Path(path).name} as JSON ({e.__class__.__name__}). Nothing was saved."
    ideas, why = check_file(kit, data)
    if ideas is None:
        return 1, f"STOP: {why}. Nothing was saved."
    in_kit = False
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            n = max([int(b.get("n") or 0) for b in rec["batches"]] or [0]) + 1
            top = max([int(x["id"][1:]) for x in rec["ideas"] if re.fullmatch(r"i\d+", x["id"])] or [0])
            at = now()
            for k, x in enumerate(ideas, 1):
                x.update(id=f"i{top + k}", picked=False, at=at, batch=n)
                rec["ideas"].append(x)
            rec["batches"].append({"n": n, "at": at, "count": len(ideas)})
            save_ideas(kit, rec)
            in_kit = True
        with arrange.locked(home_lock()):
            g = load_given()
            for x in ideas:
                g["given"].append({"title": x["title"], "kind": x["kind"], "kit": kit.name, "shoot": shown(kit), "at": at})
            _write(HOME / GIVEN, g)
    except (Unreadable, arrange.Busy, OSError) as e:
        # ours (v38 fix): what was and wasn't saved, said plainly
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
        have = {x["kind"] for x in load_ideas(kit)["ideas"] if x.get("whole")}
    except Unreadable:
        have = set()
    missing = [KINDS[k]["tag"] for k in WHOLE_KINDS if k not in have]
    warn = ("\nWARNING: the whole shoot, told in full, is missing as: " + ", ".join(missing)
            + " (Nicole, Dec 2: every shoot always has the full story as a Photo reel, a Carousel and Stories, marked \"whole\": true,"
              " besides the detail ideas). Add them with another save.") if missing else ""
    return 0, (f"SAVED: {len(ideas)} idea{'s' if len(ideas) != 1 else ''} for {shown(kit)} ("
               + ", ".join(f"{v} {k.lower()}{'s' if v != 1 and not k.endswith('s') else ''}" for k, v in kinds.items())
               + "). The post kit page shows them within a few seconds. The version before is kept beside them." + warn)


# ---------- trends ----------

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
                raise ValueError(f"unknown field \"{sorted(extra)[0]}\" (no example photos on a trend: Nicole)")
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


# ---------- the feeling: the vibe and what to look for in a song ----------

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


# ---------- "being made" (Nicole, Dec 2: "something that shows that it's getting made... like a loading icon") ----------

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
    """A page's Copy on one of the lines to paste: the moment, kept on the server (so a reload keeps showing the sign), with
    what was there before (the posts waiting for a draft; how many ideas; when the trends were found)."""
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
        else:
            return False
        _write(HOME / ASKED, d)
    return True


def drafts_making(posts, asked=None):
    """{post id: True} for posts whose draft is being made right now, and the lines over the calendar: per shoot, "making"
    (n of m done) while it is under MAKING_MINUTES, "stalled" after, for a day, when some never came back."""
    asked = asked if asked is not None else load_asked()
    making, lines = {}, []
    for kit_name, a in (asked.get("drafts") or {}).items():
        age = _age_minutes(a.get("at"))
        ids = [i for i in a.get("ids") or [] if isinstance(i, str)]
        mine = [p for p in posts if p["id"] in ids]
        if not mine or age > STALLED_HOURS * 60:
            continue
        done = len([p for p in mine if p["stage"] != "idea"])
        if done >= len(mine):
            continue
        shoot = mine[0].get("shoot") or kit_name
        if age <= MAKING_MINUTES:
            for p in mine:
                if p["stage"] == "idea":
                    making[p["id"]] = True
            lines.append({"kit": kit_name, "shoot": shoot, "state": "making", "done": done, "total": len(mine)})
        else:
            lines.append({"kit": kit_name, "shoot": shoot, "state": "stalled", "done": done, "total": len(mine)})
    return making, lines


# ---------- the calendar ----------

def holidays(y):
    """The days a small pill shows on (US: Nicole's), for one year."""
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


def queue_posts():
    """The posting queue's posts that have a day: ready to post (green, its date) and posted (the day it was
    marked posted), as calendar posts. Never raises: a queue that can't be read gives none."""
    try:
        import posting_queue as pq
        p = pq.load()
        pq.schedule(p)
    except (Exception, SystemExit):  # noqa: BLE001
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
                    "thumb": ("/" + x["thumb"]) if isinstance(x.get("thumb"), str) and x["thumb"] else None})
    return out


def _role(x):
    try:
        import posting_queue as pq
        return pq.kit_role(x)
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


def _reel_version(x):
    try:
        import posting_queue as pq
        return pq.reel_version(x) if pq.kit_role(x) == "reel" else None
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def kit_dir_of(post):
    k = post.get("kit")
    if not isinstance(k, str) or not k:
        return None
    return arrange.kit_by_name(re.split(r"[\\/]", k.rstrip("\\/"))[-1])


def _reels_of(kit, cache):
    if kit.name not in cache:
        try:
            import reel_page
            rec = reel_page.load(kit)
            out = {}
            for r in reel_page.reels_for_kit(kit):
                view = reel_page.as_reel(rec, r["id"]) if isinstance(rec, dict) else {}   # (v38 fix) that reel as if open
                saved = (view.get("saved") or {}) if isinstance(view.get("saved"), dict) else {}
                sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else {}
                # ours (v38 fix): clips when any of its chosen lists has one, or the reel itself holds clips, open or not
                clips = any(isinstance(v, list) and v for v in sel.values()) or bool(reel_page.moments_of(view))
                out[r["id"]] = dict(r, song=bool(saved.get("song")), clips=clips)
            cache[kit.name] = out
        except (Exception, SystemExit):  # noqa: BLE001
            cache[kit.name] = {}
    return cache[kit.name]


def design_saved(kit, did, stories=False):
    """Has a set of slides (stories) been saved from this design? Its sets' records say "done"."""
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


def design_there(kit, did, stories=False):
    return (kit / ".kit" / ("story-designs" if stories else "designs") / f"{did}.json").is_file()


def stage_of(kit, idea, posted=False, cache=None):
    """("idea" | "draft" | "ready" | "posted", the words under its title). Her stages: Not made yet, Draft · add
    your song / Draft · add your video / Draft · ready to finish, Ready to post, Posted."""
    cache = {} if cache is None else cache
    if posted:
        return "posted", "Posted"
    dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
    g = group_of(idea)
    if dr.get("reel"):
        r = _reels_of(kit, cache).get(dr["reel"])
        if r is None:
            return "idea", "Not made yet"
        if r.get("made"):
            return "ready", "Ready to post"
        if needs_video(idea) and not new_clip_since(kit, dr.get("at")):
            return "draft", "Draft · add your video"
        if idea.get("kind") in CLIP_KINDS and not r.get("clips"):
            return "draft", "Draft · add your video"     # ours (v38 fix): a reel made of clips, with none in it
        if not r.get("song"):
            return "draft", "Draft · add your song"
        return "draft", "Draft · ready to finish"
    if dr.get("design") or dr.get("stories"):
        stories = bool(dr.get("stories"))
        did = dr.get("stories") or dr.get("design")
        if not design_there(kit, did, stories):
            return "idea", "Not made yet"
        if design_saved(kit, did, stories):
            return "ready", "Ready to post"
        return "draft", "Draft · ready to finish"
    if dr.get("talk"):
        t = _talk_reel(kit, dr["talk"]) if isinstance(dr["talk"], str) else None
        if t is None:
            return "idea", "Not made yet"
        if t["made"]:
            return "ready", "Ready to post"
        if not t["video"]:
            return "draft", "Draft · add your voice" if idea.get("kind") == "voice" else "Draft · add your video"
        return "draft", "Draft · ready to finish"
    return "idea", "Not made yet"


def new_clip_since(kit, when):
    """Has a clip been added to the post kit (its Footage folder) since the draft was made? An idea to film needs
    the video they filmed for it; the clips the shoot already had don't count."""
    try:
        t = datetime.fromisoformat(str(when)).timestamp() if when else 0
    except ValueError:
        t = 0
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
    """{video: has a video, made: made in CapCut} for one of the kit's talking reels, or None when it isn't there."""
    try:
        import talking_rec
        if vid not in {v["id"] for v in talking_rec.reel_info(kit)["versions"]}:
            return None
        t = talking_rec.load(kit, reel=vid)
        made = [m for m in (t.get("made") if isinstance(t.get("made"), list) else [])
                if isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"]]
        return {"video": bool(t.get("video")), "made": bool(made)}
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def _thumb(kit, n, size="s"):
    return f"/kit-photo?kit={quote(kit.name)}&n={int(n)}&size={size}"


def calendar_state(first=None, weeks=6):
    """Everything the Calendar tab draws: the days (from the Monday of this week, or `first`), holidays, the calendar's
    own posts with their stages, and the posting queue's posts that have a day. Reads only."""
    t0 = today()
    first = first or (t0 - timedelta(days=t0.weekday()))
    first = first - timedelta(days=first.weekday())     # (v38 fix) ?first= is always its week's Monday
    last = first + timedelta(days=weeks * 7 - 1)
    cal = load_cal()
    qs = queue_posts()
    cache, ideas_of, posts = {}, {}, []
    linked = set()
    for c in cal["posts"]:
        kit = kit_dir_of(c)
        if kit is None:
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
        if q is not None:
            linked.add(q["qid"])
        posted = bool(c.get("posted_at")) or (q is not None and q["status"] == "posted")
        stage, words = stage_of(kit, idea, posted, cache)
        g = group_of(idea)
        is_trend = idea.get("kind") == "trend"
        thumb = None if idea.get("film") and not is_trend else (_thumb(kit, idea["cover"]) if idea.get("cover") else
                                                                  _thumb(kit, idea["photos"][0]) if idea.get("photos") else None)
        posts.append({"id": c["id"], "kit": kit.name, "shoot": shown(kit), "idea": idea["id"], "date": c["date"],
                      "title": idea["title"], "kind": idea["kind"], "group": g, "short": KINDS[idea["kind"]]["short"],
                      "feel": idea.get("feel") or "", "film": bool(idea.get("film")) and not is_trend, "thumb": thumb,
                      "stage": stage, "words": words, "queue": q["qid"] if q else None,
                      "open": f"/idea-open?kit={quote(kit.name)}&idea={quote(idea['id'])}"})
    for q in qs:
        if q["qid"] in linked:
            continue
        g = "carousel" if q["kind"] == "carousel" else "reel"
        posts.append({"id": "q:" + q["qid"], "kit": Path(str(q["kit"])).name, "shoot": "", "idea": None, "date": q["date"],
                      "title": q["title"], "kind": q["kind"], "group": g, "short": "Reel" if g == "reel" else ("Carousel" if q["kind"] == "carousel" else "Single post"),
                      "feel": "", "film": False, "thumb": q["thumb"], "stage": "posted" if q["status"] == "posted" else "ready",
                      "words": "Posted" if q["status"] == "posted" else "Ready to post", "queue": q["qid"],
                      "open": "/posting.html"})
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
                    "Draft · ready to finish": "Your draft is ready to finish."}.get(x["words"], "Your draft is ready.")
        else:
            tail = "Want to make it now?"
        nudge = {"text": f"{x['title']} goes out {when}. {tail}", "title": x["title"], "rest": f"goes out {when}. {tail}",
                 "open": x["open"], "id": x["id"]}  # pc-ok: a key named open, not the Mac's command
    waiting = waiting_ideas(cal)
    handle, feed = _feed()
    making, making_lines = drafts_making(posts)
    for p in posts:
        p["making"] = bool(making.get(p["id"]))
    return {"today": t0.isoformat(), "first": first.isoformat(), "days": weeks * 7,
            "holidays": holiday_map(first, last), "posts": posts, "nudge": nudge, "colors": COLORS,
            "waiting": waiting, "handle": handle, "feed": feed, "making": making_lines,
            "stamp": _cal_stamp(posts) + "-" + str(len(waiting)) + "-" + json.dumps(making_lines, sort_keys=True)}


def _feed():
    """Their Instagram handle and the pictures of their newest real posts, when the grid has been read (posting_queue's
    feed): the calendar's Grid tab shows them where her mock-up has grey "older" tiles."""
    try:
        import posting_queue as pq
        f = pq.load_feed()
        pics = [f"/feed/{x['id']}.jpg" for x in f.get("posts", []) if isinstance(x, dict) and (pq.FEED_THUMBS / f"{x.get('id')}.jpg").exists()]
        return (f.get("handle") or None), pics[:3]
    except (Exception, SystemExit):  # noqa: BLE001
        return None, []


def waiting_ideas(cal=None):
    """Every shoot's ideas that are not on the calendar (picked and not placed first, then the rest, newest shoots first),
    for "Ideas waiting, from your shoots" under the calendar (her round 8). Trends are not here (they fade). Reads only."""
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
                        "group": group_of(x), "film": bool(x.get("film")), "thumb": thumb, "picked": bool(x.get("picked"))})
    out.sort(key=lambda y: not y["picked"])
    return out


def _cal_stamp(posts):
    # (v38 fix) a stamp that is the same in every process: Python's own hash() differs from one run to the next
    return hashlib.sha1(json.dumps([(p["id"], p["date"], p["stage"], p["words"]) for p in posts]).encode("utf-8")).hexdigest()[:16]


# ---------- placing picked ideas on the calendar ----------

def weeks_for(n):
    """Her mock-up: spread over max(2, min(5, ceil(n / 1.5))) weeks."""
    return max(2, min(5, math.ceil(max(1, n) / 1.5)))


def _rank(idea):
    """The order a shoot's ideas go out in (her round 2 plan): a reel that shows the whole shoot opens, the stories
    early, carousels between reels, ideas to film later (they need filming), slow ones and booking ones by season."""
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


QUIET_DAYS = ("Christmas Eve", "Christmas", "New Year's Day")     # nothing is placed on these (Nicole's mock-up: never Christmas)


def plan_days(ideas, trends, how, taken, t0=None):
    """{idea id: day} for the picked ideas and trends. `taken`: days that already have a post. Trends go out first,
    this week (they fade fast); the shoot's ideas are spaced over two weeks (soon) or the weeks weeks_for gives
    (spread), never on Christmas Eve, Christmas or New Year's Day, never two on one day while a free day is near, a slow one the week before
    Christmas and a booking one after the new year when the spread reaches them (her round 3)."""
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
    order = sorted(ideas, key=_rank)
    n = len(order)
    if not n:
        return out
    span = 14 if how == "soon" else weeks_for(n) * 7
    step = span / max(1, n)
    start = t0 + timedelta(days=2 + len(trends) * 2 if trends else 2)
    xmas = date(t0.year, 12, 25)
    week_before = xmas - timedelta(days=4)                     # the quiet week before Christmas (her Dec 21)
    new_year = date(t0.year + 1, 1, 2)
    end = start + timedelta(days=span)
    for i, x in enumerate(order):
        d = start + timedelta(days=round(i * step))
        if how != "soon":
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
    """Put this kit's picked ideas that are not on the calendar yet on it. Returns (placed [(idea, day)], words)."""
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
            days = plan_days(others, trends, how, taken_days())
            placed = []
            top = max([int(c["id"][1:]) for c in cal["posts"] if re.fullmatch(r"c\d+", c["id"])] or [0])
            for x in trends + sorted(others, key=lambda y: days[y["id"]]):
                top += 1
                c = {"id": f"c{top}", "kit": str(kit), "idea": x["id"], "date": days[x["id"]].isoformat(), "added": now(),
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
    words = (f"{n} {who} post{'s' if n != 1 else ''}" + (" over the next two weeks" if how == "soon" else
             f" spread over the next {weeks_for(n)} weeks, around what you already have planned")
             + (f", and {'the trend' if t == 1 else 'the trends'} this week, while {'it' + chr(39) + 's' if t == 1 else 'they' + chr(39) + 're'} fresh." if t else "."))
    return placed, words


def add_one(kit, idea_id):
    """"+ Add to my calendar" on an idea they didn't pick: the first free day from three days on (her mock-up)."""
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
            d = today() + timedelta(days=3)
            while d.isoformat() in used:
                d += timedelta(days=1)
            top = max([int(c["id"][1:]) for c in cal["posts"] if re.fullmatch(r"c\d+", c["id"])] or [0]) + 1
            c = {"id": f"c{top}", "kit": str(kit), "idea": idea_id, "date": d.isoformat(), "added": now(), "how": "one", "by": "page"}
            cal["posts"].append(c)
            x["picked"] = True
            save_cal(cal)
            save_ideas(kit, rec)
    return c, None


def move(post_id, day):
    """A post dragged to another day. A calendar post: its day. A posting queue post ("q:<piece>"): its date in the
    queue, and the queue's line order follows the dates, so the grid shows it in its new place (one plan)."""
    try:
        d = date.fromisoformat(day)
    except (TypeError, ValueError):
        return False, "That's not a day."
    if d < today():
        return False, "That day has already gone by. Pick today or a day after it."   # ours (v38 fix)
    if post_id.startswith("q:"):
        import posting_queue as pq
        with pq.queue_lock():
            p = pq.load()
            x = next((y for y in p["pieces"] if y.get("id") == post_id[2:]), None)
            if x is None or x.get("status") != "green":
                return False, "That post isn't in your queue anymore."
            x["date"] = d.isoformat()
            x["date_by"] = "calendar"          # (v38 fix) the queue's schedule keeps a day set on the calendar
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


def _slots_by_date(p):
    import posting_queue as pq
    g = sorted(pq.greens(p), key=lambda x: (x.get("date") or "9999", x.get("slot", 10 ** 6)))
    for i, x in enumerate(g, 1):
        x["slot"] = i


def _linked_piece(p, c):
    """The posting queue piece of a calendar post's reel, or None."""
    kit = kit_dir_of(c)
    if kit is None:
        return None
    try:
        idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == c.get("idea")), None)
    except Unreadable:
        return None
    dr = (idea or {}).get("draft") if isinstance((idea or {}).get("draft"), dict) else {}
    if not dr.get("reel"):
        return None
    import posting_queue as pq
    return pq.kit_piece(p, kit, "reel", version=dr["reel"])


def _follow_to_queue(c):
    """A calendar post whose reel is in the posting queue, ready to post: the queue's date follows the calendar's."""
    try:
        import posting_queue as pq
        with pq.queue_lock():
            p = pq.load()
            x = _linked_piece(p, c)
            if x is not None and x.get("status") == "green":
                x["date"] = c["date"]
                x["date_by"] = "calendar"      # (v38 fix) the queue's schedule keeps a day set on the calendar
                _slots_by_date(p)
                pq.save(p)
                pq.write_page(p)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: the queue's date couldn't follow the calendar ({e.__class__.__name__})")


def day_for_piece(x):
    """The calendar's day for a posting queue piece that is a calendar post's reel, or None (posting_queue's
    set_status asks, so a reel put in the queue from its post kit keeps the day it has on the calendar)."""
    try:
        for c in load_cal()["posts"]:
            kit = kit_dir_of(c)
            if kit is None or Path(str(x.get("kit") or "")).name != kit.name:
                continue
            idea = next((i for i in load_ideas(kit)["ideas"] if i["id"] == c.get("idea")), None)
            dr = (idea or {}).get("draft") if isinstance((idea or {}).get("draft"), dict) else {}
            import posting_queue as pq
            if dr.get("reel") and pq.kit_role(x) == "reel" and pq.reel_version(x) == dr["reel"]:
                return c["date"] if c["date"] >= today().isoformat() else None
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    return None


def follow_queue(p, only=None):
    """The grid's drag changed the queue's dates: the calendar posts of those reels follow (posting_queue's "order").
    ours (v38 fix): the queue is read again under its own lock, taken inside the calendar's (home_lock, then
    queue_lock: the one order), and that fresh copy is followed, never `p`: a follow that runs late (behind another
    change of the queue) never puts the calendar back a step. `p` is kept for the callers.
    ours (v16 fix): `only`, a list of queue piece ids: only the calendar posts of those pieces follow, every other
    calendar post is left exactly as it is (a drag or a move changes one post's day, Nicole Dec 3)."""
    only = None if only is None else set(only)  # ours (v16 fix)
    try:
        import posting_queue as pq  # ours (v38 fix)
        with arrange.locked(home_lock()):
            with pq.queue_lock():  # ours (v38 fix): the calendar's lock first, the queue's inside it
                p = pq.load()  # ours (v38 fix): the queue as it is now, not as the caller had it
                cal = load_cal()
                changed = False
                for c in cal["posts"]:
                    x = _linked_piece(p, c)
                    if x is not None and only is not None and x.get("id") not in only:  # ours (v16 fix)
                        continue  # ours (v16 fix): not the moved post
                    if x is not None and x.get("status") == "green" and x.get("date") and x["date"] != c["date"]:
                        c["date"] = x["date"]
                        changed = True
                if changed:
                    save_cal(cal)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: the calendar couldn't follow the queue ({e.__class__.__name__})")


def set_posted(post_id, on=True):
    """The tick on a calendar post (Nicole: "you should be able to unclick posted"). A queue post goes through the
    posting queue's own posted / unposted; a calendar post keeps posted_at, and its reel's queue piece, if it has
    one, is marked the same way."""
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
                    x["date_by"] = "calendar"  # (v38 fix) the queue's schedule keeps a day set on the calendar
                pq.save(p)
                pq.write_page(p)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: the queue couldn't follow the posted tick ({e.__class__.__name__})")
    return True, None


# ---------- drafts ----------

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
    """"7+,2,11-,4" -> ([7, 2, 11, 4], the text as kit.py takes it). Numbers on the sheet, each once."""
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


# ---------- designed drafts (Nicole, Dec 2: "basic as hell... just photos all flat across a carousel") ----------
# A carousel or stories draft is laid out with the designer's own layouts: its starter sets (Postcard collage, Layered trio,
# Overlay, column and frames, Across the seam into a collage, Gallery walk...) and its single slides (One with a border,
# Two stacked, Four, Playful mosaic, Mood board...), chosen by Claude to fit the idea and the photos, the photos placed in the
# frames in its order. "full" is one photo filling a slide (a story).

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
    """Claude's design for a carousel or stories draft, [{"layout": id or name, "photos": [n, ...]}, ...] in slide order, as a
    designer state: each layout's frames moved along after the slides before it, its photos put in its frames in their
    fill order. ValueError(why) when it can't be (an unknown layout, the wrong number of photos, a photo not on the sheet
    or used twice, too many slides). Words on slides are never added (no writing)."""
    lays, K = _layouts_of(kind)
    by = {}
    for t in lays:
        by[t["id"].casefold()] = t
        by.setdefault(t["name"].casefold(), t)
    if not isinstance(parts, list) or not parts:
        raise ValueError("the design is a list of parts: [{\"layout\": \"tp-layered\", \"photos\": [3, 8, 12, 20]}, ...]")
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
    """A designed layout when a draft is made from the page (a tap on a hazy post, no Claude to choose): the idea's photos
    in order through the designer's sets and single slides, so it is never one flat photo after another. Claude's own
    design (ideas.py draft --design) is the real way."""
    lays, K = _layouts_of(kind)
    by = {t["id"]: t for t in lays}
    plan = (["sg-full", "sg-collage-set", "sg-peek", "sg-borders", "sg-4", "sg-2", "full"] if kind == "stories"
            else ["tp-postcard", "tp-overlay-frames", "tp-gallery", "tp-layered", "cs-mosaic", "cs-4", "cs-2t", "cs-border"])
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
    """--again: the idea's draft is set aside, never deleted: its reel, design, set of stories or talking reel keeps
    everything and is renamed "<name> (earlier draft)" (a number after it when that name is taken), and the idea
    remembers it under "earlier_drafts". Returns plain words of what was set aside, or raises ValueError."""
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


DRAFTING_MINUTES = MAKING_MINUTES   # ours (v38 fix): a draft being made holds its idea this long; a second run is told so


def _drafting_note(kit, idea_id, key, vid):
    """ours (v38 fix): what a draft has made so far (its reel, its talking reel) is noted on the idea at once, so a try
    that stops after this point (or is cut off) leaves the next try that same reel to use, never a second one."""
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
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: what the draft made so far couldn't be noted ({e.__class__.__name__})")


def _reel_print(kit, vid):  # ours (v38 fix)
    """ours (v38 fix) A fingerprint of THAT reel's own data (its saved choices, its clips, the Assistant's pick, and the made
    entries of it), never the record's counter or anything record-wide, so another reel's save leaves it as it was.
    None when it can't be read."""
    try:  # ours (v38 fix)
        import hashlib  # ours (v38 fix)
        import reel_page  # ours (v38 fix)
        rec = reel_page.load(kit)  # ours (v38 fix)
        r = reel_page.as_reel(rec, vid)  # ours (v38 fix)
        own = {k: r[k] for k in reel_page.REEL_KEYS if k in r}  # ours (v38 fix): that reel's own fields
        made = [m for m in rec.get("made") or [] if isinstance(m, dict) and reel_page.made_for(m) == vid]  # ours (v38 fix)
        blob = json.dumps({"own": own, "made": made}, sort_keys=True, ensure_ascii=False, default=str)  # ours (v38 fix)
        return hashlib.sha1(blob.encode("utf-8")).hexdigest()  # ours (v38 fix)
    except (Exception, SystemExit):  # noqa: BLE001  # ours (v38 fix)
        return None  # ours (v38 fix)


def _note_reel_print(kit, idea_id, left):  # ours (v38 fix)
    """ours (v38 fix) After each of this try's own saves of its reel: that reel's fingerprint as it is now, noted with the
    claim, so the next try can tell the reel was touched by nothing else since."""
    vid = left.get("reel")  # ours (v38 fix)
    fp = _reel_print(kit, vid) if isinstance(vid, str) and vid else None  # ours (v38 fix)
    if fp is not None:  # ours (v38 fix)
        left["reel_print"] = fp  # ours (v38 fix)
        _drafting_note(kit, idea_id, "reel_print", fp)  # ours (v38 fix)


def _reel_untouched(kit, vid, fp):  # ours (v38 fix)
    """ours (v38 fix) May an earlier try's reel be used again? Only while nothing has touched it since: that reel's own
    fingerprint is the one noted with the claim, and the reel has no order of the photographer's own, no song, no clip
    of theirs (by "you", or set by hand) and nothing made from it. Anything that can't be read: no."""
    if not isinstance(fp, str) or not fp:  # ours (v38 fix): a claim from before this check, or never noted
        return False  # ours (v38 fix)
    try:  # ours (v38 fix)
        import reel_page  # ours (v38 fix)
        if _reel_print(kit, vid) != fp:  # ours (v38 fix)
            return False  # ours (v38 fix)
        rec = reel_page.load(kit)  # ours (v38 fix)
        r = reel_page.as_reel(rec, vid)  # ours (v38 fix)
        saved = r.get("saved")  # ours (v38 fix)
        saved = saved if isinstance(saved, dict) else {}  # ours (v38 fix)
        if saved.get("mine") and (saved.get("picks") or saved.get("mine_picks")):  # ours (v38 fix): their own order
            return False  # ours (v38 fix)
        if saved.get("song"):  # ours (v38 fix)
            return False  # ours (v38 fix)
        for m in r.get("moments") or []:  # ours (v38 fix): a clip of theirs
            if isinstance(m, dict) and (m.get("by") == "you" or m.get("set") is True):  # ours (v38 fix)
                return False  # ours (v38 fix)
        for m in rec.get("made") or []:  # ours (v38 fix): a CapCut project or a saved video made of it
            if isinstance(m, dict) and (m.get("project") or m.get("video")) and reel_page.made_for(m) == vid:  # ours (v38 fix)
                return False  # ours (v38 fix)
        return True  # ours (v38 fix)
    except (Exception, SystemExit):  # noqa: BLE001  # ours (v38 fix)
        return False  # ours (v38 fix)


def _talk_print(kit, vid):  # ours (v38 fix)
    """ours (v38 fix) A fingerprint of THAT talking reel's own fields (its video, cuts, photo mode, the idea's photos, what
    was made of it), never the record's counter or anything record-wide, so another talking reel's save leaves it as it
    was. None when it can't be read."""
    try:  # ours (v38 fix)
        import hashlib  # ours (v38 fix)
        import reels  # ours (v38 fix)
        import talking_rec as TR  # ours (v38 fix)
        d = reels.data_of(TR._slim(kit), vid, TR.TALK_LIVE, TR.TALK_FIRST)  # ours (v38 fix): that reel's own fields
        own = {k: v for k, v in d.items() if k not in TR.WORD_FIELDS}  # ours (v38 fix): never the video's words
        blob = json.dumps(own, sort_keys=True, ensure_ascii=False, default=str)  # ours (v38 fix)
        return hashlib.sha1(blob.encode("utf-8")).hexdigest()  # ours (v38 fix)
    except (Exception, SystemExit):  # noqa: BLE001  # ours (v38 fix)
        return None  # ours (v38 fix)


def _note_talk_print(kit, idea_id, left):  # ours (v38 fix)
    """ours (v38 fix) After each of this try's own saves of its talking reel: that reel's fingerprint as it is now, noted
    with the claim, so the next try can tell the talking reel was touched by nothing else since."""
    vid = left.get("talk")  # ours (v38 fix)
    fp = _talk_print(kit, vid) if isinstance(vid, str) and vid else None  # ours (v38 fix)
    if fp is not None:  # ours (v38 fix)
        left["talk_print"] = fp  # ours (v38 fix)
        _drafting_note(kit, idea_id, "talk_print", fp)  # ours (v38 fix)


def _talk_untouched(kit, vid, fp):  # ours (v38 fix)
    """ours (v38 fix) May an earlier try's talking reel be used again? As _reel_untouched for a photo reel: only while its
    own fingerprint is the one noted with the claim, and it has no video, no cut, no "me" photo mode (they place the
    photos themselves) and nothing made from it. Anything that can't be read: no."""
    if not isinstance(fp, str) or not fp:  # ours (v38 fix): a claim from before this check, or never noted
        return False  # ours (v38 fix)
    try:  # ours (v38 fix)
        import reels  # ours (v38 fix)
        import talking_rec as TR  # ours (v38 fix)
        if _talk_print(kit, vid) != fp:  # ours (v38 fix)
            return False  # ours (v38 fix)
        d = reels.data_of(TR._slim(kit), vid, TR.TALK_LIVE, TR.TALK_FIRST)  # ours (v38 fix)
        if d.get("video") or d.get("cut") or d.get("photo_mode") == "me":  # ours (v38 fix)
            return False  # ours (v38 fix)
        if any(isinstance(m, dict) and m for m in (d.get("made") if isinstance(d.get("made"), list) else [])):  # ours (v38 fix)
            return False  # ours (v38 fix)
        return True  # ours (v38 fix)
    except (Exception, SystemExit):  # noqa: BLE001  # ours (v38 fix)
        return False  # ours (v38 fix)


def _release_claim(kit, idea_id, left):
    """ours (v38 fix): a draft that didn't finish lets go of its idea at once; what it had already made is kept on the
    idea with no time, so the next try uses it."""
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
            if x is None:
                return
            keep = {k: v for k, v in left.items() if isinstance(v, str) and v}   # (v38 fix) the reel's fingerprint too
            if keep:
                x["drafting"] = keep
            else:
                x.pop("drafting", None)
            save_ideas(kit, rec)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: a draft's claim couldn't be let go ({e.__class__.__name__})")


def _layout_key(st):
    """ours (v38 fix): what a design's layout comes to (its slides and its photos in their frames' order), to tell an
    earlier design for the same idea from the one just asked for."""
    if not isinstance(st, dict):
        return None
    bl = [b for b in (st.get("blocks") or []) if isinstance(b, dict) and b.get("type") != "text"]
    bl.sort(key=lambda b: (b.get("slot") or b.get("id") or 0))
    return (int(st.get("slides") or 0), [b.get("n") for b in bl])


def make_draft(kit, idea_id, order=None, by="claude", moments_file=None, layout=None, again=False):
    """Make the draft of one idea. A reel kind: a NEW reel in the kit, of the idea's kind, named for the idea, its
    pick saved the kit.py way (kit.py picks --reel ... --for-reel <its id>), its vibe set from the feeling. A carousel:
    a new design filled one photo a slide (design.py fill). Stories: a new set of stories, one photo a story
    (design.py story-fill). A talking reel: nothing to make yet (they film it first); the draft notes that.
    Returns (True, words) or (False, why). A second run for an idea that has a draft changes nothing.
    (v38 fix, ours) The idea's photos are checked against the sheet before anything is made, and the idea is claimed
    first (its "drafting"), so two runs at once never make two drafts; a try that stopped after making its reel leaves
    that reel for the next try."""
    rows = kit_rows(kit)
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        idea = next((x for x in rec["ideas"] if x["id"] == idea_id), None)
    if idea is None:
        return False, f"there's no idea {idea_id} in {shown(kit)} (ideas.py show lists them)"
    if isinstance(idea.get("draft"), dict) and idea["draft"] and not again:
        return True, f"\"{idea['title']}\" already has its draft. Nothing was changed. (ideas.py draft ... --again makes a new one and keeps this one, renamed.)"
    kind0 = idea.get("kind")
    if kind0 in CLIP_KINDS and by == "claude" and not moments_file:
        return False, (f"\"{idea['title']}\" is a {KINDS[kind0]['tag'].lower()}: its draft is made of the shoot's clips. Look through the "
                       f"footage first: footage.py scan \"{kit.name}\", read every sheet, a close look at the best stretches, choose the "
                       f"moments for THIS idea, write them to a file ({{\"moments\": [...]}}, the reel skill's way), then "
                       f"ideas.py draft \"{kit.name}\" --idea {idea_id} --photos \"...\" --moments-file <that file>.")
    if kind0 in ("carousel", "stories") and by == "claude" and not layout:
        return False, (f"\"{idea['title']}\" is {'a set of stories' if kind0 == 'stories' else 'a carousel'}: its draft is designed with "
                       f"the designer's own layouts, never one flat photo after another. ideas.py layouts --kind {kind0} lists them; "
                       f"then ideas.py draft \"{kit.name}\" --idea {idea_id} --design '[{{\"layout\": \"...\", \"photos\": [...]}}, ...]'.")
    if again and isinstance(idea.get("draft"), dict) and idea["draft"] and kind0 in ("carousel", "stories") and layout is None and by == "claude":
        return False, "give the new design (--design)"
    moments = None
    if moments_file:
        try:
            moments = _load_moments(moments_file)
        except ValueError as e:
            return False, str(e)
    # ours (v38 fix): the photos are checked against the kit's sheet BEFORE anything is started, so a refused pick never
    # leaves an empty reel behind. Without --photos, a number no longer on the sheet is left out (and said); none left
    # and the draft needs photos: a plain stop, nothing made.
    gone = []
    try:
        if order:
            nums, text = parse_order(order, rows)
        else:
            want = [n for n in (idea.get("photos") or []) if type(n) is int]
            nums = [n for n in want if n in rows]
            gone = [n for n in want if n not in rows]
            text = ",".join(str(n) for n in nums)
    except ValueError as e:
        return False, str(e)
    needs_photos = kind0 not in ("talk", "voice") and not (kind0 in ("carousel", "stories") and layout) \
        and (kind0 in ("carousel", "stories") or (reel_kind_of(idea) or "photos") != "broll")
    if needs_photos and not nums:
        return False, (f"none of \"{idea['title']}\"'s photos are on {shown(kit)}'s sheet anymore, so its draft can't be made"
                       " from them. Nothing was made")   # ours (v38 fix)
    # ours (v38 fix): the claim, under the kit's lock
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
        if x is None:
            return False, "the idea went while its draft was being made"
        if isinstance(x.get("draft"), dict) and x["draft"] and not again:
            return True, f"\"{x['title']}\" already has its draft. Nothing was changed. (ideas.py draft ... --again makes a new one and keeps this one, renamed.)"
        d0 = x.get("drafting") if isinstance(x.get("drafting"), dict) else {}
        if d0.get("at") and _age_minutes(d0["at"]) <= DRAFTING_MINUTES:
            return False, f"\"{x['title']}\"'s draft is being made right now. Give it a few minutes"   # ours (v38 fix)
        left = {k: d0[k] for k in ("reel", "talk") if isinstance(d0.get(k), str) and d0[k]}
        if isinstance(d0.get("reel_print"), str) and d0["reel_print"]:  # ours (v38 fix): that reel's fingerprint when that try last touched it
            left["reel_print"] = d0["reel_print"]  # ours (v38 fix)
        if isinstance(d0.get("talk_print"), str) and d0["talk_print"]:  # ours (v38 fix): that talking reel's fingerprint
            left["talk_print"] = d0["talk_print"]  # ours (v38 fix)
        x["drafting"] = dict(left, at=now(), by=by)
        save_ideas(kit, rec)
        idea = x
    done = False
    try:
        ok, words = _make_draft(kit, idea, idea_id, nums, text, rows, by, moments, layout, again, left)
        done = ok
        if ok and gone:
            words += (f" (Photo{'s' if len(gone) != 1 else ''} {', '.join(str(n) for n in gone)} of the idea "
                      f"{'are' if len(gone) != 1 else 'is'} no longer on the sheet, so {'they were' if len(gone) != 1 else 'it was'} left out.)")  # ours (v38 fix)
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
    reused = False  # ours (v38 fix): an earlier try's reel or talking reel used again
    no_video = True  # ours (v38 fix): a talking reel's draft says "they film it first" only while it has no video
    if kind in ("talk", "voice"):
        # her round 7b: a talking idea is its own talking reel on the TALKING page, its video first, set to Cuts and
        # visuals with the idea's photos as the ones to lay over what they say (talking_rec auto_place reads them).
        # No song, no vibe.
        import talking_rec as TR
        import reels
        info = TR.reel_info(kit)
        vid = name = None
        if left.get("talk"):
            # ours (v38 fix): the talking reel an earlier try made for this idea, used again
            old = next((v for v in info["versions"] if v["id"] == left["talk"]), None)
            if old is not None and _talk_untouched(kit, old["id"], left.get("talk_print")):  # ours (v38 fix)
                code, out = TR.version_op(kit, {"op": "switch", "id": old["id"]})
                if code == 200:
                    vid, name = old["id"], old["name"]
                    reused = True  # ours (v38 fix): the words must not call it a new talking reel
                    _note_talk_print(kit, idea_id, left)  # ours (v38 fix)
            elif old is not None:  # ours (v38 fix): touched since: a new talking reel, and that one is kept
                note = f" (A talking reel made for this idea before, \"{old['name']}\", is kept as it was.)"  # ours (v38 fix)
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
                    empty = info["versions"][0]["id"]       # a shoot with no talking reel yet: the draft is its first one, not a second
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
            _note_talk_print(kit, idea_id, left)  # ours (v38 fix)

        def fn(rec):
            rec["photo_mode"] = "assistant"
            rec["idea_photos"] = list(nums)
            rec["idea"] = idea_id
            rec["idea_title"] = idea["title"]
            if kind == "voice":
                rec["voiceover"] = True          # the whole voice covered, full screen (talking_rec auto_place)
        got = TR.change(kit, fn)  # ours (v38 fix): what it is now, to tell whether it has its video yet
        _note_talk_print(kit, idea_id, left)  # ours (v38 fix): this try's own save of its choices
        no_video = not (got or {}).get("video")  # ours (v38 fix)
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
            parts = auto_design(kind, nums)                 # a tap on the page: laid out by rule, never flat
        try:
            state = design_state(kind, parts, rows)
        except ValueError as e:
            return False, str(e)
        token = f"idea-{idea_id}" + (f"-{int(time.time())}" if again else "")
        # ours (v38 fix): a design this idea already made under the same token is given back by design.new_design as it
        # is. The same layout: that one is the draft. Another layout: a new design is made, and the earlier one is said.
        try:
            earlier = next((d for d in design.list_designs(kit, dk) if d.get("made_by") == token), None)
        except (Exception, SystemExit):  # noqa: BLE001
            earlier = None
        if earlier is not None and _layout_key(earlier.get("state")) != _layout_key(state):
            token = f"idea-{idea_id}-{int(time.time())}"
            note = f" (A design made for this idea before, \"{earlier.get('name')}\", is kept as it was.)"   # ours (v38 fix)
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
            # ours (v38 fix): the reel an earlier try made for this idea (its pick or its record didn't save), used again,
            # but only while nothing has touched it since (_reel_untouched); otherwise a new reel, and that one is kept
            vs, _ = reel_page.reel_names(kit)
            old = next((v for v in vs if v["id"] == left["reel"]), None)
            if old is not None and _reel_untouched(kit, old["id"], left.get("reel_print")):  # ours (v38 fix)
                code, out = reel_page.version_from_page({"op": "switch", "id": old["id"], "kit": kit.name})
                if code == 200 and out.get("ok"):
                    vid, name = old["id"], old["name"]
                    reused = True  # ours (v38 fix): the words must not call it a new reel
                    _note_reel_print(kit, idea_id, left)  # ours (v38 fix)
            elif old is not None:
                note = f" (A reel made for this idea before, \"{old['name']}\", is kept as it was.)"   # ours (v38 fix)
        if vid is None:
            name = _unique_reel_name(kit, idea["title"])
            code, out = reel_page.version_from_page({"op": "new", "name": name, "kind": rk, "kit": kit.name})
            if code != 200 or not out.get("ok"):
                return False, f"the reel couldn't be started: {out.get('words')}"
            vid = out["current"]
            left["reel"] = vid
            _drafting_note(kit, idea_id, "reel", vid)
            _note_reel_print(kit, idea_id, left)  # ours (v38 fix)
        if rk != "broll":
            r = subprocess.run([sys.executable, str(HERE / "kit.py"), "picks", kit.name, "--reel", text, "--for-reel", vid],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            if r.returncode != 0:
                return False, "the reel's photos couldn't be saved: " + (r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]
            _note_reel_print(kit, idea_id, left)  # ours (v38 fix): this try's own save of its pick
        if moments:
            import tempfile
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
                json.dump({"moments": moments}, tf)
            r = subprocess.run([sys.executable, str(HERE / "footage.py"), "moments", kit.name, "--file", tf.name, "--reel", name],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            try:
                os.unlink(tf.name)
            except OSError:
                pass
            if r.returncode != 0:
                return False, ("the reel was started, but its clips couldn't be saved: "
                               + ((r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]) + f" (the reel is \"{name}\"; run footage.py moments --reel on it)")
        _draft_choices(kit, vid, vibe_for(idea), use_pick=rk != "broll", clips_style=("broll" if rk == "broll" else "backforth") if moments else None)
        draft["reel"] = vid
        draft["name"] = name
        fill_notes(kit, vid, idea)
        _note_reel_print(kit, idea_id, left)  # ours (v38 fix): this try's own saves of its choices and notes
        if moments:
            draft["clips"] = len(moments)
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        x = next((y for y in rec["ideas"] if y["id"] == idea_id), None)
        if x is None:
            return False, "the idea went while its draft was being made"
        if isinstance(x.get("draft"), dict) and x["draft"]:
            # ours (v38 fix): never two drafts recorded for one idea, whatever ran beside this one
            return False, f"\"{x['title']}\" got its draft another way while this one was being made. Nothing more was recorded"
        x["draft"] = draft
        x.pop("drafting", None)
        save_ideas(kit, rec)
        idea = x
    new_word = "the talking reel an earlier try started for it" if reused else "a new talking reel"  # ours (v38 fix)
    first = no_video if draft.get("talk") else False  # ours (v38 fix): "they film it first" only while it has no video
    what = ((new_word + " for the voiceover, \"" + draft["name"] + "\", its whole voice to be covered by the clips and these photos" + (" (they record it first)" if first else "")) if draft.get("talk") and kind == "voice" else  # ours (v38 fix)
           (new_word + ", \"" + draft["name"] + "\", set to Cuts and visuals with these photos" + (" (they film it first)" if first else "")) if draft.get("talk") else  # ours (v38 fix)
           (("the reel an earlier try started for it, \"" if reused else "a new reel, \"") + draft["name"] + "\"") if draft.get("reel") else  # ours (v38 fix)
           "a new carousel design" if draft.get("design") else "a new set of stories")  # ours (v38 fix): in brackets, so each line can carry its mark
    return True, (f"DRAFT: \"{idea['title']}\": {what}" + (f", {len(nums)} photos in order" if not draft.get("talk") else f", {len(nums)} photos") + "."
                  + (f" ({aside[0].upper() + aside[1:]}; the calendar post now opens the new draft.)" if aside else "") + note)


def _draft_choices(kit, vid, vibe, use_pick=True, clips_style=None):
    """The draft reel's choices: its vibe from the idea's feeling, and (use_pick) the page set to the Assistant's
    pick, so the reel opens with the draft's photos in order (a new reel starts on "I'll drag them in myself" with
    nothing in it: reel_fresh). Written into that reel's saved choices, as the page's own save would, under the
    record's lock, the counter moved on so an open page reads it."""
    import reel_page
    import reels
    if vibe not in reel_page.VIBES:
        return
    try:
        with arrange.locked(reel_page.lock_path(kit)):
            rec = reel_page.load(kit)
            if reels.current(rec, reel_page.REEL_FIRST) != vid:
                return
            saved = rec.setdefault("saved", {})
            saved["vibe"] = vibe
            claude = rec.get("claude") if isinstance(rec.get("claude"), list) else []
            if use_pick and claude:
                saved["mine"] = False
                saved["picks"] = copy.deepcopy(claude)
            if clips_style:
                # the clips Claude chose for this idea (footage.py moments --reel), in its order: a behind the scenes reel
                # plays them turn about with the photos (Back and forth); a B-roll reel plays them all (Nicole, Dec 2: a
                # clip draft must open with its clips in it)
                ids = [m["id"] for m in reel_page.moments_of(rec) if str(m.get("id") or "").startswith("m")][:12]
                if ids:
                    saved["style"] = clips_style
                    saved["footage"] = True
                    sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else {}
                    sel[clips_style] = ids
                    saved["sel"] = sel
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            reel_page.save(kit, rec)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: the draft's vibe couldn't be set ({e.__class__.__name__})")


def fill_notes(kit, vid, idea):
    """(Nicole, Dec 3: "you should have something written in the notes based on what you suggested") The idea's words go in
    the draft reel's note boxes while they are empty: "Tell the Assistant which photos you'd like in this reel" (photo_ask),
    and for a reel with clips the footage notes (ask), so "Pick my reel photos… and follow my note" and the footage look
    both follow the idea. Never over a note they wrote. Only when that reel is the one open (the page's own record,
    its lock, the counter moved on)."""
    import reel_page
    import reels
    why = re.sub(r"\s+", " ", str(idea.get("why") or "")).strip()[:600]
    if not why or idea.get("notes_filled") == vid:
        return False              # (v38 fix) once per idea and reel: a box they cleared is never filled again
    keys = ["photo_ask"] + (["ask"] if idea.get("kind") in ("bts", "broll") or needs_video(idea) else [])
    try:
        with arrange.locked(reel_page.lock_path(kit)):
            rec = reel_page.load(kit)
            if reels.current(rec, reel_page.REEL_FIRST) != vid:
                return False
            saved = rec.setdefault("saved", {})
            changed = False
            for k in keys:
                if not str(saved.get(k) or "").strip():
                    saved[k] = why
                    changed = True
            if changed:
                rec["rev"] = int(rec.get("rev") or 0) + 1
                rec.pop("from", None)
                reel_page.save(kit, rec)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: the idea's words couldn't go in the reel's notes ({e.__class__.__name__})")
        return False
    _notes_filled(kit, idea, vid)
    return changed


def _notes_filled(kit, idea, vid):
    """ours (v38 fix): the idea remembers that its reel's note boxes were filled (or found already written), so they are
    never filled again: a box the photographer emptied stays empty."""
    idea["notes_filled"] = vid
    try:
        with arrange.locked(lock_of(kit)):
            rec = load_ideas(kit)
            x = next((y for y in rec["ideas"] if y["id"] == idea.get("id")), None)
            if x is not None and x.get("notes_filled") != vid:
                x["notes_filled"] = vid
                save_ideas(kit, rec)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: that the reel's notes were filled couldn't be noted ({e.__class__.__name__})")


def drafts_needed(kit):
    cal = load_cal()
    on = {c.get("idea"): c for c in cal["posts"] if kit_dir_of(c) is not None and kit_dir_of(c).name == kit.name}
    rec = load_ideas(kit)
    return [(x, on[x["id"]]) for x in rec["ideas"] if x["id"] in on and not (isinstance(x.get("draft"), dict) and x["draft"])]


# ---------- what the post kit page draws ----------

def kit_state(kit):
    """The ideas, this week's trends and what is on the calendar, for the post kit page's Ideas section. (v38 fix) An
    ideas.json or calendar.json that can't be read is never answered as "no ideas": "unreadable" says which, the page
    shows one quiet line, and no pop-up."""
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
    ideas = []
    for x in rec["ideas"]:
        c = on.get(x["id"])
        stage, words = stage_of(kit, x, bool(c and c.get("posted_at")), cache) if c else ("", "")
        y = {k: x.get(k) for k in ("id", "kind", "feel", "title", "why", "photos", "cover", "cover2", "film", "picked", "whole")}
        y["tag"] = KINDS.get(x["kind"], KINDS["photos"])["tag"]
        y["short"] = KINDS.get(x["kind"], KINDS["photos"])["short"]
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
    t0 = today()
    asked = load_asked()
    ai = (asked.get("ideas") or {}).get(kit.name) or {}
    making_ideas = (_age_minutes(ai.get("at")) <= MAKING_MINUTES
                    and len([x for x in ideas if x.get("kind") != "trend"]) <= int(ai.get("before") or 0))
    at = asked.get("trends") or {}
    try:
        trends_at = str(load_trends().get("at") or "")
    except Unreadable:
        trends_at = ""
    making_trends = _age_minutes(at.get("at")) <= MAKING_MINUTES and trends_at == str(at.get("before") or "")
    popup = False if unread == "ideas" else popup_due(kit, rec, ideas)   # (v38 fix) only the ideas can't be read: no pop-up
    return {"ideas": ideas, "trends": trends, "week": this_computer.strftime(t0, "%b %-d"),
            "making_ideas": making_ideas, "making_trends": making_trends, "popup": popup,
            "short": short_of(kit), "kit": kit.name, "today": t0.isoformat(), "unreadable": unread,
            # (v38 fix) the same stamp in every process (hashlib, not Python's own hash())
            "stamp": hashlib.sha1(json.dumps([ideas, [t["id"] for t in trends], making_ideas, making_trends, unread],
                                             default=str).encode("utf-8")).hexdigest()[:16]}


def _seen_words(day):
    """Her mock-up's "Seen Dec 1, 2026"."""
    try:
        return this_computer.strftime(date.fromisoformat(day), "%b %-d, %Y")
    except (TypeError, ValueError):
        return str(day or "")


POPUP_NEW_HOURS = 24      # a post kit made in the last day, with no ideas and no pop-up yet, gets the pop-up once


def popup_off_for_tests():
    """ours (v16 fix): the tests' switch. STUDIO_IDEAS_POPUP_FOR_TESTS=off (only a test, or GitHub's check, sets it)
    means no post kit page offers the ideas pop-up, so a test that presses a button on a kit page is never covered by
    it on a slow computer. Unset, or anything else, and the pop-up is offered exactly as before. ?ask=ideas still
    shows it on any kit."""
    return (os.environ.get("STUDIO_IDEAS_POPUP_FOR_TESTS") or "").strip().lower() == "off"   # ours (v16 fix)


def popup_due(kit, rec, ideas):
    """The pop-up on a post kit page right after the kit is made (Nicole, Dec 3): once per kit, only for a kit made in the
    last POPUP_NEW_HOURS (its record's "made", which every way a kit is made writes), with no ideas yet. Kits made before
    this was built never get it. Not for a single post or Your library."""
    if popup_off_for_tests():                                                    # ours (v16 fix)
        return False
    if rec.get("popup") or [x for x in ideas if x.get("kind") != "trend"]:
        return False
    try:
        import kit as kit_mod
        krec = kit_mod.load_rec(kit)
        if krec.get("singles") is True or krec.get("vault") is True or kit_mod.is_single(krec):
            return False
        return _age_minutes(krec.get("made")) <= POPUP_NEW_HOURS * 60
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def popup_done(kit, how):
    """The pop-up was answered (Copy, or "I'll create the posts myself"): never again for this kit. Copy also starts the
    "being made" sign."""
    with arrange.locked(lock_of(kit)):
        rec = load_ideas(kit)
        if not rec.get("popup"):       # (v38 fix) answered before: nothing is written again
            rec["popup"] = {"at": now(), "how": how}
            save_ideas(kit, rec)
    if how == "copy":                  # ours (v38 fix): a Copy starts the "being made" sign, answered before or not
        note_asked("ideas", kit)


def pick(kit, idea_id, on=True):
    """Tick or untick an idea (or a trend, by its id "t-...", which becomes an idea of this kit while it is picked)."""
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


# ---------- the page server's routes (posting_queue.py hands these here) ----------

GET_PATHS = ("/ideas-state", "/calendar-state", "/idea-open", CALENDAR_PAGE)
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
    """Where a calendar post opens: the REAL page with its draft (her round 7). A reel: its reel page, on that reel,
    with the idea's banner (&idea=). A carousel or stories: the designer on its design. A talking reel: the talking
    page. The draft is made first when there is none (her: "An idea opened before it has a draft gets its draft
    first"), from the idea's own example photos."""
    dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
    if dr.get("reel"):
        import reel_page
        code, out = reel_page.version_from_page({"op": "switch", "id": dr["reel"], "kit": kit.name})
        if code == 200:
            fill_notes(kit, dr["reel"], idea)        # a draft made before this, or a box left empty: the idea's words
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


def handle_get(handler, path, query):
    try:
        if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return _json(handler, {"ok": False}, 403)
        if path == CALENDAR_PAGE:
            import ideas_page
            code = 200
            try:
                body = ideas_page.calendar_page_html().encode("utf-8")
            except Unreadable:
                # ours (v38 fix): a plain page, never raw JSON, when the calendar can't be read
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
            try:
                f = date.fromisoformat(first) if first else None
            except ValueError:
                f = None
            return _json(handler, calendar_state(f))
        kit = arrange.kit_by_name(_one(query, "kit"))
        if kit is None:
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
        if path == "/ideas-state":
            st = kit_state(kit)
            # (v38 fix) an ideas.json that can't be read is never answered as a kit with no ideas
            return _json(handler, st, 503 if st.get("unreadable") == "ideas" else 200)
        if path == "/idea-open":
            if _cross_site(handler):
                return _json(handler, {"ok": False}, 403)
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
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": WORDS["didnt"]}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


ACTIONS = {"pick", "unpick", "place", "add", "move", "posted", "unposted", "asked", "popup"}


def handle_post(handler, path, query):
    """POST /ideas {action, kit?, id?, how?, day?}: a tick, Put them on my calendar, + Add to my calendar, a drag on
    the calendar, the Posted tick. Only from this server's own pages (the pickers' guard), every field checked."""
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
        if not isinstance(body, dict) or body.get("action") not in ACTIONS or set(body) - {"action", "kit", "id", "how", "day", "what"}:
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
        if a == "asked":
            what = body.get("what")
            if what not in ("drafts", "ideas", "trends"):
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            kit = arrange.kit_by_name(body.get("kit")) if what != "trends" else None
            if what != "trends" and kit is None:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
            note_asked(what, kit)
            return _json(handler, {"ok": True})
        if a in ("move", "posted", "unposted"):
            if not pid:
                return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if a == "move":
                ok, why = move(pid, body.get("day"))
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
            return _json(handler, {"ok": True, "placed": len(placed), "words": words,
                                   "go": f"{CALENDAR_PAGE}?kit={quote(kit.name)}&placed={len(placed)}&said={quote(words)}"
                                         f"&first={(first - timedelta(days=first.weekday())).isoformat()}"})
        if a == "add":
            c, why = add_one(kit, pid or "")
            if c is None:
                return _json(handler, {"ok": False, "words": why}, 409)
            day = this_computer.strftime(date.fromisoformat(c["date"]), "%A, %b %-d")
            idea = next((x for x in load_ideas(kit)["ideas"] if x["id"] == pid), {})
            return _json(handler, {"ok": True, "words": WORDS["added"].format(title=idea.get("title", ""), day=day),
                                   "state": kit_state(kit)})
        return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
    except (arrange.Busy, Unreadable):
        return _json(handler, {"ok": False, "words": WORDS["didnt"]}, 409)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"ideas: POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": WORDS["didnt"]}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


# ---------- the chat's commands ----------

def cmd_look(kit):
    rows = arrange.sheet_rows(kit)
    clips = footage_clips(kit)
    say(f"{shown(kit)}  ({kit.name})")
    say(f"PHOTOS: {len(rows)} numbered" + ("" if rows else " (none yet: run kit.py sheet first)"))
    say(f"SHEETS: kit.py sheet \"{kit.name}\" prints where the numbered contact sheets are. Read every sheet: ideas come only from what is really in the photos.")
    say(f"CLIPS: {len(clips)}" + (": " + ", ".join(clips) if clips else " (none: no behind the scenes reel ideas from clips; a 'You could film this' idea is fine)"))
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
    say(f"TRENDS THIS WEEK: {len(fresh)}" + ("" if fresh else " (none saved: \"What's trending right now?\" finds them)"))
    say("ALWAYS (Nicole, Dec 2): the whole shoot told in full three ways, the best, most engaging photos in an order that flows:"
        " a Photo reel, a Carousel and Stories, each marked \"whole\": true, besides the detail and side ideas.")
    say("WORDS: never assume anyone's gender: \"her little one\", \"her baby\", \"their kids\", unless the photographer has said who's who.")
    say("THEN: write the ideas to a file (UTF-8 JSON, the shape in parts/ideas.md) and run: ideas.py save \"" + kit.name + "\" --file <that file>")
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
        say(f"Every {shown(kit)} idea on the calendar has its draft. Nothing to make.")
        return 0
    say(f"{len(need)} draft{'s' if len(need) != 1 else ''} to make for {shown(kit)} (each opens on the calendar as it is done):")
    for x, c in need:
        k = KINDS.get(x["kind"], {}).get("tag", x["kind"])
        say(f"  {x['id']}  {c['date']}  {k}: {x['title']}" + (f"  · feeling: {x['feel']}" if x.get("feel") else ""))
        say(f"        example photos: {','.join(str(n) for n in x.get('photos') or [])}")
    say("FOR EACH, by its kind (Nicole, Dec 2: drafts must be good enough to keep, never basic):")
    say("  PHOTO REEL: pick and order the photos (read the sheets; the reel skill's marks, + Longer, - Quicker), then")
    say(f"     ideas.py draft \"{kit.name}\" --idea <id> --photos \"7+,2,11-,4\"")
    say("  BEHIND THE SCENES / B-ROLL: a real footage look first (the reel skill's \"Look through my footage\": footage.py scan,"
        " read every sheet, close looks, choose 3-4 s moments for THIS idea), the moments in a file, then")
    say(f"     ideas.py draft \"{kit.name}\" --idea <id> --photos \"...\" --moments-file <file>   (it refuses without one)")
    say("  CAROUSEL / STORIES: designed with the designer's own layouts (ideas.py layouts --kind carousel|stories): choose the"
        " layouts that fit the idea and the photos, a wide photo in a wide frame, an opener that stops the scroll, variety, a closer, then")
    say(f"     ideas.py draft \"{kit.name}\" --idea <id> --design '[{{\"layout\": \"tp-layered\", \"photos\": [12, 3, 40, 7]}}, ...]'")
    say("  TALKING / VOICEOVER: no order needed (they record first): ideas.py draft ... --idea <id> --photos \"the photos to lay over\".")
    return 0


def cmd_calendar():
    st = calendar_state(weeks=8)
    if not st["posts"]:
        say("Nothing on the calendar yet.")
        return 0
    for p in st["posts"]:
        say(f"  {p['date']}  {p['id']:>8}  {p['short']}: {p['title']}  ·  {p['words']}")
    return 0


def _queue_calendar_in_step():
    """(v38 fix) after a move or a posted tick from the chat, the posting-day reminders are brought into step as the
    posting queue's own commands do (posting_queue.calendar_in_step: never raises, never waits on Calendar)."""
    try:
        import posting_queue as pq
        pq.calendar_in_step()
    except (Exception, SystemExit):  # noqa: BLE001
        pass


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nm in ("look", "show", "drafts"):
        s = sub.add_parser(nm)
        s.add_argument("kit")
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
                say(f"SAVED: {len(ts)} trend{'s' if len(ts) != 1 else ''} for the week of {today().isoformat()}. Every post kit's page shows them under its ideas.")
                return 0
            ts = fresh_trends()
            say(f"{len(ts)} fresh trend{'s' if len(ts) != 1 else ''}:" if ts else "No fresh trends saved (only the last two weeks count).")
            for t in ts:
                say(f"  {t['id']}  {t['title']}  ·  {t['sound']}  ·  seen {t['seen']} ({t['source']})")
            return 0
        if a.cmd == "calendar":
            return cmd_calendar()
        if a.cmd == "layouts":
            say(f"The {'stories' if a.kind == 'stories' else 'carousel'} designer's layouts (id, name, slides, photos: each frame's shape and slide, in the order photos fill them):")
            for line in layouts_text(a.kind):
                say(line)
            say("A design is a list of these in slide order, each with exactly as many photos as it has frames: "
                "[{\"layout\": \"tp-layered\", \"photos\": [12, 3, 40, 7]}, {\"layout\": \"cs-border\", \"photos\": [55]}]. "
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
        kit = kit_by_words(a.kit)
        if kit is None:
            say(f"STOP: no post kit matches \"{a.kit}\" (posts.py list names them).")
            return 1
        if a.cmd == "look":
            return cmd_look(kit)
        if a.cmd == "show":
            return cmd_show(kit)
        if a.cmd == "drafts":
            return cmd_drafts(kit)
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
        # ours (v38 fix): another program had the record, or a file couldn't be written
        say(f"STOP: that couldn't be saved just now ({e.__class__.__name__}). Try again in a moment.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
