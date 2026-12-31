#!/usr/bin/env python3
"""The Assistant's home page."""
import argparse
import errno
import html
import json
import os
import sys
import threading
import time
from datetime import datetime, date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand
import look
import home_base
import backup_popup
import about_you
import this_computer
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
JOURNEY = HOME / "journey.json"
PAGE = HOME / "home.html"
CATEGORIES = ("backup", "posts", "queue", "posting", "reel", "folder", "tile")
ANSWERED_BY_PAGE = ("tile", "backup")


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def now():
    return datetime.now().isoformat(timespec="seconds")


_JOURNEY_LOCK = threading.RLock()


def load_journey():
    for i in range(25):
        try:
            if not JOURNEY.exists():
                break
            return json.loads(JOURNEY.read_text(encoding="utf-8"))
        except ValueError:
            break
        except PermissionError:
            if not this_computer.WINDOWS or i == 24:
                raise
            time.sleep(0.01 * (i + 1))
    return {"clicks": [], "done": {}, "hellos": {"first": None, "count": 0}}


def save_journey(j):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = JOURNEY.with_name(f"{JOURNEY.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(j, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, JOURNEY)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def record_click(item):
    if item not in CATEGORIES:
        return False
    with _JOURNEY_LOCK:
        j = load_journey()
        j["clicks"].append({"at": now(), "item": item, "seen": False})
        j["clicks"] = j["clicks"][-50:]
        save_journey(j)
    return True


def record_done(category, note=None):
    with _JOURNEY_LOCK:
        j = load_journey()
        d = j["done"].setdefault(category, {"first": None, "count": 0})
        d["first"] = d["first"] or now()
        d["last"] = now()
        d["count"] += 1
        if note:
            d["note"] = note
        save_journey(j)
    return d


def pending():
    j = load_journey()
    out = []
    for c in j["clicks"]:
        if c.get("seen") or c.get("item") in ANSWERED_BY_PAGE:
            continue
        d = j["done"].get(c["item"]) or {}
        out.append({"item": c["item"], "at": c["at"], "first_time": not d.get("count"),
                    "times_before": d.get("count", 0), "last_done": d.get("last"), "last_note": d.get("note")})
    return out


def mark_seen():
    with _JOURNEY_LOCK:
        j = load_journey()
        for c in j["clicks"]:
            c["seen"] = True
        save_journey(j)


HELLO_WORDS = {
    "first": "They have never been here. Introduce yourself with the first-time script in the skill. No rundown of the day.",
    "new": "They've said hello before but haven't done anything yet. One warm line and the one first step. No introduction again, no rundown.",
    "getting-started": "They've done one side but not the other. Never what is due or late: a card that is in, if there is one, then one line inviting them to what they haven't tried.",
    "settings-unreadable": "Their settings can't be read right now, and nothing was changed. They are NOT new: no introduction and no first step. Say so in one plain line, then run studio_file.py found and read back what it shows; adopt it only on their yes.",
    "regular": "They know their way around. A warm line and a card that is in, if there is one; never what is due, late or waiting to post. Then what they can say next.",
}


def hello(mark=False):
    j = load_journey()
    h = j.get("hellos") or {"first": None, "count": 0}
    g = gather()
    done = {c: d for c, d in (j.get("done") or {}).items() if d.get("count")}
    did = {"backup": bool(g["setup"] or done.get("backup")),
           "posts": bool(done.get("posts") or done.get("reel") or g["kits"]
                         or any(c.get("item") == "tile" for c in j.get("clicks") or []))}
    if not (did["backup"] or did["posts"] or done):
        stage = "first" if not h.get("count") else "new"
    elif did["backup"] and did["posts"]:
        stage = "regular"
    else:
        stage = "getting-started"
    if home_base.settings_unreadable():
        stage = "settings-unreadable"
    out = {"stage": stage, "what_to_say": HELLO_WORDS[stage], "hellos_before": h.get("count", 0),
           "name": brand.own_name(), "card_in": bool(g["card"]),
           "not_tried": [k for k in ("backup", "posts") if not did[k]],
           "done": {c: {"times": d["count"], "last_note": d.get("note")} for c, d in done.items()}}
    try:
        import posting_queue
        trouble = posting_queue.queue_trouble()
    except (Exception, SystemExit):
        trouble = ""
    if trouble:
        out["posting_queue"] = trouble
    if mark:
        with _JOURNEY_LOCK:
            j = load_journey()
            h = j.get("hellos") or {"first": None, "count": 0}
            h["first"] = h.get("first") or now()
            h["last"] = now()
            h["count"] = h.get("count", 0) + 1
            j["hellos"] = h
            save_journey(j)
    return out


def card_in():
    pretend = os.environ.get("STUDIO_CARD_FOR_TESTS")
    if pretend:
        name, _, n = pretend.partition(":")
        return {"name": name, "files": int(n)} if n.isdigit() else None
    import studio_file
    for c in studio_file.cards_in():
        n = 0
        for root, _, files in os.walk(Path(c["path"]) / "DCIM"):
            n += len([f for f in files if not f.startswith(".")])
            if n > 20000:
                break
        return {"name": c["shown"], "files": n}
    return None


def fingerprint():
    parts = []
    try:
        import fresh
        parts.append(str(fresh.code_stamp()))
    except Exception:
        parts.append("?")
    for f in ("studio.json", "queue.json", "posting.json", "kit-archive.json", "posting-url.txt", "calendar.json", "about-you.json"):
        try:
            parts.append(str(int((HOME / f).stat().st_mtime)))
        except OSError:
            parts.append("-")
    try:
        import posts
        h = posts.home()
        parts.append(str(int((h / posts.CONTENT_NAME).stat().st_mtime)) if h and (h / posts.CONTENT_NAME).is_dir() else "nohome")
    except Exception:
        parts.append("?")
    try:
        c = card_in()
        parts.append(c["name"] if c else "nocard")
    except Exception:
        parts.append("?")
    return "|".join(parts)


def gather():
    g = {"today": date.today().strftime("%A, %B ") + str(date.today().day), "notes": [], "due": [], "tank": None,
         "card": None, "recent": [], "kits": [], "home_folder": None, "setup": False, "done": load_journey()["done"], "waiting": 0}
    try:
        import studio_file
        g["setup"] = bool(studio_file.load().get("drives", {}).get("session"))
    except Exception:
        pass
    try:
        import edit_queue
        q = edit_queue.load()
        for n, s in edit_queue.heads_up(q):
            g["notes"].append(("late" if n < 0 else "soon", f"{edit_queue.shown_name(s)}: {edit_queue.due_words(s.get('due'))}"))
        g["waiting"] = len(edit_queue.waiting(q))
        for s in edit_queue.waiting(q)[:4]:
            g["due"].append({"name": edit_queue.shown_name(s), "due": edit_queue.due_words(s.get("due")), "late": bool(s.get("due")) and s["due"] < date.today().isoformat()})
        shoots = sorted(q["shoots"], key=lambda s: (s.get("shot") or "", s.get("added", "")), reverse=True)
        for s in shoots[:6]:
            g["recent"].append({"id": s["id"], "name": edit_queue.shown_name(s), "shot": s.get("shot"), "count": s.get("count"),
                                "thumbs": [t for t in (s.get("thumbs") or [])[:3] if (HOME / t).exists()], "status": s.get("status"),
                                "report": bool(s.get("studio"))})
        backed = [s for s in q["shoots"] if s.get("studio")]
        if backed:
            last = max(backed, key=lambda s: s.get("added", ""))
            same = [s for s in backed if edit_queue.same_backup(s.get("studio"), last["studio"])]
            g["last_backup"] = {"when": (last.get("added") or "")[:10], "shoots": len(same), "photos": sum(s.get("count") or 0 for s in same),
                                "clips": sum(s.get("clips") or 0 for s in same)}
    except (Exception, SystemExit):
        pass
    try:
        import posting_queue
        p = posting_queue.load()
        if p.get("pieces") or p.get("interval"):
            g["tank"] = posting_queue.tank_words(p)
        for r in posting_queue.reminders(p):
            g["notes"].append(("post", r if isinstance(r, str) else r.get("words", "")))
    except (Exception, SystemExit):
        pass
    try:
        import posts
        h = posts.home()
        if h:
            g["home_folder"] = str(h)
            g["kits"] = [k for k in posts.kits(h) if k.get("kit") or (Path(k["path"]) / ".kit" / "kit.json").is_file()][:6]
    except Exception:
        pass
    try:
        g["card"] = card_in()
    except Exception:
        pass
    return g


SAY = {"backup": home_base.WORDS["b_say"], "posts": home_base.WORDS["m_say"], "setup": "set up my Assistant folder"}

WORDS = {
    "hello_plain": "Hello.",
    "s3_n": "Turn your shoots <em>into posts</em>",
    "s3_p": "Turn your shoot into reels, carousels, and stories.",
    "t_reel": "Reels",
    "t_carousel": "Carousels",
    "t_stories": "Stories",
    "t_kits": "Post kits",
    "s1_n": "Back up <em>a card</em>",
    "s1_p": "Copies your card to your drive, checks every photo, and sorts it into shoots.",
    "pc_n": "Your posting <em>calendar</em>", "pc_p": "What you're posting, and when.", "pc_go": "Open your calendar →",
    "s2_n": "My editing <em>queue</em>",
    "s2_p": "The shoots you need to edit and when they're due.",
    "s4_n": "Your <em>grid</em>",
    "s4_p": "A quick look at your feed, and what's coming next.",
    "s4_go": "See your grid →",
    "s4_grid": "Your grid, newest first",
    "n4_ask": "Did you post {who} {kind}?",
    "n4_set_for": "It was set for {day}.",
    "n4_yes": "Yes, posted", "n4_move": "Move it",
    "n4_next": "Next up: {title}",
    "n4_next_small": "{day} · {stage}",
    "n4_cal_none": "Nothing on your calendar yet",
    "n4_cal_none_small": "Open a post kit and put a post on your calendar",
    "n4_posted": "Posted. Nice!",
    "how_q": "How it works",
    "how_h": "How it <span>works.</span>",
    "how_sub": "Here's how we'll work together, from the card to your feed.",
    "how_1": "Back up your card", "how_1p": "Put your card in and press Start. I copy every photo to your drive, check each one, and sort your shoots.",
    "how_2": "Add it to your editing queue", "how_2p": "Edit wherever you edit. Your editing queue keeps track of every shoot and when it's due.",
    "how_3": "Make your posts", "how_3p": "Bring your finished photos and videos into a post kit or a single post. Make the posts yourself, or ask me for ideas and I'll draft them for you.",
    "how_4": "Post", "how_4p": "Your posting calendar shows what goes out when, and your grid shows how your feed will look. You post it yourself.",
    "how_home": "<b>Your home screen and every page it opens</b> are where you see and make everything.",
    "how_chat": "<b>The chat box</b> is where you type or talk to your Assistant.",
    "how_think": "The chat box is where I do the thinking: ideas for a shoot, drafts, editing your videos, picking your best photos and going through your footage. When a page needs you to ask me something, it shows a short line for you to copy into your chat box.",
    "how_line": "Give me ideas for <u>your shoot</u>",
    "how_copy": "Copy", "how_done": "✓ Your ideas are ready",
    "how_s1": "1. Press Copy on the page", "how_s2": "2. Paste it in your chat box and press Enter", "how_s3": "3. It shows up back on the page",
    "how_got": "Got it", "how_course": "Watch the lessons in your course →",
    "n1_card": "A card is in",
    "n1_card_small": "{name} · about {files} files",
    "n1_last": "Last backup {day}",
    "n1_last_small": "{count}, every one checked",
    "n1_none": "No backups yet",
    "n1_none_small": "Put a card in to start",
    "n2_one": "1 shoot waiting",
    "n2_many": "{n} shoots waiting",
    "n2_due": "{name} · due {day}",
    "n2_none": "All caught up",
    "n2_none_small": "Nothing waiting to edit",
    "n4_today": "Today: {who} {kind}",
    "n4_late_too": "{who} {kind} is late too",
    "n4_ready": "{n} ready to go",
    "n4_waiting": "{who} {kind} is waiting",
    "n4_was_down": "It was down for {day}",
    "n4_none": "Nothing lined up yet",
    "n4_none_small": "Make posts, then add them here",
    "n4_days": "About {n} days of posts",
    "rc_t": "Your {label}, <em>{word}</em>",
    "watch": "Watch",
    "rc_hide_title": "Hide",
    "rc_hide_aria": "Hide the monthly recap",
    "rc_month": "Hide it for this month",
    "rc_all": "Stop showing monthly recaps",
    "rc_show": "Show my monthly recap",
    "yr_b": "Your {year}, <em>wrapped.</em>",
    "yr_small": "Your year with the Assistant, story by story. Ready to share.",
    "mk_reel": "Create a <em>reel</em>",
    "mk_carousel": "Create a <em>carousel</em>",
    "mk_stories": "Create your <em>stories</em>",
    "mk_captions": "Write your <em>captions</em>",
    "mk_sub": "Start something new, or pick a post kit.",
    "mk_new": "Build a new post kit",
    "mk_new_small": "Pick the folder with your finished photos",
    "mk_one": "Just one video",
    "mk_shoots": "Your most recent post kits",
    "mk_more": "Search to find any of your {n} post kits.",
    "mk_vault": "My vault",
    "mk_vault_small": "Mix photos and clips from all your shoots",
    "mk_find": "Search your post kits",
    "mk_nothing": "Nothing matches \"{q}\".",
    "mk_close": "Close",
    "mk_photos": "{n} photos",
}
OUR_WORDS = {
    "pc_cant": "I can't read your calendar right now.",
    "pc_none": "Nothing coming up",
    "mk_sub_none": "Start something new.",
    "n1_last_plain": "{count}",
    "n1_last_sample": "Keep the card: this was a sample",
    "n1_last_look": "Something needs a look: see the report",
    "n4_no_rhythm": "No posting rhythm set yet",
    "n4_day": "About 1 day of posts",
    "n4_single": "single post",
    "rc_watch_aria": "Watch your {label} recap",
    "yr_watch_aria": "Watch your {year}, story by story",
    "rc_didnt": "That didn't work. Try again in a moment.",
    "t_aria": "{word}: make them from one of your shoots",
    "t_kits_aria": "{word}: every post kit you have, and how to make one",
    "mk_photo": "{n} photo",
    "mk_picking": "Pick the folder in the window that opened. Your photos are copied, never moved.",
    "mk_list_cant": "Couldn't load your shoots. Try again in a moment.",
    "mk_didnt": "That didn't work. Try again in a moment.",
    "mk_one_small": "Pick one video from anywhere on your computer. No shoot or folder needed.",
    "mk_new_small_box": "Add the finished photos and videos from your shoot. One, ten or all of them.",
    "mk_single_post": "Create a single post",
    "mk_single_post_small": "When you just want to make one post, not a whole post kit",
    "mk_singles_n": "{n} posts",
    "mk_singles_1": "1 post",
    "mk_one_ask": "What kind of video is it?",
    "mk_one_talk": "Talking to camera",
    "mk_one_talk_small": "You talk in it. It opens as a talking reel.",
    "mk_one_clip": "A clip, no talking",
    "mk_one_clip_small": "It opens as a B-roll reel, cut on the beat of your song.",
    "mk_one_picking": "Pick your video in the window that opened. It's copied, never moved.",
    "mk_one_back": "Back to your shoots",
    "mk_singles": "Single posts",
    "mk_single_talk": "Talking to camera",
    "mk_single_clip": "A clip",
    "mk_name_label": "A new name for this shoot",
    "mk_name_go": "Use this name",
    "mk_ask": "Captions for a reel or a carousel?",
    "mk_ask_reel": "Reel",
    "mk_ask_carousel": "Carousel",
}

def W(key):
    return WORDS[key] if key in WORDS else OUR_WORDS[key] if key in OUR_WORDS else home_base.W(key)


RECAP = HOME / "home-recap.json"
RECAP_PREV = HOME / "home-recap.prev.json"
_RECAP_LOCK = threading.Lock()
POST_CAP = 2000


def recap_hide():
    try:
        d = json.loads(RECAP.read_text(encoding="utf-8"))
        h = d.get("hide") if isinstance(d, dict) else ""
    except (OSError, ValueError):
        return ""
    return h if h == "all" or _month_ok(h) else ""


def _month_ok(m):
    return isinstance(m, str) and len(m) == 7 and m[:2] == "20" and m[2:4].isdigit() and m[4] == "-" and m[5:] in tuple("%02d" % i for i in range(1, 13))


def recap_hidden(month):
    h = recap_hide()
    return h == "all" or (bool(month) and h == month)


def set_recap_hide(hide):
    if hide not in ("all", "") and not _month_ok(hide):
        raise ValueError("not a month")
    with _RECAP_LOCK:
        if recap_hide() == hide and (hide or not RECAP.exists()):
            return hide
        HOME.mkdir(parents=True, exist_ok=True)
        mark = f"{os.getpid()}-{threading.get_ident()}"
        if RECAP.is_file():
            tmp = RECAP_PREV.with_name(f"{RECAP_PREV.name}.{mark}.tmp")
            tmp.write_bytes(RECAP.read_bytes())
            this_computer.replace(tmp, RECAP_PREV)
        tmp = RECAP.with_name(f"{RECAP.name}.{mark}.tmp")
        try:
            tmp.write_text(json.dumps({"hide": hide, "changed": now()}, indent=1), encoding="utf-8")
            this_computer.replace(tmp, RECAP)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
        return hide


_NOT_A_NAME = ("The", "At", "A", "An", "My", "Our", "Test", "Home", "Family", "Fall", "Spring", "Summer", "Winter", "Holiday", "Christmas")


def who(name):
    name = str(name or "").strip()
    try:
        import vault
        if vault.who(name) is not None:
            return name
        import single_posts
        if name == single_posts.NAME or single_posts.is_standing_name(name):
            return name
    except Exception:
        pass
    first = (name.split() or [""])[0]
    if len(first) > 1 and first[0].isupper() and first[1:].islower() and first.isalpha() and first.isascii() and first not in _NOT_A_NAME:
        return first + "’s"
    return name


def short_day(iso):
    try:
        d = date.fromisoformat(str(iso)[:10])
        return d.strftime("%b ") + str(d.day)
    except ValueError:
        return ""


def _today():
    try:
        import edit_queue
        return edit_queue.today()
    except Exception:
        return date.today()


class _Photos:

    def __init__(self):
        self.by_kit, self.need = {}, {}

    def _kit(self, name):
        if name not in self.by_kit:
            got = {}
            try:
                import arrange
                import kit as kit_mod
                kit = arrange.kit_by_name(name)
                if kit is not None:
                    rows = arrange.sheet_rows(kit)
                    photos, _ = arrange.page_photos(kit, kit_mod.load_rec(kit), rows)
                    got = {"kit": kit, "rows": rows, "photos": {p["n"]: p for p in photos}}
            except (Exception, SystemExit):
                got = {}
            self.by_kit[name] = got
        return self.by_kit[name]

    def one(self, name, n):
        k = self._kit(name)
        p = (k.get("photos") or {}).get(n)
        if not p or (p["missing"] and not p["have"]):
            return None
        if not p["have"]:
            self.need[name] = k
        return {"kit": name, "n": n, "v": p["v"], "way": p.get("way") or ""}

    def start(self):
        for k in self.need.values():
            try:
                import arrange
                if not arrange.cant_make(k["kit"], k["rows"]):
                    arrange.start_previews(k["kit"])
            except (Exception, SystemExit):
                pass


def photo_src(p):
    return "/kit-photo?kit=%s&n=%d&size=s&v=%s" % (quote(p["kit"], safe=""), p["n"], quote(p.get("v") or "", safe=""))


def _thumb_src(t):
    try:
        if not isinstance(t, str) or not t.startswith(("posting-thumbs/", "feed/")) or "\\" in t or ".." in t.split("/"):
            return None
        if not (HOME / t).is_file():
            return None
        return "/" + quote(t, safe="/")
    except (OSError, ValueError):
        return None


import home_photos
HELLO_MOST = home_photos.HELLO_MOST
HELLO_FEW = home_photos.HELLO_FEW
TILE_CANDS = home_photos.TILE_CANDS


def _shoots(got):
    try:
        listed = {k["folder"] for k in home_base.kits() if not k["archived"]}
    except (Exception, SystemExit):
        listed = set()
    kits = [k for k in (got or {}).get("kits", []) if k.get("folder") in listed and not k.get("vault")]
    kits.sort(key=lambda k: (k.get("date") or "", k.get("folder") or ""), reverse=True)
    return home_photos.shoots_from(kits)


def photo_set(pics, shoots, first=None, now=None):
    st = home_photos.current(shoots, pics, now=now, first=first)
    hello = []
    for k, n in st["hello"]:
        p = pics.one(k, n)
        if p:
            hello.append({"kit": k, "n": p["n"], "v": p["v"]})
    tiles = []
    for t in st["tiles"]:
        cands = [{"n": p["n"], "v": p["v"]} for p in (pics.one(t["kit"], n) for n in t.get("cands") or []) if p] if t else []
        tiles.append({"kit": t["kit"], "cands": cands} if cands else {})
    return hello, tiles


def _turns(lists, most):
    out, r = [], 0
    while len(out) < most and any(r < len(x) for x in lists):
        for x in lists:
            if r < len(x) and len(out) < most:
                out.append(x[r])
        r += 1
    return out


def hello_photos(pics, shoots, first=None):
    order = sorted(shoots, key=lambda s: s[0] != first)
    wide, other = [], []
    for folder, favs in order:
        w, o = [], []
        for n in favs:
            p = pics.one(folder, n)
            if p:
                (w if p.get("way") == "wide" else o).append({"kit": folder, "n": p["n"], "v": p["v"]})
        wide.append(w)
        other.append(o)
    out = _turns(wide, HELLO_MOST)
    if len(out) < HELLO_FEW:
        out += _turns(other, HELLO_MOST - len(out))
    return out


def tile_photos(pics, shoots, skip=()):
    if not shoots:
        return []
    used = set(skip)
    out = []
    for i, _make in enumerate(TILES):
        folder, favs = shoots[i % len(shoots)]
        ps = [p for p in (pics.one(folder, n) for n in favs) if p]
        fresh = [p for p in ps if (folder, p["n"]) not in used]
        cands = [{"n": p["n"], "v": p["v"]} for p in (fresh or ps)][:TILE_CANDS]
        if len(shoots) < len(TILES):
            share = max(1, len(cands) // -(-(len(TILES) - i) // len(shoots)))
            cands = cands[:share]
        used.update((folder, c["n"]) for c in cands)
        out.append({"kit": folder, "cands": cands} if cands else {})
    return out


def grid_now(st=None):
    import ideas
    st = st or ideas.calendar_state()
    shown = set(st.get("grid_posted") or [])
    posts = [p for p in st["posts"] if p["group"] != "stories" and (p["stage"] != "posted" or p["id"] in shown)]
    iso = st["today"]
    up = sorted(p["date"] for p in posts if p["date"] >= iso and p["stage"] != "posted")
    cut = up[1] if len(up) > 1 else (up[0] if up else iso)
    near = sorted((p for p in posts if p["date"] <= cut), key=lambda p: (p["date"], p["id"]), reverse=True)
    out = []
    for p in near:
        u = p.get("thumb") if not p.get("film") else None
        if u and u.startswith("/") and ".." not in u.split("/") and u not in out:
            out.append(u)
    for u in st.get("feed_all") or []:
        if u not in out:
            out.append(u)
    return out[:6]


def facts(force_year=False, start=False):
    day = _today()
    iso = day.isoformat()
    f = {"today": day.strftime("%A, %B ") + str(day.day), "me": "", "card": None, "backup": None, "queue": [], "kits": 0,
         "newest": None, "posting": {"today": [], "late": [], "posted_week": [], "ready": 0, "per_week": None},
         "year": None, "recap": None, "recap_hidden": False, "year_bar": None,
         "hello": None, "hello_photos": [], "tiles": [], "grid": []}
    pics = _Photos()
    f["settings"] = home_base.settings_unreadable()
    try:
        f["card"] = card_in()
    except Exception:
        pass
    try:
        import edit_queue
        q = edit_queue.load()
        backed = [s for s in q["shoots"] if isinstance(s, dict) and s.get("studio")]
        if backed:
            last = max(backed, key=lambda s: s.get("added") or "")
            same = [s for s in backed if edit_queue.same_backup(s.get("studio"), last["studio"])]
            b = {"when": (last.get("added") or "")[:10], "photos": sum(s.get("count") or 0 for s in same if isinstance(s.get("count"), int)),
                 "clips": sum(s.get("clips") or 0 for s in same if isinstance(s.get("clips"), int)), "state": "unknown"}
            try:
                rec = home_base.records_today(last["studio"], home_base.note_of(last))
                if rec:
                    n = [home_base.counts_of(s, rec) for s in same]
                    b["photos"], b["clips"] = sum(x for x, _ in n), sum(y for _, y in n)
                st = home_base.backup_status(rec) if rec else {"known": False}
                if st.get("known"):
                    b["state"] = "sample" if st.get("sample") else "safe" if st.get("safe") is True else "look"
                    if st.get("words") and b["state"] == "look":
                        b["words"] = st["words"]
            except Exception:
                pass
            f["backup"] = b
        for s in edit_queue.waiting(q):
            due = s.get("due") if isinstance(s.get("due"), str) else None
            try:
                due_in = (date.fromisoformat(due) - day).days if due else None
            except ValueError:
                due, due_in = None, None
            f["queue"].append({"name": str(edit_queue.shown_name(s) or ""), "due": due, "due_in": due_in})
    except (Exception, SystemExit):
        pass
    got = None
    try:
        import wrapped
        got = wrapped.gather()
        f["me"] = got.get("me") or ""
    except (Exception, SystemExit):
        got = None
    try:
        kits = [k for k in home_base.kits() if not k["archived"]]
        f["kits"] = len(kits)
        if kits:
            k = kits[0]
            favs = next((x["favs"] for x in (got or {}).get("kits", []) if x["folder"] == k["folder"]), [])
            f["newest"] = {"short": look.short_name(look.kit_shown(k["folder"])) or k["folder"], "photo": pics.one(k["folder"], favs[0]) if favs else None}
    except (Exception, SystemExit):
        pass
    if got:
        try:
            import wrapped
            y = wrapped.data(year=str(day.year), got=got, day=day)
            last = max(y["shoots"], key=lambda s: s.get("date") or "", default=None)
            top = next((s for s in y["shoots"] if s["name"] == y["top"]), None) if y["top"] else None
            f["year"] = {"y": str(day.year), "reels": y["totals"]["reels"], "photos": y["totals"]["photos"],
                         "newest": last["short"] if last else "", "top": top["short"] if top else ""}
            ans = wrapped.home_answers(day=day, force_year=force_year, got=got)
            if ans.get("recap"):
                r = ans["recap"]
                f["recap"] = {"month": r["month"], "label": r["label"], "word": r["word"], "chips": list(r["chips"]), "url": r["url"],
                              "photos": [p for p in (pics.one(x["kit"], x["n"]) for x in r["photos"]) if p][:3]}
                f["recap_hidden"] = recap_hidden(r["month"])
            if ans.get("year"):
                yd = wrapped.data(year=ans["year"]["year"], got=got, day=day)
                fan = []
                for s in yd["shoots"]:
                    fan += [p for p in (pics.one(s["name"], n) for n in s["favs"][:2]) if p]
                    if len(fan) >= 3:
                        break
                if yd["shoots"]:
                    f["year_bar"] = {"year": ans["year"]["year"], "url": ans["year"]["url"], "photos": fan[:3]}
        except (Exception, SystemExit):
            pass
    try:
        import ideas
        st = ideas.calendar_state()
        a = (st.get("ask") or [None])[0]
        if a:
            p = next((x for x in st["posts"] if x["id"] == a["id"]), {})
            f["posting"]["ask"] = {"id": a["id"], "who": p.get("who") or "", "kind": p.get("kindword") or "post",
                                   "date": a["when"], "thumb": a.get("thumb")}
        f["posting"]["away"] = st.get("away")
        nx = next((x for x in st["posts"] if x["id"] == st.get("next")), None)
        if nx:
            f["posting"]["next"] = {"title": nx["title"], "date": nx["date"], "stage": nx["stage"],
                                    "thumb": nx["thumb"] if not nx.get("film") and ".." not in str(nx["thumb"]).split("/") else None}
        f["grid"] = grid_now(st)
    except (Exception, SystemExit):
        pass
    try:
        shoots = _shoots(got)
        bare = not any(pics.one(k, n) for k, ns in shoots for n in ns)
    except (Exception, SystemExit):
        shoots, bare = [], None
    try:
        import hello_lines
        f["hello"] = hello_lines.pick(samples=bare)
    except (Exception, SystemExit):
        f["hello"] = None
    try:
        first = (f.get("hello") or {}).get("kit")
        f["hello_photos"], f["tiles"] = photo_set(pics, shoots, first)
    except (Exception, SystemExit):
        pass
    f["samples"] = None
    if not f["hello_photos"] and not any(f["tiles"]):
        try:
            import samples
            f["samples"] = samples.for_home()
        except (Exception, SystemExit):
            f["samples"] = None
    if start:
        pics.start()
    return f


HOME_LOOK = look.SEARCH_MAG + r"""
:root{--accent:#D9603A;--cream:#EDEAE4;--paper:#F5F3EF;--tan:#DED8CD;--ink:#111;--ink-2:#6E6A64;--line:rgba(17,17,17,.14);
--placeholder:#D3CDC4;--late:#B3402A;--name-on-photo:#FFB08F;
--coral:#D9603A;--coral-2:#D9603A;--coral-l:#E2DED6;--sand-l:#E2DED6;
--sans:"Helvetica Neue",Helvetica,Arial,sans-serif;--ease:cubic-bezier(.2,.7,.2,1);--corner:2px}
"""

CSS_EXTRA = home_base.CSS + HOME_LOOK + r"""
html,body{background:var(--cream)}
body{color:var(--ink);font:400 15px/1.5 var(--sans);letter-spacing:-.01em}
.wrap{max-width:1180px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 1rem}html{scrollbar-gutter:stable}
.bar{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto auto;align-items:center;gap:1.4rem;box-sizing:border-box;height:58px;min-height:0;padding:28px 0 10px;border-bottom:1.5px solid #16161A}
.brand{white-space:nowrap;min-width:0}
.brand b{font:700 12px/1.5 var(--sans);letter-spacing:.04em;text-transform:uppercase;color:var(--accent)}
.brand small{display:inline;margin:0 0 0 .35em;font:400 12px/1.5 var(--sans);letter-spacing:.04em;text-transform:none;color:#16161A}
.bar .when{margin:0;font:400 12px/1.5 var(--sans);letter-spacing:.04em;color:#16161A;text-align:right}
.bar .fold{display:inline-flex;align-items:baseline;gap:.8em;flex-direction:row-reverse}
.bar .lnk{font:400 12px/1 var(--sans);letter-spacing:-.01em;color:var(--ink);background:none;border:0;padding:4px 0;cursor:pointer;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
@media(max-width:560px){.bar{grid-template-columns:minmax(0,1fr) auto}.bar .when{display:none}}
.offline{margin:.6rem 0 0;color:var(--late);font-size:13px}
.hello{position:relative;margin-top:10px;height:clamp(200px,24vh,290px);overflow:hidden;color:#fff;display:flex;align-items:flex-end;padding:clamp(1rem,3vw,2rem) clamp(1.1rem,3.4vw,2.4rem);background:var(--placeholder)}
.hello.photo{background:#222}
.hello .bgs{position:absolute;inset:0;overflow:hidden}
.hello .bgs img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0}
.hello .bgs img.on{opacity:1}
.hello .bgs img:not([src]){display:none}
.hello::after{content:'';position:absolute;inset:0;background:linear-gradient(to top,rgba(0,0,0,.6),rgba(0,0,0,.1) 70%);pointer-events:none}
.hello .tx{position:relative;z-index:1;max-width:46em;min-width:0}
.hello .samplenote{position:absolute;top:10px;right:12px;z-index:1;margin:0;font-size:11px;line-height:1.3;color:#fff;background:rgba(0,0,0,.45);padding:4px 8px;max-width:calc(100% - 24px)}
.hello .samplenote[hidden]{display:none}
.hello h2{margin:0;font:700 clamp(26px,3vw,40px)/1.04 var(--sans);letter-spacing:-.01em;overflow-wrap:anywhere}
.hello em{font:inherit;font-style:normal;color:var(--name-on-photo)}
.hello p{margin:.4rem 0 0;font-size:15px;color:#fff;overflow-wrap:anywhere}
.hello p em{font-weight:400}
h1.big{margin:18px 0 0;font:700 clamp(26px,2.6vw,38px)/1.05 var(--sans);letter-spacing:-.01em}
h1.big em{font:inherit;font-style:normal;color:var(--accent)}
.sub{margin:.3rem 0 0;font-size:15px;color:var(--ink-2);max-width:40em}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px}
@media(max-width:760px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
.tl{position:relative;display:block;height:clamp(130px,16vh,210px);overflow:hidden;background:var(--placeholder);color:#fff;text-decoration:none}
.tl img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.tl img:not([src]){display:none}
.tl::after{content:'';position:absolute;inset:0;background:rgba(0,0,0,.14)}
.tl b{position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);z-index:1;text-align:center;font:700 clamp(18px,1.8vw,24px)/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}
.tl:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.btn{display:inline-flex;align-items:center;gap:.4rem;font:700 13px/1 var(--sans);letter-spacing:-.01em;padding:13px 18px;border:1px solid var(--ink);border-radius:0;background:var(--ink);color:#fff;text-decoration:none;cursor:pointer}
.btn:hover,.btn.solid:hover{background:transparent;color:var(--ink);border-color:var(--ink)}
.low{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;margin-top:14px}
@media(max-width:820px){.low{grid-template-columns:minmax(0,1fr)}}
.pq{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,.9fr);gap:18px;align-items:start;padding:16px 18px;background:var(--paper);text-decoration:none;color:inherit;border-radius:var(--corner);min-width:0}
.pq.nogrid{grid-template-columns:minmax(0,1fr)}
@media(max-width:760px){.pq{grid-template-columns:minmax(0,1fr)}}
.pq>div{min-width:0}
.pq .n{display:block;margin:0;font:700 18px/1 var(--sans);letter-spacing:-.01em;text-transform:uppercase}
.pq .dy{display:flex;gap:6px;margin-top:8px}
.pq .dy button{font:700 12px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:6px 10px;border:1.5px solid #16161A;background:#fff;color:#16161A;cursor:pointer}
.pq .dy button.yes{background:#16161A;color:#fff}
.tl:hover::after{background:rgba(150,146,140,.32)}
.hv{cursor:pointer}.hv:hover{box-shadow:inset 0 0 0 2px var(--accent)}
.low{gap:8px;margin-top:8px;align-items:stretch}
.pq{display:flex;gap:20px;align-items:stretch}
.pq .ct{flex:1;min-width:0;display:flex;flex-direction:column;align-items:flex-start}
.pq p{margin:.45rem 0 .8rem;line-height:1.45;max-width:25em}
.pq .chips{margin:0 0 .8rem;display:flex;gap:4px 10px;flex-wrap:wrap;font-size:12.5px;color:var(--ink-2)}.pq .chips i{font-style:normal;font-weight:700;color:var(--ink)}
.pq.hv .lnk2{margin-top:auto}
.pq .stack{flex:none;align-self:flex-start;grid-template-columns:repeat(3,54px);grid-auto-rows:54px}
.pq .stack img{height:54px;aspect-ratio:auto;object-position:50% 25%}
.pq .up{flex:none;align-self:flex-start;display:flex;gap:3px}.pq .up img{width:83px;height:111px;object-fit:cover;object-position:50% 25%;display:block;background:var(--placeholder)}
#s1,#s2{display:flex;align-items:center;gap:26px;margin-top:8px;background:var(--tan);box-sizing:border-box;width:100%}
#s1 .n{white-space:nowrap}#s1>p{flex:1;min-width:0;margin:0;line-height:1.4}#s1 .now{flex:none;max-width:46%}#s1 .seeall{margin:0;flex:none}
@media(max-width:900px){#s1>p{display:none}#s1{justify-content:space-between;gap:16px}}
@media(max-width:620px){#s1{flex-wrap:wrap}#s1 .now{max-width:100%}.pq .up img:nth-child(n+2){display:none}}
.hq{width:18px;height:18px;border-radius:50%;border:1.5px solid #9C968D;color:#9C968D;font:700 11px/15px "Helvetica Neue",Helvetica,Arial,sans-serif;text-align:center;box-sizing:border-box;z-index:5;cursor:pointer;background:none;padding:0}
.tip2{display:none;position:absolute;width:230px;background:#16161A;color:#fff;font:13px/1.4 "Helvetica Neue",Helvetica,Arial,sans-serif;text-align:left;padding:10px 12px;z-index:20;white-space:normal;font-weight:400}
.hq:hover .tip2,.hq:focus-visible .tip2{display:block}
.hq.top{position:relative;top:auto;right:auto;text-decoration:none;display:inline-block;margin-left:10px;
 width:15px;height:15px;border:1px solid #6E6A64;color:#6E6A64;font:400 10px/13px "Helvetica Neue",Helvetica,Arial,sans-serif}
.hq.top:hover{border-color:#6E6A64;color:#6E6A64}
.hq.top .tip2{top:26px;right:-4px;width:auto;white-space:nowrap}
.wwrap{position:fixed;inset:0;background:rgba(22,22,26,.45);display:grid;place-items:center;padding:16px;z-index:900}
.wwrap[hidden]{display:none}
.wbox{background:#F5F3EF;width:min(900px,100%);max-height:calc(100vh - 90px);overflow:auto;padding:30px;font:15px/1.45 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;box-sizing:border-box}
.wbox h2{margin:0;font:700 34px/1.05 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}.wbox h2 span{color:#D9603A}
.wbox .wsub{margin:8px 0 20px;color:#55545A;font-size:16px}
.wc{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.wc.three{grid-template-columns:repeat(3,minmax(0,1fr))}
@media(max-width:760px){.wc{grid-template-columns:repeat(2,minmax(0,1fr))}}
.wc li{background:#fff;padding:0 0 14px;position:relative}
.wi{display:block;width:100%;aspect-ratio:1/1;object-fit:cover;object-position:50% 22%;background:#E6E2DA}
.wn{position:absolute;top:8px;left:8px;background:#16161A;color:#fff;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;width:22px;height:22px;display:grid;place-items:center}
.wc b{display:block;margin:12px 14px 4px;font-size:17px}
.wc p{margin:0 14px;font-size:13.5px;color:#55545A}
.wchat{margin:18px 0 0;background:#fff;border-left:3px solid #D9603A;padding:14px 18px;font-size:14px;color:#55545A}.wchat b{color:#16161A}
.wchat p{margin:6px 0 0}
.wsteps{display:grid;grid-template-columns:minmax(0,1.35fr) auto minmax(0,1.2fr) auto minmax(0,1fr);column-gap:12px;row-gap:6px;align-items:center;margin-top:14px}
.wsteps small{font-size:12.5px;color:#55545A}
.wv{display:flex;align-items:center;height:36px}
.war{color:#D9603A;font-weight:700}
.wsteps u{text-decoration:none;background:#F9ECE7;padding:0 3px}
.wcopy{width:100%;display:flex;border:1.5px solid #16161A;background:#fff}
.wcopy code{flex:1;padding:7px 9px;font:13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wcopy i{font-style:normal;background:#D9603A;color:#fff;font-weight:700;padding:7px 10px;font-size:13px}
.wbub{align-self:flex-start;background:#EDEAE4;padding:8px 12px;font-size:13px;color:#16161A;white-space:nowrap}
.wdone{align-self:flex-start;background:#E5F4E4;color:#2F7D4F;font-weight:700;padding:8px 12px;font-size:13px}
.wfoot{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:20px}
.wfoot .go{background:#D9603A;color:#fff;border:0;padding:13px 22px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.wfoot .skip{background:none;border:0;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:underline;cursor:pointer;color:#16161A}

.row .n{display:block;font:700 18px/1 var(--sans);letter-spacing:-.01em;text-transform:uppercase}
.pq .n em,.row .n em{font:inherit;font-style:normal;color:inherit}
.pq p{margin:.35rem 0 .7rem;font-size:13px;color:var(--ink-2)}
.pq .lnk2{display:inline-block;margin-top:.7rem;font:700 13px/1 var(--sans);border-bottom:1px solid var(--ink);padding-bottom:3px}
.stack{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px;min-width:0}
.stack img{width:100%;aspect-ratio:1/1;object-fit:cover;display:block;background:var(--placeholder)}
.stack small{grid-column:1/-1;margin-top:6px;font-size:11px;color:var(--ink-2)}
.also{display:grid;gap:12px;align-content:stretch;min-width:0}
.row{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr) auto;gap:1rem;align-items:center;padding:14px 18px;border:0;border-radius:var(--corner);text-decoration:none;color:inherit;background:var(--paper);font:inherit;text-align:left;width:100%;cursor:pointer;min-width:0}
.row>div{min-width:0}
.row p{margin:.35rem 0 0;font-size:13px;color:var(--ink-2)}
.row .ar{font-size:18px}
.row .note{grid-column:1/-1;margin:0;font-size:12px}
.row .note:empty{display:none}
@media(max-width:1000px){.row{grid-template-columns:minmax(0,1fr) auto}.row .now{grid-column:1/-1;grid-row:2}}
.now{display:flex;align-items:center;gap:10px;font-size:13px;min-width:0}
.now img{width:34px;height:44px;object-fit:cover;flex:none}
.now span{color:var(--ink);min-width:0;overflow-wrap:anywhere;line-height:1.35}
.now small{display:block;color:var(--ink-2);font-size:12px}
.now small.late{color:var(--late)}
.now .dot{width:7px;height:7px;border-radius:50%;flex:none;background:var(--ink-2)}
.now .dot.red,.now .dot.coral{background:var(--late)}
.rc,.yr{margin-top:12px;position:relative;display:flex;align-items:center;gap:1rem;padding:12px 18px;background:var(--tan);color:var(--ink);border-radius:var(--corner);min-width:0}
.rc[hidden],.yr[hidden]{display:none}
.rc .fan,.yr .fan{display:flex;gap:4px;flex:none}
.rc .fan img,.yr .fan img{width:40px;height:52px;object-fit:cover;display:block}
.rc>div,.yr>div{min-width:0}
.rc b,.yr b{font:700 17px/1.1 var(--sans);letter-spacing:-.01em;overflow-wrap:anywhere}
.rc b em,.yr b em{font:inherit;font-style:normal;color:inherit}
.rc .chips{display:flex;gap:10px;flex-wrap:wrap;margin-top:4px;font-size:12px;color:var(--ink-2)}
.rc .chips span i{font-style:normal;font-weight:700;color:var(--ink)}
.yr small{display:block;font-size:12px;color:var(--ink-2);margin-top:2px}
.rc .playbtn,.yr .playbtn{margin-left:auto;font:700 13px/1 var(--sans);border-bottom:1px solid var(--ink);padding-bottom:3px;white-space:nowrap}
.yr .all,.rc .all{position:absolute;inset:0;z-index:1}
.rc .x{position:relative;z-index:2;border:0;background:none;font:400 18px/1 var(--sans);cursor:pointer;color:var(--ink-2);padding:4px 6px}
.rc .x:hover,.rc .x:focus-visible{color:var(--ink)}
.rcmenu{position:absolute;right:8px;top:calc(100% - 6px);z-index:3;background:#fff;padding:6px;display:grid;min-width:210px;box-shadow:0 10px 30px rgba(0,0,0,.12)}
.rcmenu[hidden]{display:none}
.rcmenu button{border:0;background:none;text-align:left;font:400 13px/1.2 var(--sans);padding:10px 12px;cursor:pointer;color:var(--ink)}
.rcmenu button:hover,.rcmenu button:focus-visible{background:var(--cream)}
.rc .rcnote{position:absolute;left:18px;bottom:1px;margin:0;font-size:12px;color:var(--late);z-index:2}
@media(max-width:560px){.rc,.yr{flex-wrap:wrap}.rc .fan,.yr .fan{display:none}.rc{padding-right:44px}.rc .x{position:absolute;right:8px;top:8px}}
.foot{margin:.6rem 0 0;font-size:12px;color:var(--ink-2)}
.foot button{border:0;background:none;padding:0;font:inherit;color:var(--ink-2);text-decoration:underline;cursor:pointer}
.mk{position:fixed;inset:0;z-index:20;background:rgba(17,17,17,.45);display:grid;place-items:center;padding:16px}
.mk[hidden]{display:none}
.mkbox{width:min(760px,100%);max-height:86vh;overflow:auto;background:var(--paper);padding:clamp(18px,3vw,28px);outline:0}
.mkh{display:flex;align-items:baseline;justify-content:space-between;gap:1rem}
.mkh h3{margin:0;font:700 26px/1.05 var(--sans);letter-spacing:-.01em}
.mkh h3 em{font-style:normal;color:var(--accent)}
.mkh button{border:0;background:none;font-size:22px;line-height:1;cursor:pointer;color:var(--ink-2);padding:4px 6px}
.mkh button:hover,.mkh button:focus-visible{color:var(--ink)}
.mkbox>p{margin:.3rem 0 1rem;color:var(--ink-2);font-size:14px}
.mkfind{margin-top:14px;box-sizing:border-box;width:100%;font:400 15px/1 var(--sans);letter-spacing:-.01em;padding:12px 14px;border:1px solid var(--line);border-radius:0;background:#fff;color:var(--ink);margin-bottom:10px}
.mkfind[hidden]{display:none}
.mklist{display:grid;gap:6px}
#mkL{max-height:52vh;overflow:auto}
.mkr{box-sizing:border-box;display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:14px;align-items:center;padding:8px;background:#fff;text-decoration:none;color:var(--ink);border:1px solid transparent;border-radius:0;cursor:pointer;font:inherit;text-align:left;width:100%}
.mkr:hover,.mkr:focus-visible{border-color:var(--ink);outline:0}
.mkr:disabled{cursor:default;opacity:.6}.mkr:disabled:hover{border-color:transparent}
.mkr .im{width:52px;height:52px;overflow:hidden;background:#d9d4cc;display:grid;place-items:center}
.mkr .im img{width:100%;height:100%;object-fit:cover;display:block}
.mkr>span{min-width:0}
.mkr b{display:block;font:700 15px/1.2 var(--sans);letter-spacing:-.01em;overflow-wrap:anywhere}
.mkr small{display:block;font-size:12.5px;color:var(--ink-2);margin-top:2px}
.mkr .ar{font-size:16px;color:var(--ink-2)}
.mkr.new .im{background:var(--ink);color:#fff;font:400 26px/1 var(--sans)}
.mkr.one .im{background:var(--ink);color:#fff;font:400 17px/1 var(--sans)}
.mkr[hidden],.mkone[hidden],.mklist[hidden]{display:none}
.mkoneback{margin:8px 0 0;border:0;background:none;padding:4px 0;font:400 13px/1.2 var(--sans);color:var(--ink-2);text-decoration:underline;cursor:pointer}
.mkoneback:hover,.mkoneback:focus-visible{color:var(--ink)}
.mkr.v .im{grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:1px;background:var(--ink)}
.mklab{margin:10px 0 6px;font:700 11px/1 var(--sans);text-transform:uppercase;letter-spacing:.02em;color:var(--ink-2)}
.mklab[hidden]{display:none}
.mkmore{margin:8px 0 0;font-size:12.5px;color:var(--ink-2)}
.mknote{margin:6px 0 0;background:#fff;padding:12px 14px;font-size:13.5px;color:var(--ink);border-left:3px solid var(--accent)}
.mknote[hidden]{display:none}
.mknothing{margin:0;background:#fff;padding:12px 14px;font-size:13.5px;color:var(--ink-2)}
.mkask[hidden]{display:none}
.mkname{margin:6px 0 0;background:#fff;padding:12px 14px;border-left:3px solid var(--accent)}
.mkname[hidden]{display:none}
.mkname label{display:block;margin:0 0 6px;font:700 11px/1 var(--sans);text-transform:uppercase;letter-spacing:.02em;color:var(--ink-2)}
.mknr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px}
.mknr input{box-sizing:border-box;min-width:0;font:400 15px/1 var(--sans);letter-spacing:-.01em;padding:12px 14px;border:1px solid var(--line);border-radius:0;background:#fff;color:var(--ink)}
.mknr input:focus-visible{border-color:var(--ink);outline:0}
.mknr button{padding:12px 16px;background:var(--ink);color:#fff;border:1px solid var(--ink);border-radius:0;cursor:pointer;font:700 14px/1 var(--sans);letter-spacing:-.01em}
.mknr button:disabled{opacity:.5;cursor:default}
.mkfor{margin:0 0 10px;font:700 15px/1.2 var(--sans);letter-spacing:-.01em;overflow-wrap:anywhere}
.mkab{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.mkab button{box-sizing:border-box;padding:18px 14px;background:#fff;color:var(--ink);border:1px solid transparent;border-radius:0;cursor:pointer;font:700 17px/1 var(--sans);letter-spacing:-.01em}
.mkab button:hover,.mkab button:focus-visible{border-color:var(--ink);outline:0}
.mkab button:disabled{cursor:default;opacity:.6}
@media (prefers-reduced-motion: no-preference){.tl::after{transition:background .2s}.hv{transition:box-shadow .15s}
.hello .bgs img{transition:opacity 1.6s ease}
.row .ar{transition:transform .3s var(--ease)}.row:hover .ar{transform:translateX(4px)}
}
"""

HELLO_JS = r"""
const F = JSON.parse($('facts').textContent);
const STILL = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
const ZOOM = 1.22, EVERY = 6000;
const TILE_AT = .3, TILE_SLACK = .1;
const clamp01 = v => Math.max(0, Math.min(1, v));
function window1(fs, vis){
  let best = null;
  fs.forEach(a => { const lo = clamp01(Math.min(1 - vis, a.c - vis / 2)), hi = lo + vis;
    const inn = fs.filter(f => f.a >= lo - .005 && f.b <= hi + .005), score = inn.reduce((t, f) => t + f.size, 0);
    if (!best || score > best.score) best = {score, inn}; });
  if (!best || !best.inn.length) return fs.reduce((t, f) => t + f.c, 0) / fs.length;
  return (Math.min(...best.inn.map(f => f.a)) + Math.max(...best.inn.map(f => f.b))) / 2;
}
function framing(x, bw, bh, at){
  at = at == null ? .5 : at;
  const f = x.f || {}, w = f.w || x.nw || 1000, h = f.h || x.nh || 1500, sc = Math.max(bw / w, bh / h), dw = w * sc, dh = h * sc, fc = f.faces || [];
  let cx = .5, cy = .5, px = .5, py = .5;
  if (fc.length) {
    cx = window1(fc.map(a => ({a: a[0], b: a[0] + a[2], c: a[0] + a[2] / 2, size: a[2] * a[3]})), bw / dw);
    cy = window1(fc.map(a => ({a: a[1] - a[3] * .4, b: a[1] + a[3] * 1.1, c: a[1] + a[3] / 2, size: a[2] * a[3]})), bh / dh);
    px = dw > bw + 1 ? clamp01((cx * dw - bw / 2) / (dw - bw)) : .5; py = dh > bh + 1 ? clamp01((cy * dh - at * bh) / (dh - bh)) : .5;
  }
  const lands = (cy * dh - py * (dh - bh)) / bh;
  return {fc, cx, cy, px, py, dw, dh, lands};
}
function tileFits(x, bw, bh){
  const r = framing(x, bw, bh, TILE_AT);
  return r.fc.length > 0 && Math.abs(r.lands - TILE_AT) <= TILE_SLACK;
}
function tileOrder(cands, G, bw, bh){
  const xOf = c => ({f: G[c.n] || {}});
  const faced = cands.filter(c => G[c.n] && G[c.n].faces && G[c.n].faces.length);
  const fit = faced.filter(c => tileFits(xOf(c), bw, bh));
  return fit.concat(cands.filter(c => !faced.includes(c)), faced.filter(c => !fit.includes(c)));
}
function aim(img, x, bw, bh, at){
  if (x.hers) {
    const o = `${x.hers.x}% ${x.hers.y}%`;
    img.style.objectPosition = o; img.style.transformOrigin = o; img.style.transform = `scale(${x.hers.z})`;
    img.dataset.faces = ''; img.dataset.hers = '1'; return;
  }
  const {fc, cx, cy, px, py, dw, dh} = framing(x, bw, bh, at);
  img.style.objectPosition = `${(px * 100).toFixed(1)}% ${(py * 100).toFixed(1)}%`;
  img.style.transformOrigin = `${(cx * dw - px * (dw - bw)).toFixed(0)}px ${(cy * dh - py * (dh - bh)).toFixed(0)}px`;
  img.style.transform = `scale(${ZOOM})`;
  img.dataset.faces = String(fc.length);
}
const photoUrl = (kit, p) => '/kit-photo?kit=' + encodeURIComponent(kit) + '&n=' + p.n + '&size=l&v=' + encodeURIComponent(p.v || '');
const SAMPLES = F.samples || null;
const HERS = (SAMPLES && SAMPLES.framing) || {};
const sampleUrl = name => '/home-sample?name=' + encodeURIComponent(name);
let SFACES = null;
const sampleFaces = () => SFACES || (SFACES = live
  ? fetch('/home-sample-faces', {cache: 'no-store'}).then(r => r.json()).then(d => (d && d.faces) || {}).catch(() => ({}))
  : Promise.resolve({}));
const sampleShown = () => { const s = document.getElementById('sampleNote'); if (s) s.hidden = false; };
const FACES = {};
function facesOf(kit, ns){
  const k = kit + '|' + ns.join(',');
  if (!FACES[k]) FACES[k] = live && ns.length
    ? fetch('/kit-faces?kit=' + encodeURIComponent(kit) + '&n=' + ns.slice(0, 24).join(','), {cache: 'no-store'}).then(r => r.json()).then(d => (d && d.faces) || {}).catch(() => ({}))
    : Promise.resolve({});
  return FACES[k];
}
const soon = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r(null), ms))]);
function put(im, x, box, at){
  return new Promise(res => {
    const done = ok => { im.onload = im.onerror = null; res(ok); };
    im.onload = () => { x.nw = im.naturalWidth; x.nh = im.naturalHeight; aim(im, x, box.clientWidth, box.clientHeight, at); done(true); };
    im.onerror = () => done(false);
    im.dataset.n = x.n; im.dataset.kit = x.kit; im.src = x.u;
  });
}

async function startHello(box){
  const P = SAMPLES ? (SAMPLES.hello || []).map(nm => ({kit: '', n: nm, u: sampleUrl(nm), f: {}, hers: HERS[nm] || null}))
    : (F.hello_photos || []).map(p => ({kit: p.kit, n: p.n, u: photoUrl(p.kit, p), f: {}}));
  box.dataset.photos = String(P.length);
  if (!P.length || !live) return;
  const bg = box.querySelector('.bgs'), A = bg.children[0], B = bg.children[1];
  const kits = [...new Set(P.map(x => x.kit))];
  const asks = SAMPLES ? (P.every(x => x.hers) ? [] : [sampleFaces().then(G => { P.forEach(x => { if (G[x.n]) x.f = G[x.n]; }); })])
    : kits.map(k => facesOf(k, P.filter(x => x.kit === k).map(x => x.n)).then(G => { P.filter(x => x.kit === k).forEach(x => { if (G[x.n]) x.f = G[x.n]; }); }));
  await soon(Promise.all(asks), 900);
  let i = 0, ok = false;
  for (; i < P.length && !ok; i++) ok = await put(A, P[i], box);
  if (!ok) { A.removeAttribute('src'); return; }
  A.classList.add('on'); box.classList.add('photo'); box.dataset.shown = String(i - 1);
  if (SAMPLES) sampleShown();
  Promise.all(asks).then(() => { const on = bg.querySelector('img.on'); const x = P.find(y => String(y.n) === on.dataset.n && y.kit === on.dataset.kit); if (x) aim(on, x, box.clientWidth, box.clientHeight); });
  let rsz = 0; addEventListener('resize', () => { clearTimeout(rsz); rsz = setTimeout(() => bg.querySelectorAll('img[src]').forEach(im => { const x = P.find(y => String(y.n) === im.dataset.n && y.kit === im.dataset.kit); if (x) aim(im, x, box.clientWidth, box.clientHeight); }), 250); });
  if (P.length < 2 || STILL) return;
  let next = i % P.length, busy = false;
  setInterval(async () => {
    if (busy || document.hidden) return; busy = true;
    const on = bg.querySelector('img.on'), off = on === A ? B : A;
    for (let tries = 0; tries < P.length; tries++) {
      const k = next; next = (next + 1) % P.length;
      if (await put(off, P[k], box)) { off.classList.add('on'); on.classList.remove('on'); box.dataset.shown = String(k); break; }
    }
    busy = false;
  }, EVERY);
}

async function startTiles(){
  const T = SAMPLES ? (SAMPLES.tiles || []).map(ns => ({kit: '', sample: true, cands: (ns || []).map(nm => ({n: nm}))})) : (F.tiles || []);
  const facesFor = t => t.sample ? (t.cands.every(c => HERS[c.n]) ? Promise.resolve({}) : sampleFaces()) : facesOf(t.kit, t.cands.map(c => c.n));
  const urlFor = (t, c) => t.sample ? sampleUrl(c.n) : photoUrl(t.kit, c);
  document.querySelectorAll('#tiles .tl').forEach(async (el, i) => {
    const t = T[i]; if (!t || !t.cands || !t.cands.length || !live) return;
    const im = el.querySelector('img');
    const G = await soon(facesFor(t), 2500) || {};
    const order = (t.sample && HERS[t.cands[0].n]) ? t.cands : tileOrder(t.cands, G, el.clientWidth, el.clientHeight);
    for (const c of order) { if (await put(im, {kit: t.kit, n: c.n, u: urlFor(t, c), f: G[c.n] || {}, hers: t.sample ? (HERS[c.n] || null) : null}, el, TILE_AT)) { if (t.sample) sampleShown(); return; } }
    im.removeAttribute('src');
  });
  let rsz = 0; addEventListener('resize', () => { clearTimeout(rsz); rsz = setTimeout(() => document.querySelectorAll('#tiles .tl img[src]').forEach(im => {
    const el = im.closest('.tl'), t = T[[...el.parentNode.children].indexOf(el)]; if (!t) return;
    facesFor(t).then(G => aim(im, {f: G[im.dataset.n] || {}, nw: im.naturalWidth, nh: im.naturalHeight, hers: t.sample ? (HERS[im.dataset.n] || null) : null}, el.clientWidth, el.clientHeight, TILE_AT)); }), 250); });
}
"""

SCRIPT = r"""
document.querySelectorAll('[data-item]').forEach(b => b.addEventListener('click', () => clicked(b.dataset.item)));
(function(){
  const q = $('howQ'), w = $('howWrap'); if (!q || !w) return;
  const close = () => { w.hidden = true; q.focus(); };
  const frameHow = () => w.querySelectorAll('img.wi[data-kit]').forEach(im => {
    const go = () => facesOf(im.dataset.kit, [Number(im.dataset.n)]).then(G => {
      const f = G[im.dataset.n], bw = im.clientWidth, bh = im.clientHeight;
      if (!f || !(f.faces || []).length || !bw || !bh) return;
      const r = framing({f, nw: im.naturalWidth, nh: im.naturalHeight}, bw, bh, TILE_AT);
      im.style.objectPosition = `${(r.px * 100).toFixed(1)}% ${(r.py * 100).toFixed(1)}%`; im.dataset.faces = String(r.fc.length); });
    if (im.complete && im.naturalWidth) go(); else im.addEventListener('load', go, {once: true}); });
  q.addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); w.hidden = false; frameHow(); const g = $('howGot'); if (g) g.focus(); });
  $('howGot').onclick = close;
  w.addEventListener('click', e => { if (e.target === w) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !w.hidden) close(); });
})();
document.querySelectorAll('#s4 [data-yes], #s4 [data-mv]').forEach(b => b.addEventListener('click', async e => {
  e.preventDefault(); e.stopPropagation();
  if (b.dataset.mv) { location.href = '/calendar?move=' + encodeURIComponent(b.dataset.mv); return; }
  if (!live) return;
  b.disabled = true;
  try {
    const r = await fetch('/ideas', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'posted', id: b.dataset.yes})});
    const j = await r.json();
    if (j && j.ok) { const sp = b.closest('.dy'); if (sp) sp.textContent = b.dataset.done || ''; setTimeout(() => location.reload(), 1200); return; }
  } catch (err) {}
  b.disabled = false;
}, true));
if ($('s2')) $('s2').onclick = () => assistant('/queue-url', $('editingWords'), W.opening_queue);
if (!live) $('offline').hidden = false;
startHello($('hello'));
startTiles();
document.querySelectorAll('.now img, .fan img, .stack img, .up img').forEach(im => { const gone = () => { im.remove(); }; if (im.complete && !im.naturalWidth) gone(); else im.addEventListener('error', gone); });
(function(){
  const rc = $('rc'); if (!rc) return;
  const menu = $('rcM'), x = $('rcX'), back = $('rcBack'), noteEl = $('rcNote');
  const open = on => { menu.hidden = !on; x.setAttribute('aria-expanded', on ? 'true' : 'false'); };
  async function save(hide){
    noteEl.textContent = '';
    if (!live) { noteEl.textContent = W.not_running; return false; }
    try { const r = await fetch('/home-recap', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({hide: hide, month: rc.dataset.m})});
      const d = await r.json(); if (d && d.ok) return true; } catch (e) {}
    return false;
  }
  x.onclick = e => { e.preventDefault(); e.stopPropagation(); open(menu.hidden); if (!menu.hidden) menu.querySelector('button').focus(); };
  menu.onclick = async e => { e.preventDefault(); e.stopPropagation(); const b = e.target.closest('button'); if (!b) return;
    open(false);
    if (await save(b.dataset.h)) { rc.hidden = true; back.hidden = false; } else if (!noteEl.textContent) noteEl.textContent = W.rc_didnt; };
  $('rcShow').onclick = async () => { if (await save('show')) { rc.hidden = false; back.hidden = true; } else note($('rcShow'), W.rc_didnt); };
  document.addEventListener('click', e => { if (!e.target.closest('#rcM') && !e.target.closest('#rcX')) open(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !menu.hidden) { open(false); x.focus(); } });
})();
const MK = (function(){
  const box = $('mk'); if (!box) return null;
  const TITLE = {reel: 'mk_reel', carousel: 'mk_carousel', stories: 'mk_stories', captions: 'mk_captions'};
  let make = 'reel', from = null, list = null, following = false, asked = 0, asking = null;
  const RECENT = 6;
  window.MK_HOLD = false;
  const hasBox = () => document.body.dataset.box === '1' && !!((window.NewKitBox && window.NewKitBox.open) || window.open_new_kit_box);
  let leaving = null;
  function leave(url){
    if (!(history.state && history.state.mk)) { location.href = url; return; }
    leaving = url; history.back();
    setTimeout(() => { if (leaving) { const u = leaving; leaving = null; location.href = u; } }, 600);
  }
  const accent = (el, s) => { el.textContent = ''; const m = /^(.*)<em>(.*)<\/em>(.*)$/.exec(s);
    if (!m) { el.textContent = s; return; } const e = document.createElement('em'); e.textContent = m[2]; el.append(m[1], e, m[3]); };
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; };
  function row(tag, cls, imgs, title, small){
    const r = el(tag, 'mkr' + (cls ? ' ' + cls : '')); if (tag === 'button') r.type = 'button';
    const im = el('span', 'im'); im.setAttribute('aria-hidden', 'true');
    if (typeof imgs === 'string') im.textContent = imgs;
    else imgs.forEach(src => { const i = el('img'); i.alt = ''; i.loading = 'lazy'; i.addEventListener('error', () => { i.remove(); }); i.setAttribute('src', src); im.append(i); });
    const t = el('span'); t.append(el('b', '', title), el('small', '', small));
    const ar = el('span', 'ar', '→'); ar.setAttribute('aria-hidden', 'true');
    r.append(im, t, ar); return r;
  }
  const say = t => { const n = $('mkNote'); n.textContent = t || ''; n.hidden = !t; };
  const photos = n => fill(n === 1 ? W.mk_photo : W.mk_photos, {n: many(n || 0)});
  function nameBox(name){
    const f = $('mkName'); f.hidden = name == null; $('mkNmGo').disabled = false;
    if (name != null) { const i = $('mkNm'); i.value = name; if (!box.hidden) { i.focus(); i.select(); } }
  }
  async function useName(e){
    e.preventDefault(); if (following) return;
    const b = $('mkNmGo'); b.disabled = true;
    let d = null;
    try { const r = await fetch('/make-new-name', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: $('mkNm').value})}); d = await r.json(); }
    catch (e2) { d = {ok: false, state: 'taken', words: W.not_running}; }
    if (d && d.state === 'working') { nameBox(null); say(d.words); follow(); return; }
    say((d && d.words) || W.mk_didnt);
    if (d && d.state === 'taken') { b.disabled = false; $('mkNm').focus(); } else nameBox(null);
  }
  function ask(target){
    asking = target;
    $('mkS').textContent = W.mk_ask; $('mkFor').textContent = target.name || ''; nameBox(null);
    ['mkTop', 'mkLab', 'mkF', 'mkL'].forEach(id => { $(id).hidden = true; });
    $('mkAsk').hidden = false; $('mkAR').disabled = $('mkAC').disabled = false;
    $('mkAR').focus();
  }
  async function answer(piece){
    const t = asking; if (!t) return;
    if (!t.vault) { leave(t.go['captions_' + piece] || t.go.captions); return; }
    $('mkAR').disabled = $('mkAC').disabled = true;
    try { const r = await fetch('/make-vault', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({make})});
      const d = await r.json(); if (d && d.ok && (d.go || d.url)) { location.href = (d.go && d.go['captions_' + piece]) || d.url; return; } say((d && d.words) || W.mk_didnt); }
    catch (e) { say(W.mk_didnt); }
    $('mkAR').disabled = $('mkAC').disabled = false;
  }
  let one = false;
  const oneOff = off => { $('mkOT').disabled = $('mkOC').disabled = off; };
  function oneAsk(){
    if (following) return;
    one = true; $('mkS').textContent = W.mk_one_ask; nameBox(null); say('');
    ['mkTop', 'mkLab', 'mkF', 'mkL'].forEach(id => { $(id).hidden = true; });
    $('mkOneAsk').hidden = false; oneOff(false); $('mkOT').focus();
  }
  function oneBack(){
    if (following) return;
    one = false; say(''); $('mkOneAsk').hidden = true; $('mkTop').hidden = false; $('mkL').hidden = false; draw(); $('mkOne').focus();
  }
  function oneFollow(){
    following = true; window.MK_HOLD = true; oneOff(true);
    const tick = async () => {
      let j = null; try { j = await (await fetch('/make-single-status', {cache: 'no-store'})).json(); } catch (e) {}
      if (j && j.state === 'done' && j.go && j.as) { following = false; say(j.words);
        if (!box.hidden) { leave(j.go[j.as]); return; } window.MK_HOLD = false; oneOff(false); return; }
      if (j && (j.state === 'stopped' || j.state === 'none')) { following = false; oneOff(false); say(j.words || W.mk_didnt);
        if (box.hidden) window.MK_HOLD = false; return; }
      if (j && j.words) say(j.words);
      setTimeout(tick, 700);
    };
    setTimeout(tick, 300);
  }
  async function onePick(kind){
    if (following) return;
    oneOff(true); say(W.mk_one_picking);
    let d = null;
    try { const r = await fetch('/make-single', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({as: kind})}); d = await r.json(); }
    catch (e) { d = {ok: false, words: W.not_running}; }
    if (d && d.state === 'working') { say(d.words); oneFollow(); return; }
    oneOff(false); say(d && d.cancelled ? '' : ((d && d.words) || W.mk_didnt));
  }
  function draw(){
    if (one) return;
    if (asking) return;
    const L = $('mkL'), kits = (list && list.kits) || [], q = ($('mkF').value || '').trim().toLowerCase();
    $('mkS').textContent = (list && !kits.length) ? W.mk_sub_none : W.mk_sub;
    $('mkLab').hidden = !kits.length || !!q; $('mkF').hidden = !kits.length;
    L.textContent = '';
    const hit = q ? kits.filter(k => String(k.name).toLowerCase().includes(q))
                  : kits.slice().sort((a, b) => (b.worked || 0) - (a.worked || 0) || String(b.date || '').localeCompare(String(a.date || ''))).slice(0, RECENT);
    hit.forEach(k => { const a = row('a', '', [k.thumb], k.name, [niceDay(k.date), photos(k.photos)].filter(Boolean).join(' · '));
      a.setAttribute('href', k.go[make]); a.dataset.kit = k.folder;
      a.addEventListener('click', e => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault();
        if (make === 'captions') ask({go: k.go, name: k.name}); else leave(k.go[make]); });
      L.append(a); });
    const singles = ((make === 'reel' && list && list.singles) || []).filter(s => !q || String(s.name).toLowerCase().includes(q));
    if (!q && kits.length > RECENT) { const m = el('p', 'mkmore', fill(W.mk_more, {n: many(kits.length)})); m.id = 'mkMore'; L.append(m); }
    if (hasBox()) {
    } else
    if (singles.length) { const lab = el('p', 'mklab', W.mk_singles); lab.id = 'mkSingles'; L.append(lab);
      singles.forEach(s => { const a = row('a', 'one', '\u25B6', s.name, [niceDay(s.date), s.as === 'talking' ? W.mk_single_talk : W.mk_single_clip].filter(Boolean).join(' · '));
        a.setAttribute('href', s.go[s.as]); a.dataset.single = s.folder;
        a.addEventListener('click', e => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); leave(s.go[s.as]); });
        L.append(a); }); }
    if (q && !L.children.length && kits.length) L.append(el('p', 'mknothing', fill(W.mk_nothing, {q: $('mkF').value.trim()})));
  }
  async function load(){
    const mine = ++asked;
    try { const r = await fetch('/make-list', {cache: 'no-store'}); const d = await r.json(); if (mine !== asked) return; if (!d || !d.ok) throw 0; list = d; }
    catch (e) { if (mine !== asked) return; list = {kits: [], vault: null}; say(W.mk_list_cant); }
    draw();
  }
  function open(kind, tile){
    make = TITLE[kind] ? kind : 'reel'; from = tile || null; asking = null;
    accent($('mkT'), W[TITLE[make]]);
    one = false; $('mkOneAsk').hidden = true; $('mkOne').hidden = make !== 'reel';
    if (hasBox()) { boxLabels(); $('mkOne').hidden = make === 'captions'; }
    $('mkAsk').hidden = true; $('mkTop').hidden = false; $('mkL').hidden = false;
    $('mkF').value = ''; if (!following) { say(''); nameBox(null); }
    $('mkNew').disabled = following;
    draw(); box.hidden = false; window.MK_HOLD = true; box.querySelector('.mkbox').focus();
    if (history.state && history.state.box) history.replaceState({mk: 1}, '');
    else if (!(history.state && history.state.mk)) history.pushState({mk: 1}, '');
    load();
  }
  let skipPop = false;
  function closeQuiet(){
    if (box.hidden) return;
    box.hidden = true; if (!following) window.MK_HOLD = false;
    if (from) try { from.focus(); } catch (e) {}
  }
  function close(){
    if (box.hidden) return;
    closeQuiet();
    if (history.state && history.state.mk) { skipPop = true; history.back(); }
  }
  addEventListener('popstate', e => {
    if (leaving) { const u = leaving; leaving = null; skipPop = false; closeQuiet(); location.href = u; return; }
    if (skipPop) { skipPop = false; return; }
    const st = e.state || {};
    if (!box.hidden && !st.mk) {
      if (one) { oneBack(); history.pushState({mk: 1}, ''); return; }
      if (asking) { asking = null; $('mkAsk').hidden = true; $('mkTop').hidden = false; $('mkL').hidden = false; draw(); history.pushState({mk: 1}, ''); return; }
      closeQuiet(); return;
    }
    if (box.hidden && st.mk && !window.MK_HOLD) { skipPop = true; history.back(); }
  });
  addEventListener('pageshow', () => {
    if (history.state && history.state.mk && box.hidden && !window.MK_HOLD) { skipPop = true; history.back(); }
  });
  async function toVault(b){
    if (make === 'captions') { ask({vault: true, name: W.mk_vault}); return; }
    b.disabled = true;
    try { const r = await fetch('/make-vault', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({make})});
      const d = await r.json(); if (d && d.ok && d.url) { location.href = d.url; return; } say((d && d.words) || W.mk_didnt); }
    catch (e) { say(W.mk_didnt); }
    b.disabled = false;
  }
  function follow(){
    following = true; window.MK_HOLD = true; $('mkNew').disabled = true;
    const tick = async () => {
      let j = null; try { j = await (await fetch('/make-new-status', {cache: 'no-store'})).json(); } catch (e) {}
      if (j && j.state === 'done' && j.go) { following = false; say(j.words);
        if (!box.hidden && make === 'captions') { $('mkNew').disabled = false; ask({go: j.go, name: j.kit || ''}); return; }
        if (!box.hidden) { leave(j.go[make]); return; } window.MK_HOLD = false; $('mkNew').disabled = false; return; }
      if (j && j.state === 'taken') { following = false; $('mkNew').disabled = false; say(j.words || W.mk_didnt); nameBox(j.name || '');
        if (box.hidden) window.MK_HOLD = false; return; }
      if (j && (j.state === 'stopped' || j.state === 'none')) { following = false; $('mkNew').disabled = false; say(j.words || W.mk_didnt);
        if (box.hidden) window.MK_HOLD = false; return; }
      if (j && j.words) say(j.words);
      setTimeout(tick, 700);
    };
    setTimeout(tick, 300);
  }
  async function newShoot(){
    if (following) return;
    const b = $('mkNew'); b.disabled = true; nameBox(null); say(W.mk_picking);
    let d = null;
    try { const r = await fetch('/make-new', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}); d = await r.json(); }
    catch (e) { d = {ok: false, words: W.not_running}; }
    if (d && d.state === 'working') { say(d.words); follow(); return; }
    b.disabled = false; say(d && d.cancelled ? '' : ((d && d.words) || W.mk_didnt));
  }
  function boxFor(mode){
    const mk = make, back = from; closeQuiet(); window.MK_HOLD = true;
    const o = {mode: mode, onClose: () => { window.MK_HOLD = false;
      setTimeout(() => { if (box.hidden && !window.MK_HOLD && history.state && history.state.mk) { skipPop = true; history.back(); } }, 80); },
      onBack: () => { open(mk, back); }};
    if (mode === 'kit' && mk !== 'captions') o.make = mk;
    if (mode === 'single' && (mk === 'carousel' || mk === 'stories')) o.kind = mk;
    if (mode === 'single' && mk === 'reel') o.only = 'reel';
    const openBox = (window.NewKitBox && window.NewKitBox.open) || window.open_new_kit_box;
    openBox(o);
  }
  function boxLabels(){ $('mkNew').querySelector('small').textContent = W.mk_new_small_box;
    $('mkOne').querySelector('b').textContent = W.mk_single_post; $('mkOne').querySelector('small').textContent = W.mk_single_post_small;
    $('mkOne').querySelector('.im').textContent = '+'; }
  if (hasBox()) boxLabels();
  $('mkNew').onclick = () => (hasBox() ? boxFor('kit') : newShoot());
  $('mkOne').onclick = () => (hasBox() ? boxFor('single') : oneAsk()); $('mkOB').onclick = oneBack;
  $('mkOT').onclick = () => onePick('talking'); $('mkOC').onclick = () => onePick('clip');
  $('mkName').addEventListener('submit', useName);
  $('mkAR').onclick = () => answer('reel');
  $('mkAC').onclick = () => answer('carousel');
  $('mkX').onclick = close;
  box.addEventListener('click', e => { if (e.target === box) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !box.hidden) { e.preventDefault(); close(); } });
  $('mkF').addEventListener('input', draw);
  document.querySelectorAll('#tiles .tl[data-make]').forEach(t => t.addEventListener('click', e => {
    if (!live || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    e.preventDefault(); open(t.dataset.make, t); }));
  return {open, close};
})();
const STAMP = document.body.dataset.stamp;
if (live) setInterval(async () => { if (window.MK_HOLD || window.BK_HOLD || window.AY_HOLD) return; try { const r = await fetch('/home-state', {cache: 'no-store'}); const t = (await r.text()).trim(); if (t && STAMP && t !== STAMP) location.reload(); } catch (e) {} }, 4000);
"""


def _in_address(t):
    return str(t).replace("%", "%25").replace("#", "%23").replace("?", "%3F")


def nice_day(iso):
    try:
        d = date.fromisoformat(str(iso)[:10])
        return d.strftime("%b ") + str(d.day) + d.strftime(", %Y")
    except ValueError:
        return ""


def _now(dot, big, small=None, late=False, img=None):
    e = html.escape
    lead = f"<img src='{e(img, quote=True)}' alt=''>" if img else f"<i class='dot{(' ' + dot) if dot else ''}'></i>"
    cls = " class='late'" if late else ""
    sm = f"<small{cls}>{e(small)}</small>" if small else ""
    return f"{lead}<span>{e(big)}{sm}</span>"


def _photograph(kit_name, n, rows_of):
    try:
        import arrange
        if kit_name not in rows_of:
            kit = arrange.kit_by_name(kit_name)
            rows_of[kit_name] = {r["n"]: r for r in arrange.sheet_rows(kit)} if kit else {}
        r = rows_of[kit_name].get(int(n))
        if not r or str(r.get("file") or "").lower().endswith(".png"):
            return False
        w, h = float(r.get("w") or 0), float(r.get("h") or 0)
        return w > 0 and h > 0 and 0.5 <= w / h <= 2.0
    except (Exception, SystemExit):
        return False


def _her_framing(sm, name):
    try:
        fr = ((sm or {}).get("framing") or {}).get(str(name)) or {}
        x, y = float(fr["x"]), float(fr["y"])
        if 0 <= x <= 100 and 0 <= y <= 100:
            return f" style='object-position:{x:g}% {y:g}%' data-hers='1'"
    except (KeyError, TypeError, ValueError):
        pass
    return ""


def how_box(f):
    import brand
    e = html.escape
    pics, rows_of = [], {}
    for t in f.get("tiles") or []:
        c = next((x for x in ((t or {}).get("cands") or []) if t.get("kit") and _photograph(t["kit"], x.get("n"), rows_of)), None)
        if c:
            pics.append((f"/kit-photo?kit={quote(t['kit'])}&n={int(c['n'])}&size=s&v={quote(str(c.get('v') or ''))}",
                         f" data-kit='{e(str(t['kit']), quote=True)}' data-n='{int(c['n'])}'"))
    sm = f.get("samples") or None
    if not pics and sm:
        for names in sm.get("tiles") or []:
            if names:
                pics.append(("/home-sample?name=" + quote(str(names[0])), _her_framing(sm, names[0])))
    grid = list(f.get("grid") or [])
    if not grid and sm:
        grid = ["/home-sample?name=" + quote(str(n)) for ts in (sm.get("tiles") or []) for n in ts][:6]
    img = lambda i: (f"<img class='wi' src='{e(pics[i][0], quote=True)}'{pics[i][1]} alt=''>" if i < len(pics) else "<span class='wi'></span>")
    four = img(3) if len(pics) > 3 else (f"<img class='wi' src='{e(grid[0], quote=True)}' alt=''>" if grid else img(3))
    steps = ((1, img(0)), (2, img(1)), (3, img(2)), (4, four))
    if not brand.EDITING_QUEUE:
        steps = tuple(x for x in steps if x[0] != 2)
    cards = "".join(f"<li>{pic}<span class='wn'>{at}</span><b>{e(W(f'how_{n}'))}</b><p>{e(W(f'how_{n}p'))}</p></li>"
                    for at, (n, pic) in enumerate(steps, 1))
    line = W("how_line")
    url = brand.COURSE_URL if isinstance(getattr(brand, "COURSE_URL", ""), str) and brand.COURSE_URL.startswith("https://") else ""
    course = f"<a class='skip' href='{e(url, quote=True)}' target='_blank' rel='noopener'>{e(W('how_course'))}</a>" if url else ""
    return ("<div class='wwrap' id='howWrap' hidden><div class='wbox' role='dialog' aria-modal='true' aria-labelledby='howH'>"
            f"<h2 id='howH'>{W('how_h')}</h2><p class='wsub'>{e(W('how_sub'))}</p><ol class='wc{'' if brand.EDITING_QUEUE else ' three'}'>{cards}</ol>"
            f"<div class='wchat'><p>{W('how_home')}</p><p>{W('how_chat')}</p><p>{e(W('how_think'))}</p>"
            f"<div class='wsteps'><span class='wv'><span class='wcopy'><code>{line}</code><i>{e(W('how_copy'))}</i></span></span><span class='war'>→</span>"
            f"<span class='wv'><span class='wbub'>{line}</span></span><span class='war'>→</span>"
            f"<span class='wv'><span class='wdone'>{e(W('how_done'))}</span></span>"
            f"<small>{e(W('how_s1'))}</small><span></span><small>{e(W('how_s2'))}</small><span></span><small>{e(W('how_s3'))}</small></div></div>"
            f"<div class='wfoot'><button class='go' type='button' id='howGot'>{e(W('how_got'))}</button>{course}</div></div></div>")


def now_boxes(f):
    boxes = []
    b = f.get("backup")
    if f.get("card"):
        boxes.append(_now("coral", W("n1_card"), W("n1_card_small").format(name=f["card"]["name"], files=f"{f['card']['files']:,}")))
    elif b:
        try:
            import clips
            count = clips.words(b["photos"], b.get("clips") or 0)
        except Exception:
            count = f"{b['photos']:,} photos"
        small, dot = {"safe": (W("n1_last_small").format(count=count), "green"), "sample": (W("n1_last_sample"), "yellow"),
                      "look": (b.get("words") or W("n1_last_look"), "red")}.get(b["state"], (W("n1_last_plain").format(count=count), ""))
        boxes.append(_now(dot, W("n1_last").format(day=short_day(b["when"])).strip(), small, late=b["state"] == "look"))
    else:
        boxes.append(_now("", W("n1_none"), W("n1_none_small")))
    q = f.get("queue") or []
    if q:
        d = next((x for x in q if x.get("due")), None)
        late = bool(d) and d["due_in"] is not None and d["due_in"] < 0
        small = W("n2_due").format(name=d["name"], day=short_day(d["due"])) if d else q[0]["name"]
        boxes.append(_now("red" if late else "yellow", W("n2_one") if len(q) == 1 else W("n2_many").format(n=len(q)), small, late=late))
    else:
        boxes.append(_now("green", W("n2_none"), W("n2_none_small")))
    boxes.append("")
    P = f.get("posting") or {}
    a, nx = P.get("ask"), P.get("next")
    a = None
    if a:
        e = html.escape
        lead = f"<img src='{e(a['thumb'], quote=True)}' alt=''>" if a.get("thumb") else "<i class='dot red'></i>"
        boxes.append(f"{lead}<span>{e(W('n4_ask').format(who=a['who'], kind=a['kind']))}<small>{e(W('n4_set_for').format(day=short_day(a['date'])))}</small>"
                     f"<span class='dy'><button type='button' class='yes' data-yes='{e(a['id'], quote=True)}' data-done='{e(W('n4_posted'), quote=True)}'>{e(W('n4_yes'))}</button>"
                     f"<button type='button' data-mv='{e(a['id'], quote=True)}'>{e(W('n4_move'))}</button></span></span>")
    elif nx:
        try:
            day = this_computer.strftime(date.fromisoformat(nx["date"]), "%a, %b %-d")
        except (ValueError, TypeError):
            day = ""
        boxes.append(_now("coral", W("n4_next").format(title=nx["title"]),
                          W("n4_next_small").format(day=day, stage={"idea": "Draft", "draft": "Draft", "ready": "Ready"}.get(nx["stage"], "")),
                          img=nx.get("thumb")))
    elif P.get("away"):
        boxes.append(_now("", P["away"], ""))
    else:
        boxes.append(_now("", W("n4_cal_none"), W("n4_cal_none_small")))
    return boxes


def _json_for_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _calendar_bar():
    e = html.escape
    try:
        import ideas
        st = ideas.calendar_state()
    except (Exception, SystemExit):
        st = {"away": W("pc_cant")}
    t0 = _today()
    soon, later = [], []
    for x in st.get("posts") or []:
        try:
            d = (date.fromisoformat(x["date"]) - t0).days
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= d <= 13 and x.get("stage") != "posted":
            soon.append((d, x))
        elif d > 13 and x.get("stage") != "posted":
            later.append((d, x))
    soon.sort(key=lambda z: (z[0], z[1].get("id", "")))
    later.sort(key=lambda z: (z[0], z[1].get("id", "")))
    pics = [x["thumb"] for _d, x in soon if isinstance(x.get("thumb"), str) and x["thumb"].startswith("/") and ".." not in x["thumb"].split("/")][:2]
    fan = "".join(f"<img src='{e(u, quote=True)}' alt=''>" for u in pics)
    if soon:
        d, nx = soon[0]
        day = t0 + timedelta(days=d)
        when = "Today" if d == 0 else "Tomorrow" if d == 1 else this_computer.strftime(day, "%a %b ") + str(day.day)
        ready = sum(1 for _d, x in soon if x.get("stage") == "ready")
        chips = (f"<span><i>{len(soon)}</i> coming up</span>" + (f"<span><i>{ready}</i> ready</span>" if ready else "")
                 + f"<span>Next: <i>{e(when)}</i> · {e(nx.get('title') or '')}</span>")
    elif st.get("away"):
        chips = f"<span>{e(st['away'])}</span>"
    elif later:
        d, nx = later[0]
        day = t0 + timedelta(days=d)
        chips = f"<span>Next: <i>{e(this_computer.strftime(day, '%b ') + str(day.day))}</i> · {e(nx.get('title') or '')}</span>"
        pics = [x["thumb"] for _d, x in later[:1] if isinstance(x.get("thumb"), str) and x["thumb"].startswith("/") and ".." not in x["thumb"].split("/")]
        fan = "".join(f"<img src='{e(u, quote=True)}' alt=''>" for u in pics)
    elif st.get("posts"):
        chips = f"<span>{e(W('pc_none'))}</span>"
    else:
        chips = "<span>Nothing planned yet</span>"
    return (f"<a class='pq hv' id='pcal' href='/calendar' aria-label='Open your posting calendar'><div class='ct'><h2 class='n'>{W('pc_n')}</h2><p>{e(W('pc_p'))}</p>"
            f"<div class='chips'>{chips}</div><span class='lnk2'>{e(W('pc_go'))}</span></div>"
            + (f"<div class='up'>{fan}</div>" if fan else "") + "</a>")


def _fan(photos):
    return "".join(f"<img src='{html.escape(photo_src(p), quote=True)}' alt=''>" for p in photos[:3])


def _parts(parts):
    out = []
    for p in parts or []:
        if not isinstance(p, dict):
            continue
        t = html.escape(str(p.get("text") or ""))
        out.append(f"<em>{t}</em>" if p.get("name") else t)
    return "".join(out)


TILES = (("", "t_kits"), ("reel", "t_reel"), ("carousel", "t_carousel"), ("stories", "t_stories"))
TILE_KITS_ITEM = "posts"


BOX_V35 = True


def box_v35():
    return BOX_V35 and os.environ.get("STUDIO_HOME_BOX_FOR_TESTS") != "v34"


def make_box():
    e = html.escape
    return (f"<div class='mk' id='mk' hidden><div class='mkbox' role='dialog' aria-modal='true' aria-labelledby='mkT' tabindex='-1'>"
            f"<div class='mkh'><h3 id='mkT'></h3><button type='button' id='mkX' aria-label='{e(W('mk_close'), quote=True)}'>&times;</button></div>"
            f"<p id='mkS'>{e(W('mk_sub'))}</p>"
            f"<div class='mklist' id='mkTop'><button type='button' class='mkr new' id='mkNew'><span class='im' aria-hidden='true'>+</span>"
            f"<span><b>{e(W('mk_new'))}</b><small>{e(W('mk_new_small'))}</small></span><span class='ar' aria-hidden='true'>&rarr;</span></button>"
            f"<button type='button' class='mkr new one' id='mkOne' hidden><span class='im' aria-hidden='true'>&#9654;</span>"
            f"<span><b>{e(W('mk_one'))}</b><small>{e(W('mk_one_small'))}</small></span><span class='ar' aria-hidden='true'>&rarr;</span></button></div>"
            f"<div class='mkone' id='mkOneAsk' hidden><div class='mklist'>"
            f"<button type='button' class='mkr one' id='mkOT' data-as='talking'><span class='im' aria-hidden='true'>&#9654;</span>"
            f"<span><b>{e(W('mk_one_talk'))}</b><small>{e(W('mk_one_talk_small'))}</small></span><span class='ar' aria-hidden='true'>&rarr;</span></button>"
            f"<button type='button' class='mkr one' id='mkOC' data-as='clip'><span class='im' aria-hidden='true'>&#9654;</span>"
            f"<span><b>{e(W('mk_one_clip'))}</b><small>{e(W('mk_one_clip_small'))}</small></span><span class='ar' aria-hidden='true'>&rarr;</span></button></div>"
            f"<button type='button' class='mkoneback' id='mkOB'>{e(W('mk_one_back'))}</button></div>"
            f"<div class='mkask' id='mkAsk' hidden><p class='mkfor' id='mkFor'></p><div class='mkab'>"
            f"<button type='button' id='mkAR' data-piece='reel'>{e(W('mk_ask_reel'))}</button>"
            f"<button type='button' id='mkAC' data-piece='carousel'>{e(W('mk_ask_carousel'))}</button></div></div>"
            f"<p class='mknote' id='mkNote' role='status' hidden></p>"
            f"<form class='mkname' id='mkName' hidden><label for='mkNm'>{e(W('mk_name_label'))}</label><div class='mknr'>"
            f"<input id='mkNm' type='text' maxlength='60' autocomplete='off' spellcheck='false'>"
            f"<button type='submit' id='mkNmGo'>{e(W('mk_name_go'))}</button></div></form>"
            f"<input class='mkfind' id='mkF' type='search' placeholder='{e(W('mk_find'), quote=True)}' aria-label='{e(W('mk_find'), quote=True)}' hidden>"
            f"<p class='mklab' id='mkLab' hidden>{e(W('mk_shoots'))}</p>"
            f"<div class='mklist' id='mkL'></div></div></div>")


def page_html(query="", start=False):
    try:
        force_year = "1" in (parse_qs(query or "").get("wrapped") or [])
    except ValueError:
        force_year = False
    f = facts(force_year=force_year, start=start)
    e = html.escape
    boxes = now_boxes(f)
    try:
        bk_box = backup_popup.card_box()
    except (Exception, SystemExit):
        bk_box = None
    live_card = " live" if (f.get("card") and not bk_box) else ""
    h = f.get("hello") or {}
    greet = _parts(h.get("greeting_parts")) if h.get("greeting_parts") else e(h.get("greeting") or W("hello_plain"))
    line = _parts(h.get("line_parts")) if h.get("line_parts") else e(h.get("line") or "")
    hello = (f"<section class='hello' id='hello' data-group='{e(str(h.get('group') or ''), quote=True)}'{' data-only=1' if h.get('only') else ''}>"
             f"<div class='bgs' aria-hidden='true'><img alt=''><img alt=''></div>"
             f"<div class='tx'><h2 id='hi'>{greet}</h2>{f'<p>{line}</p>' if line else ''}</div>"
             + (f"<p class='samplenote' id='sampleNote' hidden>{e(f['samples']['note'])}</p>" if f.get("samples") else "")
             + "</section>")
    tiles = "".join(
        (f"<a class='tl' href='/make-posts' data-make='{make}' data-item='tile' aria-label='{e(W('t_aria').format(word=W(key)), quote=True)}'>"
         if make else
         f"<a class='tl' id='kitsTile' href='/make-posts' data-go='kits' data-item='{TILE_KITS_ITEM}' aria-label='{e(W('t_kits_aria').format(word=W(key)), quote=True)}'>")
        + f"<img alt=''><b>{e(W(key))}</b></a>" for make, key in TILES)
    big = (f"<section id='s3'><h1 class='big'>{W('s3_n')}</h1><p class='sub'>{e(W('s3_p'))}</p>"
           f"<div class='tiles' id='tiles'>{tiles}</div></section>")
    grid = f.get("grid") or []
    if not grid and f.get("samples"):
        first = [ts[0] for ts in (f["samples"].get("tiles") or []) if ts]
        more = [n for ts in (f["samples"].get("tiles") or []) for n in ts[1:]]
        names = (first + more + first)[:6]
        grid = ["/home-sample?name=" + quote(str(n)) for n in names]
    stack = ("<div class='stack' id='stack'>" + "".join(f"<img src='{e(u, quote=True)}' alt=''>" for u in grid[:6]) + "</div>") if grid else ""
    posting = (f"<a class='pq hv' id='s4' data-item='posting' href='/calendar?view=grid'>"
               f"<div class='ct'><h2 class='n'>{W('s4_n')}</h2><p>{e(W('s4_p'))}</p><span class='lnk2'>{e(W('s4_go'))}</span></div>{stack}</a>")
    import brand
    editing = (f"<button class='row' id='s2' data-item='queue' type='button'><div><span class='n'>{W('s2_n')}</span><p>{e(W('s2_p'))}</p></div>"
               f"<div class='now' id='n2'>{boxes[1]}</div><span class='ar' aria-hidden='true'>&rarr;</span><span id='editingWords' hidden></span></button>"
               if brand.EDITING_QUEUE else "")
    card = (f"<div class='row hv{live_card}' id='s1' data-item='backup' role='button' tabindex='0' aria-haspopup='dialog'>"
            f"<span class='n'>{W('s1_n')}</span><p>{e(W('s1_p'))}</p>"
            f"<div class='now' id='n1'{' data-bk=1' if bk_box else ''}>{bk_box or boxes[0]}</div>"
            f"<a class='seeall' id='seeAll' href='/backups'>{e(backup_popup.W('see_all'))}</a><span class='ar' aria-hidden='true'>&rarr;</span></div>")
    low = f"<div class='low'>{_calendar_bar()}{posting}</div>{card}{editing}"
    recap = ""
    foot = ""
    r = None
    if r:
        chips = "".join("<span><i>%s</i> %s</span>" % (e(c.split(" ", 1)[0]), e(c.split(" ", 1)[1] if " " in c else "")) for c in r["chips"])
        title = W("rc_t").format(label=e(r["label"]), word=e(r["word"]))
        recap = (f"<div class='rc' id='rc' data-m='{e(r['month'], quote=True)}'{' hidden' if f['recap_hidden'] else ''}>"
                 f"<a class='all' href='{e(r['url'], quote=True)}' aria-label='{e(W('rc_watch_aria').format(label=r['label']), quote=True)}'></a>"
                 f"<div class='fan' id='rcFan'>{_fan(r['photos'])}</div><div><b id='rcT'>{title}</b><div class='chips' id='rcC'>{chips}</div></div>"
                 f"<span class='playbtn' aria-hidden='true'>{e(W('watch'))}</span>"
                 f"<button class='x' id='rcX' type='button' title='{e(W('rc_hide_title'), quote=True)}' aria-label='{e(W('rc_hide_aria'), quote=True)}' aria-haspopup='true' aria-expanded='false'>&times;</button>"
                 f"<div class='rcmenu' id='rcM' hidden><button type='button' data-h='month'>{e(W('rc_month'))}</button>"
                 f"<button type='button' data-h='all'>{e(W('rc_all'))}</button></div><p class='rcnote' id='rcNote' role='status'></p></div>")
        foot = f"<span id='rcBack'{'' if f['recap_hidden'] else ' hidden'}><button id='rcShow' type='button'>{e(W('rc_show'))}</button></span>"
    year = ""
    y = f.get("year_bar")
    if y:
        year = (f"<div class='yr' id='yr'><a class='all' href='{e(y['url'], quote=True)}' aria-label='{e(W('yr_watch_aria').format(year=y['year']), quote=True)}'></a>"
                f"<div class='fan' id='yrFan'>{_fan(y['photos'])}</div><div><b>{W('yr_b').format(year=e(y['year']))}</b><small>{e(W('yr_small'))}</small></div>"
                f"<span class='playbtn' aria-hidden='true'>{e(W('watch'))}</span></div>")
    sm = f.get("samples") or None
    data = {"hello_photos": f.get("hello_photos") or [], "tiles": f.get("tiles") or [],
            "samples": {"hello": sm["hello"], "tiles": sm["tiles"], "framing": sm.get("framing") or {}} if sm else None}
    words = dict(home_base.WORDS)
    words.update(home_base.OUR_WORDS)
    words.update({"rc_didnt": W("rc_didnt")})
    words.update({k: W(k) for k in list(WORDS) + list(OUR_WORDS) if k.startswith("mk_")})
    return ("<!doctype html><html lang='en' class='h-off h-soft'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title())}</title><style>{look.head_css()}{CSS_EXTRA}{backup_popup.CSS}{about_you.HOME_CSS}{__import__('two_looks').HOME}</style></head><body class='home30' data-stamp='{e(fingerprint())}' data-box='{1 if box_v35() else 0}'>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}"
            f"<span class='when' id='when'>{e(f['today'])}</span>"
            f"<span class='fold'>"
            f"<button type='button' class='hq top' id='howQ' aria-label='{e(W('how_q'), quote=True)}' aria-haspopup='dialog'>?<span class='tip2' aria-hidden='true'>{e(W('how_q'))}</span></button></span></div>"
            f"<p class='offline' id='offline' hidden>{e(W('offline'))}</p>"
            + (f"<p class='offline' id='cantRead' role='status'>{e(f['settings'])}</p>" if f.get("settings") else "") +
            f"{hello}{big}{low}"
            f"{backup_popup.panel_html()}{about_you.home_card()}{recap}{year}<p class='foot'>{foot}</p>{make_box()}{backup_popup.box_html()}{how_box(f)}{about_you.home_popup()}"
            f"</div><script type='application/json' id='facts'>{_json_for_script(data)}</script>"
            + ("<script src='/box.js'></script>" if box_v35() else "") +
            f"<script>const W = {_json_for_script(words)};{home_base.JS_SHARED}{HELLO_JS}{SCRIPT}{backup_popup.script()}</script></body></html>")


POST_ROUTES = ("/home-recap",)


def _answer(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def handle_post(handler, path, query):
    import arrange
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _answer(handler, {"ok": False, "problem": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _answer(handler, {"ok": False, "problem": arrange.NOT_UNDERSTOOD}, 400)
        if (path != "/home-recap" or not isinstance(body, dict) or set(body) - {"hide", "month"} or body.get("hide") not in ("month", "all", "show")
                or ("month" in body and body["month"] is not None and not isinstance(body["month"], str))
                or (body["hide"] == "month" and not _month_ok(body.get("month")))):
            return _answer(handler, {"ok": False, "problem": arrange.NOT_UNDERSTOOD}, 400)
        try:
            kept = set_recap_hide({"month": body.get("month"), "all": "all", "show": ""}[body["hide"]])
        except OSError as e:
            say(f"home: couldn't save the recap choice ({e.__class__.__name__})")
            return _answer(handler, {"ok": False, "problem": W("rc_didnt")}, 500)
        return _answer(handler, {"ok": True, "hide": kept})
    except (Exception, SystemExit) as e:
        say(f"home: POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _answer(handler, {"ok": False, "problem": W("rc_didnt")}, 500)
        except (Exception, SystemExit):
            pass


def write_page():
    HOME.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page_html(), encoding="utf-8")
    return PAGE


def url():
    f = HOME / "posting-url.txt"
    def alive(u):
        try:
            this_computer.open_local(u, timeout=1).read(1)
            return True
        except Exception:
            return False
    if f.exists():
        base = f.read_text(encoding="utf-8").strip().rsplit("/", 1)[0]
        if alive(base + "/home"):
            return base + "/home"
    HOME.mkdir(parents=True, exist_ok=True)
    import fresh
    try:
        fresh.start_server([sys.executable, str(HERE / "posting_queue.py"), "serve"], "posting")
    except OSError:
        return None
    for _ in range(50):
        time.sleep(0.1)
        if f.exists():
            base = f.read_text(encoding="utf-8").strip().rsplit("/", 1)[0]
            if alive(base + "/home"):
                return base + "/home"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("page"); sub.add_parser("url"); sub.add_parser("pending"); sub.add_parser("seen"); sub.add_parser("journey")
    d = sub.add_parser("did"); d.add_argument("category", choices=CATEGORIES); d.add_argument("--note")
    c = sub.add_parser("click"); c.add_argument("item", choices=CATEGORIES)
    hl = sub.add_parser("hello"); hl.add_argument("--mark", action="store_true")
    a = ap.parse_args()
    import fresh
    fresh.announce()
    if a.cmd == "page":
        say(str(write_page()))
    elif a.cmd == "url":
        u = url()
        if not u:
            say(f"STOP: couldn't start {brand.the_name()}'s page server.")
            return 2
        say(u)
    elif a.cmd == "pending":
        say(json.dumps(pending(), indent=1))
        try:
            import arrange
            for w in arrange.waiting():
                say(arrange.waiting_line(w))
        except Exception:
            pass
    elif a.cmd == "seen":
        mark_seen(); say("ok")
    elif a.cmd == "did":
        say(json.dumps(record_done(a.category, a.note)))
    elif a.cmd == "click":
        record_click(a.item); say("ok")
    elif a.cmd == "journey":
        say(json.dumps(load_journey(), indent=1))
    elif a.cmd == "hello":
        say(json.dumps(hello(a.mark), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
