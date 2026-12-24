#!/usr/bin/env python3
"""The Assistant's home page (Nicole's v28, Nov 17; posts first since her v29, Nov 19), in the Claude app's browser pane.

Top to bottom, in Nicole's v30 look (her pages/home-new-look.html and screenshot 01, Nov 21): the bar ("THE
ASSISTANT" in her one accent, by Horizon Found, the date, Open my Assistant folder); the hello, ONE wide photo framed
on its faces (from the 1600 px copies) with a greeting and one line from her approved lines over it (hello_lines.py:
it only lifts them up, no reminders, no button, no "Another hello"); Turn your shoots into posts with four photo
tiles, Reels, Carousels, Stories and Post kits (her v34, Nov 30: Captions is off the home page, the fourth tile opens
the post kits screen, and the See all my post kits button under the tiles is gone); My posting queue (with the
last three posts of their grid) beside Back up a card and My editing queue stacked, each on its own light card, each
saying what is going on right now; the monthly recap card on tan; and the Your year bar in its dates. No list of
post kits, so it stays clean after years of shoots: every backup and every post kit is on its own screen
(home_base.py). The v30 look is this page's alone (HOME_LOOK, one block); every other page keeps look.py's. Served
live by the posting server at /home (posting_queue.py serve), which also opens folders and pages for its buttons
and records which card was pressed. The photos in the hello and on the tiles are the ones they already chose (their
reels, carousels, stories and grid picks), a new set every few hours (home_photos.py: her v32, section 3).

A click in the pane cannot type into the chat for them, so the two steps that need a conversation show, on their
own screens, what to paste ("backup now", "make my posts") with a Copy button. Every press of a card is kept in
~/.studio/journey.json, so whatever they say next, the assistant already knows what they pressed, whether it is
their first time there, and what they did last time in that category: first time, a short explanation and "want
to dive in?"; later, pick up where they left off.

Kept by this page, beside what was already kept: ~/.studio/home-recap.json (whether they hid the monthly recap:
for one month, or for good; home-recap.prev.json is the choice before). Routes of its own on the posting server:
POST /home-recap (behind the pickers' same-page-only guard). The faces are faces.py's (GET /kit-faces).

    python3 home.py page            write ~/.studio/home.html (a saved copy; the live page is /home)
    python3 home.py url             the live page's address (starts the posting server if needed)
    python3 home.py pending         clicks Claude hasn't answered yet, with that category's history (JSON)
    python3 home.py seen            mark them answered
    python3 home.py did <category> [--note "..."]   remember something done in a category
    python3 home.py journey         the whole record
    python3 home.py hello [--mark]  which hello to give: a first-time introduction, or a warm hello that never opens with what is due (JSON)

Categories: backup, posts, queue, posting, reel, folder, tile. A press on one of the three photo tiles that make
something (Reels, Carousels, Stories) is kept as "tile" (Nicole, Nov 22): the tile has already taken them to the page
they asked for, so `pending` leaves it out (no first-time explanation, no "Want to dive in?" in the chat), and the
hello counts it as having started posts. The fourth tile, Post kits, opens the post kits screen and is kept as
"posts", as the See all my post kits button it took the place of was (TILE_KITS_ITEM).
"""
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
import brand  # noqa: E402
import look  # noqa: E402  (the font, the colours and the rules every page shares)
import home_base  # noqa: E402  (the home base's words, look and two screens)
import backup_popup  # noqa: E402  (Back up a card, the box on this page that starts the backup itself)
import about_you  # noqa: E402  (round 33: the get-to-know-you pop-up and card)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
JOURNEY = HOME / "journey.json"
PAGE = HOME / "home.html"
CATEGORIES = ("backup", "posts", "queue", "posting", "reel", "folder", "tile")
# Presses the page itself has answered (a tile asks which shoot and lands on its page): kept in the record, never
# handed to the chat as something to explain (Nicole, Nov 22). Back up a card is one of them since Nov 23: its press
# opens the box that starts the backup itself (backup_popup.py).
ANSWERED_BY_PAGE = ("tile", "backup")


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        # A PC only (as kit.py's say): Windows reports a reader that has gone away as "invalid argument" (EINVAL),
        # not as a broken pipe, and the work goes on, as it does on a Mac. A Mac raises anything else, as before.
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):   # unproven on a real PC
            raise


def now():
    return datetime.now().isoformat(timespec="seconds")


# ---------- the journey: what they've pressed and done ----------

# One read, change and save of the record at a time in this program: the page server answers two clicks at once,
# and on a PC a save can't put the new record in place while another thread has the old one open to read it
# (seen on GitHub's Windows machines, Nov 6: six threads saving at once lost 16 to 31 of 240 saves). A Mac never
# refused, and gives the same bytes either way.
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
            # on a PC, opening the record in the instant another program puts a new one in place is refused:
            # wait a moment (about three seconds in all). A Mac never refuses; a real refusal is passed on.
            if not this_computer.WINDOWS or i == 24:
                raise
            time.sleep(0.01 * (i + 1))
    return {"clicks": [], "done": {}, "hellos": {"first": None, "count": 0}}


def save_journey(j):
    HOME.mkdir(parents=True, exist_ok=True)
    # A scratch name of this program's and this thread's own: a command (`home.py did`, `hello --mark`) and a
    # click on the home page can save at the same moment, and with one shared name ("journey.json.tmp", before
    # Nov 6) one could take the other's file away mid-save. The bytes saved are the same as ever.
    tmp = JOURNEY.with_name(f"{JOURNEY.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(j, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, JOURNEY)   # on a PC, waits a moment if the page server is reading it right then
    except BaseException:
        try:
            tmp.unlink()                      # only the scratch copy just written here, never the record itself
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
    """Unanswered clicks, newest last, each with what they've done in that category before. A tile's press is
    left out: the page has answered it already (ANSWERED_BY_PAGE)."""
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


# ---------- the hello: an introduction the first time, the day's rundown once they know their way around ----------

HELLO_WORDS = {
    "first": "They have never been here. Introduce yourself with the first-time script in the skill. No rundown of the day.",
    "new": "They've said hello before but haven't done anything yet. One warm line and the one first step. No introduction again, no rundown.",
    "getting-started": "They've done one side but not the other. Never what is due or late (Nicole, Nov 22): a card that is in, if there is one, then one line inviting them to what they haven't tried.",
    # their settings are there and can't be read (drive safety, T16): never the first-time introduction
    "settings-unreadable": "Their settings can't be read right now, and nothing was changed. They are NOT new: no introduction and no first step. Say so in one plain line, then run studio_file.py found and read back what it shows; adopt it only on their yes.",
    "regular": "They know their way around. A warm line and a card that is in, if there is one; never what is due, late or waiting to post (Nicole, Nov 22). Then what they can say next.",
}


def hello(mark=False):
    """Which hello to give (Dustin, Nov 5: a brand-new photographer who said hi got "nothing due, nothing
    waiting, no card in", a status report on a day with nothing in it, where an introduction belonged).
    The stage comes from what they have actually done, never from how many times they've said hello:
    first (nothing done, never greeted), new (nothing done, greeted before), getting-started (a backup or
    posts, not both), regular (both)."""
    j = load_journey()
    h = j.get("hellos") or {"first": None, "count": 0}
    g = gather()
    done = {c: d for c, d in (j.get("done") or {}).items() if d.get("count")}
    did = {"backup": bool(g["setup"] or done.get("backup")),
           "posts": bool(done.get("posts") or done.get("reel") or g["kits"]
                         or any(c.get("item") == "tile" for c in j.get("clicks") or []))}   # a tile pressed: posts started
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
    except (Exception, SystemExit):  # noqa: BLE001
        trouble = ""
    if trouble:                              # only when it can't be read: say it in one plain line after the hello
        out["posting_queue"] = trouble
    if mark:
        with _JOURNEY_LOCK:
            j = load_journey()               # read again: a click may have been saved while the day was gathered
            h = j.get("hellos") or {"first": None, "count": 0}
            h["first"] = h.get("first") or now()
            h["last"] = now()
            h["count"] = h.get("count", 0) + 1
            j["hellos"] = h
            save_journey(j)
    return out


# ---------- what matters today ----------

def card_in():
    """A memory card mounted right now: a volume with a DCIM folder. Name and rough count, or None."""
    pretend = os.environ.get("STUDIO_CARD_FOR_TESTS")      # the tests' own: "none", or "EOS_DIGITAL:1234" (no drive is looked at)
    if pretend:
        name, _, n = pretend.partition(":")
        return {"name": name, "files": int(n)} if n.isdigit() else None
    import studio_file
    for c in studio_file.cards_in():   # /Volumes on a Mac, drive letters on a PC; never a drive they said is their own (T5)
        n = 0
        for root, _, files in os.walk(Path(c["path"]) / "DCIM"):
            n += len([f for f in files if not f.startswith(".")])
            if n > 20000:
                break
        return {"name": c["shown"], "files": n}
    return None


def fingerprint():
    """Changes when anything the page shows might have changed: the Studio File, the queues, the journey,
    the Content folder, a card coming or going. The page polls this and reloads itself when it moves."""
    parts = []
    try:  # an update to the Assistant counts as a change too, so an open home page reloads into the new one
        import fresh
        parts.append(str(fresh.code_stamp()))
    except Exception:
        parts.append("?")
    # (not the record of what was pressed: the page shows nothing from it since Nov 14, and reloading after a
    # press wiped the line a press had just put under its button)
    for f in ("studio.json", "queue.json", "posting.json", "kit-archive.json", "posting-url.txt", "calendar.json", "about-you.json"):   # Dec 3: + the calendar; round 33: + about-you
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
    """Everything the page shows, read from what the Studio already keeps. Each part fails soft."""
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
        # the newest backup, so its report is one click away from Home (Dustin, Nov 5)
        backed = [s for s in q["shoots"] if s.get("studio")]
        if backed:
            last = max(backed, key=lambda s: s.get("added", ""))
            same = [s for s in backed if edit_queue.same_backup(s.get("studio"), last["studio"])]     # (N43: however its place was typed)
            g["last_backup"] = {"when": (last.get("added") or "")[:10], "shoots": len(same), "photos": sum(s.get("count") or 0 for s in same),
                                "clips": sum(s.get("clips") or 0 for s in same)}
    except (Exception, SystemExit):     # an unreadable queue.json ends edit_queue.load with SystemExit: the page still comes
        pass
    try:
        import posting_queue
        p = posting_queue.load()
        if p.get("pieces") or p.get("interval"):
            g["tank"] = posting_queue.tank_words(p)
        for r in posting_queue.reminders(p):
            g["notes"].append(("post", r if isinstance(r, str) else r.get("words", "")))
    except (Exception, SystemExit):     # a damaged posting.json ends posting_queue.load with SystemExit: the hello and the page still come
        pass
    try:
        import posts
        h = posts.home()
        if h:
            g["home_folder"] = str(h)
            # every shoot folder in Your Content that holds a kit record, also one whose page was never written
            # (Nicole, v25: her newest shoot didn't show until its hidden page was made)
            g["kits"] = [k for k in posts.kits(h) if k.get("kit") or (Path(k["path"]) / ".kit" / "kit.json").is_file()][:6]
    except Exception:
        pass
    try:
        g["card"] = card_in()
    except Exception:
        pass
    return g


# ---------- the page ----------
#
# The home page, top to bottom (Nicole's v30, Nov 21; v28 and v29 before it, built our way):
#   the bar          the name in her accent, the date (hidden under 560 px), Open my Assistant folder (a link-style
#                    button, what it did shown beside it)
#   the hello        one wide photo framed on its faces (faces.py), 1.22x toward them, changing every few seconds;
#                    a greeting and one line from her approved lines (hello_lines.py), kept for a visit
#   posts first      Turn your shoots into posts, the four tiles (data-make: what each makes; Post kits makes nothing);
#                    My posting queue beside Back up a card and My editing queue, each with what is going on now
#   the recap card   the month's numbers (wrapped.py), Watch, and the x that hides it (kept in home-recap.json)
#   Your year        the bar, only in its dates (Dec 1 to Jan 15, after about a year: wrapped.home_answers)
# Everything on it is read fresh, and only read, from what the Assistant already keeps (the hello's choice is the one
# thing written: hello_lines keeps it for a visit). The server draws the words; the page's script loads the photos.
# No path is in the page: a photo is a kit's folder name and a number (/kit-photo), a face a kit and numbers.

# The words to paste in the chat for the two steps that start a conversation (shown on their own screens).
SAY = {"backup": home_base.WORDS["b_say"], "posts": home_base.WORDS["m_say"], "setup": "set up my Assistant folder"}

# Nicole's words (her v30 pages/home-new-look.html, Nov 21; v28's home-test.html and v29's home-preview.html before
# it), whole. "You would say what it is": the labels are plain on purpose (her section 10); do not make them clever.
# <em> is hers (the accent word: "into posts"; on the cards it is drawn plain in the v30 look). {…} is filled in.
# Gone in v30, by her ask (UPDATE-v30 sections 2 and 3): "↻ Another hello", the hello's button and every reminder
# line in it, the "Newest: …" box beside See all my post kits, and the heading "Also in your Assistant" (hers hides it).
# Gone in v34, by her ask (UPDATE-v34 sections 2 and 3, Nov 30): the Captions tile ("it just feels too AI"), and the
# "See all my post kits →" / "Create your post kits →" button under the tiles ("the tile does its job now").
WORDS = {
    "folder": "Open my {short} folder",
    "hello_plain": "Hello.",
    "s3_n": "Turn your shoots <em>into posts</em>",
    "s3_p": "Turn your shoot into reels, carousels, and stories.",
    # the four tiles (her v30 section 4; v34 section 3): a photo each, the word on it
    "t_reel": "Reels",
    "t_carousel": "Carousels",
    "t_stories": "Stories",
    "t_kits": "Post kits",                          # hers: "The label isn't final", so it is this one word in the list
    "s1_n": "Back up <em>a card</em>",
    "s1_p": "Copies your card to your drive, checks every photo, and sorts it into shoots.",
    "s2_n": "My editing <em>queue</em>",
    "s2_p": "The shoots you need to edit and when they're due.",
    # Dec 3 (Nicole, one set of dates, her approved mock-up): the posting queue card is "Your grid" now
    "s4_n": "Your <em>grid</em>",
    "s4_p": "A quick look at your feed, and what's coming next.",
    "s4_go": "See your grid →",
    "s4_grid": "Your grid, newest first",
    "n4_ask": "Did you post {who} {kind}?",
    "n4_set_for": "It was set for {day}.",
    "n4_yes": "Yes, posted", "n4_move": "Move it",
    "n4_next": "Next up: {title}",                      # ours: nothing waiting on a "Did you post it?"
    "n4_next_small": "{day} · {stage}",
    "n4_cal_none": "Nothing on your calendar yet",      # ours
    "n4_cal_none_small": "Open a post kit and put a post on your calendar",
    "n4_posted": "Posted. Nice!",
    # Dec 3, round 3 (Nicole's approved mock-up howitworks.html): the ? at the top and How it works, word for word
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
    # what is going on right now, card by card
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
    # the monthly recap card and the Your year bar
    "rc_t": "Your {label}, <em>{word}</em>",
    "watch": "Watch",
    "rc_hide_title": "Hide",
    "rc_hide_aria": "Hide the monthly recap",
    "rc_month": "Hide it for this month",
    "rc_all": "Stop showing monthly recaps",
    "rc_show": "Show my monthly recap",
    "yr_b": "Your {year}, <em>wrapped.</em>",
    "yr_small": "Your year with the Assistant, story by story. Ready to share.",
    # the four tiles ask which shoot, then go straight there (her section 4; screenshots 02 and 03)
    "mk_reel": "Create a <em>reel</em>",
    "mk_carousel": "Create a <em>carousel</em>",
    "mk_stories": "Create your <em>stories</em>",
    "mk_captions": "Write your <em>captions</em>",
    "mk_sub": "Start something new, or pick a post kit.",     # v36 section 16 (Nicole, Dec 1)
    "mk_new": "Build a new post kit",       # v36 section 14 (Nicole, Dec 1): was "A new shoot"
    "mk_new_small": "Pick the folder with your finished photos",
    "mk_one": "Just one video",                 # her v33, section 1: one word in the list, hers to rename
    "mk_shoots": "Your most recent post kits",   # v36 section 16: the six worked on last; the search finds the rest
    "mk_more": "Search to find any of your {n} post kits.",   # v36 section 16: under the six, when there are more
    "mk_vault": "My vault",
    "mk_vault_small": "Mix photos and clips from all your shoots",
    "mk_find": "Search your post kits",       # v36 section 16
    "mk_nothing": "Nothing matches \"{q}\".",
    "mk_close": "Close",
    "mk_photos": "{n} photos",
}
# Ours, where hers has none. Each is a draft for Dustin and Nicole.
OUR_WORDS = {
    # (v36 fix round) the Create window's line with no post kit yet: hers is "Start something new, or pick a post
    # kit." (section 16) and there is none to pick; the older "pick the folder with your finished photos" is retired
    # (section 6: Build a new post kit opens the box, and Create a single post needs no folder)
    "mk_sub_none": "Start something new.",
    # the last backup, when "every one checked" would not be true of it: no claim is made that was not measured
    "n1_last_plain": "{count}",
    "n1_last_sample": "Keep the card: this was a sample",          # the report's own words for a sample backup
    "n1_last_look": "Something needs a look: see the report",      # hers, from the Back up a card screen
    # ready posts and no posting rhythm set: days of posts can't be worked out, so none are claimed
    "n4_no_rhythm": "No posting rhythm set yet",
    "n4_day": "About 1 day of posts",
    "n4_single": "single post",                                     # a piece of the kind "single", said in words
    # the recap card: one link for the whole card (hers is the card itself), and a save that did not work
    "rc_watch_aria": "Watch your {label} recap",
    "yr_watch_aria": "Watch your {year}, story by story",
    "rc_didnt": "That didn't work. Try again in a moment.",
    # the four tiles, for a screen reader (the word on the photo says what it is; this says where it goes)
    "t_aria": "{word}: make them from one of your shoots",
    "t_kits_aria": "{word}: every post kit you have, and how to make one",
    # "Create a reel: which shoot?" (her section 4), where hers has none
    "mk_photo": "{n} photo",                                        # one photo (hers always says "photos")
    "mk_picking": "Pick the folder in the window that opened. Your photos are copied, never moved.",
    "mk_list_cant": "Couldn't load your shoots. Try again in a moment.",
    "mk_didnt": "That didn't work. Try again in a moment.",
    # Captions asked which words they wanted after the shoot was picked (Nicole, Nov 22). Since her v34 no tile
    # opens the box for captions, so mk_captions and these three are drawn (hidden) and never shown: kept, unused,
    # with the box's code, in case Captions comes back to the home page. The words page itself is untouched.
    # + A new shoot whose name is taken (Nicole, Nov 23: "notify them its taken and give option for a new name"):
    # the line that says so is new_shoot.WORDS["taken"]; these are the name box's label and its button
    # Just one video (Nicole's v33, section 1), in Create a reel: everything but its name ("mk_one", hers) is ours.
    # The two kinds: "Talking to camera" is her reel chooser's own card name.
    "mk_one_small": "Pick one video from anywhere on your computer. No shoot or folder needed.",
    # Nicole's v35 (BOX_V35): + A new shoot and the single post both open the one box that adds photos like Lightroom
    # (new_kit_box.py). The row's name and the two small lines are cut from her own words (her box's lede, her
    # Single posts row); "{n} posts" / "1 post" are her row's count.
    "mk_new_small_box": "Add the finished photos and videos from your shoot. One, ten or all of them.",
    "mk_single_post": "Create a single post",   # hers since v36 section 16 (Nicole, Dec 1); was "Single post"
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


# ---------- hiding the monthly recap: kept with the photographer's own records, never in the browser ----------
#
# Hers keeps it in the browser (her test page) and says: "In the real Assistant, keep it with the photographer's
# settings." Ours:  ~/.studio/home-recap.json   {"hide": "2026-11" | "all" | ""}   (home-recap.prev.json: before)

RECAP = HOME / "home-recap.json"
RECAP_PREV = HOME / "home-recap.prev.json"
_RECAP_LOCK = threading.Lock()
POST_CAP = 2000                 # a press on the card's menu is a few dozen bytes


def recap_hide():
    """What they chose: "all" (stop showing monthly recaps), a month "2026-11" (hidden for that month), or ""."""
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
    """Save the choice ("all", a month, or "" to show it again), whole, with the choice before kept beside it.
    A press that changes nothing writes nothing."""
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


# ---------- what is going on right now ----------

# hers (hello.js who()): "Katie Austin Maternity" -> "Katie’s"; anything else stays whole
_NOT_A_NAME = ("The", "At", "A", "An", "My", "Our", "Test", "Home", "Family", "Fall", "Spring", "Summer", "Winter", "Holiday", "Christmas")


def who(name):
    name = str(name or "").strip()
    try:                                # the vault (v29) reads whole, "My vault reel is waiting": one helper says so
        import vault
        if vault.who(name) is not None:
            return name
        import single_posts             # ours (v39 fix): so does the Single posts kit, never "Single’s reel"
        if name == single_posts.NAME or single_posts.is_standing_name(name):
            return name
    except Exception:  # noqa: BLE001
        pass
    first = (name.split() or [""])[0]
    if len(first) > 1 and first[0].isupper() and first[1:].islower() and first.isalpha() and first.isascii() and first not in _NOT_A_NAME:
        return first + "’s"
    return name


def short_day(iso):
    """ "Nov 13", as her boxes write a day (the year left off)."""
    try:
        d = date.fromisoformat(str(iso)[:10])
        return d.strftime("%b ") + str(d.day)
    except ValueError:
        return ""


def _today():
    try:
        import edit_queue
        return edit_queue.today()               # STUDIO_TODAY, for tests, as the queues read it
    except Exception:  # noqa: BLE001
        return date.today()


class _Photos:
    """A kit's small copies, by number, for one drawing of the page: which there are (and their version mark for
    the address), and which kits still need theirs made."""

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
            except (Exception, SystemExit):  # noqa: BLE001
                got = {}
            self.by_kit[name] = got
        return self.by_kit[name]

    def one(self, name, n):
        """{"kit", "n", "v"} for a photo that can be shown now or soon (its small copy is made, or can be), else None."""
        k = self._kit(name)
        p = (k.get("photos") or {}).get(n)
        if not p or (p["missing"] and not p["have"]):
            return None
        if not p["have"]:
            self.need[name] = k
        return {"kit": name, "n": n, "v": p["v"], "way": p.get("way") or ""}

    def start(self):
        """Have the copies that are missing made, in a process of their own (as the kit page does)."""
        for k in self.need.values():
            try:
                import arrange
                if not arrange.cant_make(k["kit"], k["rows"]):
                    arrange.start_previews(k["kit"])
            except (Exception, SystemExit):  # noqa: BLE001
                pass


def photo_src(p):
    """A small copy's address: the kit's folder NAME and the photo's number, never a path."""
    return "/kit-photo?kit=%s&n=%d&size=s&v=%s" % (quote(p["kit"], safe=""), p["n"], quote(p.get("v") or "", safe=""))


def _thumb_src(t):
    """A posting piece's small picture ("posting-thumbs/<file>") as an address of this server, or None."""
    try:
        if not isinstance(t, str) or not t.startswith(("posting-thumbs/", "feed/")) or "\\" in t or ".." in t.split("/"):
            return None
        if not (HOME / t).is_file():
            return None
        return "/" + quote(t, safe="/")
    except (OSError, ValueError):
        return None


# ---------- the photos on the page (Nicole's v30 sections 2 and 4; her v32 section 3) ----------
#
# The hello: ONE wide photo at a time, wide photos first ("they crop best into a wide strip"), the shoot the
# hello's line names first, then the other shoots taking turns; a few more photos of any shape only when there are
# fewer than HELLO_FEW wide ones. The tiles: four photos, each from a different shoot when there are four shoots
# (fewer: the shoots take turns, a different photo each time), and the page takes the first of a tile's few
# candidates that has a face. Every photo is a kit's folder name and a number (/kit-photo, arrange.py's route), never a path,
# and only the kit's own copies are ever sent (the 1600 px one, size=l; never the photo itself).
#
# Since her v32 (section 3: "the selections of the photos don't look great, like at the header... change the header
# every now and then"): the photos are the ones they already CHOSE (their reels' orders, their carousel and stories
# designs, their grid picks), a shoot's favorites only when nothing was chosen in it, and the set on the page is a
# new one every few hours, kept by the Assistant (home_photos.py holds the rules; nothing for them to choose by
# hand, by her say: "it should just look great").
import home_photos  # noqa: E402
HELLO_MOST = home_photos.HELLO_MOST     # photos the hello goes through
HELLO_FEW = home_photos.HELLO_FEW       # fewer wide photos than this: photos of any shape join after them
TILE_CANDS = home_photos.TILE_CANDS     # photos a tile may choose from (the first with a face wins)


def _shoots(got):
    """The shoots the photos come from, newest first: [(kit folder, numbers)], the photos they chose in each (a
    shoot with nothing chosen: its favorites). Only the post kits the post kits screen lists and has not archived
    (so never My vault, whose photos are the shoots' own)."""
    try:
        listed = {k["folder"] for k in home_base.kits() if not k["archived"]}
    except (Exception, SystemExit):  # noqa: BLE001
        listed = set()
    kits = [k for k in (got or {}).get("kits", []) if k.get("folder") in listed and not k.get("vault")]
    kits.sort(key=lambda k: (k.get("date") or "", k.get("folder") or ""), reverse=True)
    return home_photos.shoots_from(kits)


def photo_set(pics, shoots, first=None, now=None):
    """(the hello's photos [{kit, n, v}], the four tiles [{kit, cands: [{n, v}]}]) from the set the Assistant is
    keeping right now (home_photos.current: a new one every few hours), the hello's own shoot (first) leading the
    hello when the set holds photos of it."""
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
    """One from each list in turn, then the second of each, and so on, up to most."""
    out, r = [], 0
    while len(out) < most and any(r < len(x) for x in lists):
        for x in lists:
            if r < len(x) and len(out) < most:
                out.append(x[r])
        r += 1
    return out


def hello_photos(pics, shoots, first=None):
    """[{kit, n, v}] for the hello, wide favorites first (the hello's own shoot first). (v30's own order, with
    nothing kept: the page draws from photo_set since v32; this and tile_photos stay for what it replaced.)"""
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
    """Four tiles, each {kit, cands: [{n, v}]}: a different shoot each while there are shoots enough; with fewer,
    the shoots take turns and each turn uses photos of that shoot no tile has used yet. No photo the hello opens on
    (skip: [(kit, n)]). No shoots: no tiles (grey placeholders)."""
    if not shoots:
        return []
    used = set(skip)
    out = []
    for i, _make in enumerate(TILES):
        folder, favs = shoots[i % len(shoots)]
        ps = [p for p in (pics.one(folder, n) for n in favs) if p]
        fresh = [p for p in ps if (folder, p["n"]) not in used]
        cands = [{"n": p["n"], "v": p["v"]} for p in (fresh or ps)][:TILE_CANDS]
        if len(shoots) < len(TILES):          # a shoot with more tiles to fill: this tile keeps only its share
            share = max(1, len(cands) // -(-(len(TILES) - i) // len(shoots)))
            cands = cands[:share]
        used.update((folder, c["n"]) for c in cands)
        out.append({"kit": folder, "cands": cands} if cands else {})
    return out


def grid_now(st=None):
    """Dec 3 (Nicole, one set of dates): "Your grid" on home: six of the Grid view's tiles (ideas.calendar_state, the
    one plan), newest first, from the next two posts coming up back through the ones before them (marked posted, or
    whose day went by), then the posts read from their Instagram (pinned ones left out: old ones kept at the top).
    Pictures only, no labels or outlines. Addresses of this server's own pictures only. (Before Dec 3: the posting
    queue's posts in line, then the posted ones, then their Instagram.)"""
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
        if u and u.startswith("/") and ".." not in u.split("/") and u not in out:     # ours (v39 fix): never an address that climbs out
            out.append(u)
    for u in st.get("feed_all") or []:
        if u not in out:
            out.append(u)
    return out[:6]


def facts(force_year=False, start=False):
    """Everything the home page shows, read from what the Assistant already keeps. Each part fails soft: one
    record that can't be read never takes the page with it. Names and numbers only, never a path."""
    day = _today()
    iso = day.isoformat()
    f = {"today": day.strftime("%A, %B ") + str(day.day), "me": "", "card": None, "backup": None, "queue": [], "kits": 0,
         "newest": None, "posting": {"today": [], "late": [], "posted_week": [], "ready": 0, "per_week": None},
         "year": None, "recap": None, "recap_hidden": False, "year_bar": None,
         "hello": None, "hello_photos": [], "tiles": [], "grid": []}
    pics = _Photos()
    f["settings"] = home_base.settings_unreadable()      # the plain line, when their settings can't be read (T16)
    try:
        f["card"] = card_in()
    except Exception:  # noqa: BLE001
        pass
    # 1. the last backup, and how it stands (from its own records, when they can be found)
    try:
        import edit_queue
        q = edit_queue.load()
        backed = [s for s in q["shoots"] if isinstance(s, dict) and s.get("studio")]
        if backed:
            last = max(backed, key=lambda s: s.get("added") or "")
            same = [s for s in backed if edit_queue.same_backup(s.get("studio"), last["studio"])]     # (N43: however its place was typed)
            b = {"when": (last.get("added") or "")[:10], "photos": sum(s.get("count") or 0 for s in same if isinstance(s.get("count"), int)),
                 "clips": sum(s.get("clips") or 0 for s in same if isinstance(s.get("clips"), int)), "state": "unknown"}
            try:
                rec = home_base.records_today(last["studio"], home_base.note_of(last))
                st = home_base.backup_status(rec) if rec else {"known": False}
                if st.get("known"):
                    b["state"] = "sample" if st.get("sample") else "safe" if st.get("safe") is True else "look"
                    if st.get("words") and b["state"] == "look":
                        b["words"] = st["words"]            # v26 drive safety (D6, D13, T24): what is wrong, said here too
            except Exception:  # noqa: BLE001
                pass
            f["backup"] = b
        # 2. the editing queue, in its own order (soonest due first)
        for s in edit_queue.waiting(q):
            due = s.get("due") if isinstance(s.get("due"), str) else None
            try:
                due_in = (date.fromisoformat(due) - day).days if due else None
            except ValueError:
                due, due_in = None, None
            f["queue"].append({"name": str(edit_queue.shown_name(s) or ""), "due": due, "due_in": due_in})
    except (Exception, SystemExit):     # an unreadable queue.json ends edit_queue.load with SystemExit: the page still comes
        pass
    # 3 and the hello: the kits, the year's numbers, the recap (one read of the records for all of them)
    got = None
    try:
        import wrapped
        got = wrapped.gather()
        f["me"] = got.get("me") or ""
    except (Exception, SystemExit):  # noqa: BLE001
        got = None
    try:
        kits = [k for k in home_base.kits() if not k["archived"]]
        f["kits"] = len(kits)
        if kits:
            k = kits[0]
            favs = next((x["favs"] for x in (got or {}).get("kits", []) if x["folder"] == k["folder"]), [])
            f["newest"] = {"short": look.short_name(k["folder"]) or k["folder"], "photo": pics.one(k["folder"], favs[0]) if favs else None}
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    if got:
        try:
            import wrapped
            # the hello's lines about this year
            y = wrapped.data(year=str(day.year), got=got, day=day)
            last = max(y["shoots"], key=lambda s: s.get("date") or "", default=None)
            top = next((s for s in y["shoots"] if s["name"] == y["top"]), None) if y["top"] else None
            f["year"] = {"y": str(day.year), "reels": y["totals"]["reels"], "photos": y["totals"]["photos"],
                         "newest": last["short"] if last else "", "top": top["short"] if top else ""}
            # the monthly recap card and the Your year bar: whether each shows is wrapped.py's to say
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
                if yd["shoots"]:                 # hers: the bar needs shoots to show
                    f["year_bar"] = {"year": ans["year"]["year"], "url": ans["year"]["url"], "photos": fan[:3]}
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    # 4. Your grid (Dec 3, one set of dates: the posting calendar owns all dates): a post whose day went by and that
    # isn't marked posted ("Did you post <name>'s reel?"), else the next post coming up; and the six grid photos
    try:
        import ideas
        st = ideas.calendar_state()
        a = (st.get("ask") or [None])[0]
        if a:
            p = next((x for x in st["posts"] if x["id"] == a["id"]), {})
            f["posting"]["ask"] = {"id": a["id"], "who": p.get("who") or "", "kind": p.get("kindword") or "post",
                                   "date": a["when"], "thumb": a.get("thumb")}
        f["posting"]["away"] = st.get("away")         # ours (v39 fix): their posts' drive isn't plugged in
        nx = next((x for x in st["posts"] if x["id"] == st.get("next")), None)
        if nx:
            f["posting"]["next"] = {"title": nx["title"], "date": nx["date"], "stage": nx["stage"],
                                    "thumb": nx["thumb"] if not nx.get("film") and ".." not in str(nx["thumb"]).split("/") else None}
        f["grid"] = grid_now(st)
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    # 5. the hello (her section 3: it only lifts them up): her approved lines, kept for a visit (hello_lines.py)
    try:
        import hello_lines
        f["hello"] = hello_lines.pick()
    except (Exception, SystemExit):  # noqa: BLE001  (no hello is still a page: it says "Hello.")
        f["hello"] = None
    # 6. the photos: the hello's one wide photo (and the next ones), and the four tiles
    try:
        shoots = _shoots(got)
        first = (f.get("hello") or {}).get("kit")
        f["hello_photos"], f["tiles"] = photo_set(pics, shoots, first)
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    # 6b. a brand-new Assistant (Nicole's v30, section 6): no post kit yet, so the hello and the tiles show the
    # sample photos the plugin carries (samples.py), until the first post kit exists. Names only; they count in nothing.
    f["samples"] = None
    if not f["hello_photos"] and not any(f["tiles"]):
        try:
            import samples
            f["samples"] = samples.for_home()
        except (Exception, SystemExit):  # noqa: BLE001
            f["samples"] = None
    # 7. (Dec 3: the six grid photos are read with Your grid's box, in 4 above)
    if start:
        pics.start()
    return f


# ---------- the page's look: Nicole's v30 (her pages/home-new-look.html, screenshot 01), the HOME PAGE only ----------
#
# Her approved look (UPDATE-v30 section 1): one typeface, Helvetica (Neue Bold for headings, regular for the rest,
# letter spacing -1%), warm paper, black words, ONE accent (#D9603A, for "THE ASSISTANT" and the accent words), square
# corners, a thin black line under the top bar, few boxes, calm sizes; the photos bring the colour. Helvetica is the
# computer's own (a Mac has it; a PC gets Arial): nothing is downloaded. Every other page keeps look.py's look until
# Dustin and Nicole say; the colours and the type live in this one block so they can move into look.py in one step.
HOME_LOOK = look.SEARCH_MAG + r"""
:root{--accent:#D9603A;--cream:#EDEAE4;--paper:#F5F3EF;--tan:#DED8CD;--ink:#111;--ink-2:#6E6A64;--line:rgba(17,17,17,.14);
--placeholder:#D3CDC4;--late:#B3402A;--name-on-photo:#FFB08F;
--coral:#D9603A;--coral-2:#D9603A;--coral-l:#E2DED6;--sand-l:#E2DED6;
--sans:"Helvetica Neue",Helvetica,Arial,sans-serif;--ease:cubic-bezier(.2,.7,.2,1);--corner:2px}
"""
# (--name-on-photo is hers too: the accent lightened, so the name still reads on a dark photo.)

# Her layout, rule for rule where hers has one (home-new-look.html's own styles), on our markup. Every animation is
# under prefers-reduced-motion: no-preference, so with reduced motion nothing moves and the photo never changes.
CSS_EXTRA = home_base.CSS + HOME_LOOK + r"""
html,body{background:var(--cream)}
body{color:var(--ink);font:400 15px/1.5 var(--sans);letter-spacing:-.01em}
.wrap{max-width:1180px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 1rem}
.bar{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto auto;align-items:center;gap:1.4rem;min-height:52px;border-bottom:1px solid var(--ink)}
.brand{white-space:nowrap;min-width:0}
.brand b{font:700 13px/1 var(--sans);letter-spacing:-.01em;text-transform:uppercase;color:var(--accent)}
.brand small{display:inline;margin:0 0 0 .8em;font:400 12px/1 var(--sans);letter-spacing:-.01em;text-transform:none;color:var(--ink-2)}
.bar .when{margin:0;font:400 12px/1 var(--sans);color:var(--ink-2);text-align:right}
.bar .fold{display:inline-flex;align-items:baseline;gap:.8em;flex-direction:row-reverse}
.bar .lnk{font:400 12px/1 var(--sans);letter-spacing:-.01em;color:var(--ink);background:none;border:0;padding:4px 0;cursor:pointer;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.bar .fold .note{display:inline;margin:0;font-size:12px;line-height:1.3;color:var(--ink-2);max-width:min(320px,36vw);text-align:right;min-height:0}
.bar .fold .note:empty{display:none}
@media(max-width:560px){.bar{grid-template-columns:minmax(0,1fr) auto}.bar .when{display:none}
 .bar .fold .note{position:absolute;right:0;top:100%;max-width:80vw;background:var(--cream);padding:2px 0;z-index:4}}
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
.pq .n{display:block;margin:0;font:700 18px/1 var(--sans);letter-spacing:-.01em;text-transform:uppercase}   /* Dec 3: the same size as Back up a card and My editing queue (was 22px) */
.pq .dy{display:flex;gap:6px;margin-top:8px}
.pq .dy button{font:700 12px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:6px 10px;border:1.5px solid #16161A;background:#fff;color:#16161A;cursor:pointer}
.pq .dy button.yes{background:#16161A;color:#fff}
/* ---- Dec 3, round 3 (Nicole's approved mock-up help.html and howitworks.html): the ? and How it works, CSS as written ---- */
.hq{width:18px;height:18px;border-radius:50%;border:1.5px solid #9C968D;color:#9C968D;font:700 11px/15px "Helvetica Neue",Helvetica,Arial,sans-serif;text-align:center;box-sizing:border-box;z-index:5;cursor:pointer;background:none;padding:0}
.tip2{display:none;position:absolute;width:230px;background:#16161A;color:#fff;font:13px/1.4 "Helvetica Neue",Helvetica,Arial,sans-serif;text-align:left;padding:10px 12px;z-index:20;white-space:normal;font-weight:400}
.hq:hover .tip2,.hq:focus-visible .tip2{display:block}
.bar .fold .hq.top{order:0}.bar .fold #folder{order:1}.bar .fold .note{order:2}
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
.stack img{width:100%;aspect-ratio:1/1;object-fit:cover;display:block;background:var(--placeholder)}   /* v38: six, square, so the card stays the height of the two beside it */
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
/* "Create a reel: which shoot?" (her section 4): her dialog's styles, on our markup */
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
/* Captions: a reel or a carousel? (Nicole, Nov 22) two plain buttons in her look, after the shoot is picked */
.mkask[hidden]{display:none}
/* + A new shoot whose name is taken (Nicole, Nov 23): a name box and a button right under the line that says so */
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
@media (prefers-reduced-motion: no-preference){
.hello .bgs img{transition:opacity 1.6s ease}
.row .ar{transition:transform .3s var(--ease)}.row:hover .ar{transform:translateX(4px)}
}
"""

# The photos (Nicole's v30 sections 2 and 4): the hello is ONE wide photo, cropped in toward the faces' middle (1.22x)
# from the 1600 px copies (never the photos themselves), horizontal favorites first, a new one every few seconds; the
# four tiles each a photo from a different shoot with a face, faces centered. The hello's words are drawn by the
# server, as text (they are not this script's). A computer with no face finder (a PC): every photo centered.
HELLO_JS = r"""
const F = JSON.parse($('facts').textContent);
const STILL = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
const ZOOM = 1.22, EVERY = 6000;
// the four tiles (Nicole's v31, section 7): the faces' middle about 30% from the top, above the word, which sits in the
// middle; a photo whose faces can't be brought within TILE_SLACK of that (not enough photo above or below) gives way
// to the next photo with a face, and with none of those to a photo with no face (Nicole, Nov 23). The hello keeps its faces in the middle (its words sit at the bottom).
const TILE_AT = .3, TILE_SLACK = .1;
const clamp01 = v => Math.max(0, Math.min(1, v));
function window1(fs, vis){
  let best = null;
  fs.forEach(a => { const lo = clamp01(Math.min(1 - vis, a.c - vis / 2)), hi = lo + vis;
    const inn = fs.filter(f => f.a >= lo - .005 && f.b <= hi + .005), score = inn.reduce((t, f) => t + f.size, 0);
    if (!best || score > best.score) best = {score, inn}; });
  if (!best || !best.inn.length) return fs.reduce((t, f) => t + f.c, 0) / fs.length;      // no stretch holds a whole face: the middle of them
  return (Math.min(...best.inn.map(f => f.a)) + Math.max(...best.inn.map(f => f.b))) / 2;
}
// the faces' middle, cropped in: object-position puts them in the frame (at = how far down the frame: the middle for
// the hello, TILE_AT for a tile), the 1.22x zoom grows from their middle, so the zoom never moves them
function framing(x, bw, bh, at){
  at = at == null ? .5 : at;
  const f = x.f || {}, w = f.w || x.nw || 1000, h = f.h || x.nh || 1500, sc = Math.max(bw / w, bh / h), dw = w * sc, dh = h * sc, fc = f.faces || [];
  let cx = .5, cy = .5, px = .5, py = .5;        // no faces known (a PC, or none in the photo): the photo is centered
  if (fc.length) {
    cx = window1(fc.map(a => ({a: a[0], b: a[0] + a[2], c: a[0] + a[2] / 2, size: a[2] * a[3]})), bw / dw);
    cy = window1(fc.map(a => ({a: a[1] - a[3] * .4, b: a[1] + a[3] * 1.1, c: a[1] + a[3] / 2, size: a[2] * a[3]})), bh / dh);
    px = dw > bw + 1 ? clamp01((cx * dw - bw / 2) / (dw - bw)) : .5; py = dh > bh + 1 ? clamp01((cy * dh - at * bh) / (dh - bh)) : .5;
  }
  // where the faces' middle lands, as a share of the frame's height (the zoom grows from it, so it stays there)
  const lands = (cy * dh - py * (dh - bh)) / bh;
  return {fc, cx, cy, px, py, dw, dh, lands};
}
// a tile's photo whose faces can be brought to about TILE_AT (her section 7); a photo with no faces is never one
function tileFits(x, bw, bh){
  const r = framing(x, bw, bh, TILE_AT);
  return r.fc.length > 0 && Math.abs(r.lands - TILE_AT) <= TILE_SLACK;
}
// the order a tile tries its photos in (Nicole, Nov 23: "a photo with no face" before one whose face is behind the
// word): faces that fit above the word, then photos with no face, then the photos whose faces can't be brought up there
function tileOrder(cands, G, bw, bh){
  const xOf = c => ({f: G[c.n] || {}});
  const faced = cands.filter(c => G[c.n] && G[c.n].faces && G[c.n].faces.length);
  const fit = faced.filter(c => tileFits(xOf(c), bw, bh));
  return fit.concat(cands.filter(c => !faced.includes(c)), faced.filter(c => !fit.includes(c)));
}
function aim(img, x, bw, bh, at){
  if (x.hers) {       // a starter photo Nicole framed by hand (her v34, section 4): her object-position, her zoom, from that same point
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
// a brand-new Assistant's sample photos (samples.py): by file name only, from the plugin's own samples folder
const SAMPLES = F.samples || null;
const HERS = (SAMPLES && SAMPLES.framing) || {};        // {name: {x, y, z}}: the photos she framed herself
const sampleUrl = name => '/home-sample?name=' + encodeURIComponent(name);
let SFACES = null;
const sampleFaces = () => SFACES || (SFACES = live
  ? fetch('/home-sample-faces', {cache: 'no-store'}).then(r => r.json()).then(d => (d && d.faces) || {}).catch(() => ({}))
  : Promise.resolve({}));
const sampleShown = () => { const s = document.getElementById('sampleNote'); if (s) s.hidden = false; };
// the faces of a kit's photos, one ask per kit (faces.py looks at the 520 px copies; the boxes are fractions, so they
// hold for the 1600 px copy too); remembered for this page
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

/* the hello: one photo, a new one every few seconds (reduced motion: the first one stays) */
async function startHello(box){
  const P = SAMPLES ? (SAMPLES.hello || []).map(nm => ({kit: '', n: nm, u: sampleUrl(nm), f: {}, hers: HERS[nm] || null}))
    : (F.hello_photos || []).map(p => ({kit: p.kit, n: p.n, u: photoUrl(p.kit, p), f: {}}));
  box.dataset.photos = String(P.length);
  if (!P.length || !live) return;
  const bg = box.querySelector('.bgs'), A = bg.children[0], B = bg.children[1];
  const kits = [...new Set(P.map(x => x.kit))];
  const asks = SAMPLES ? (P.every(x => x.hers) ? [] : [sampleFaces().then(G => { P.forEach(x => { if (G[x.n]) x.f = G[x.n]; }); })])
    : kits.map(k => facesOf(k, P.filter(x => x.kit === k).map(x => x.n)).then(G => { P.filter(x => x.kit === k).forEach(x => { if (G[x.n]) x.f = G[x.n]; }); }));
  await soon(Promise.all(asks), 900);                       // a brand-new shoot's faces may take a moment: start anyway
  let i = 0, ok = false;
  for (; i < P.length && !ok; i++) ok = await put(A, P[i], box);
  if (!ok) { A.removeAttribute('src'); return; }
  A.classList.add('on'); box.classList.add('photo'); box.dataset.shown = String(i - 1);
  if (SAMPLES) sampleShown();
  Promise.all(asks).then(() => { const on = bg.querySelector('img.on'); const x = P.find(y => String(y.n) === on.dataset.n && y.kit === on.dataset.kit); if (x) aim(on, x, box.clientWidth, box.clientHeight); });
  let rsz = 0; addEventListener('resize', () => { clearTimeout(rsz); rsz = setTimeout(() => bg.querySelectorAll('img[src]').forEach(im => { const x = P.find(y => String(y.n) === im.dataset.n && y.kit === im.dataset.kit); if (x) aim(im, x, box.clientWidth, box.clientHeight); }), 250); });
  if (P.length < 2 || STILL) return;                        // reduced motion: the photo never changes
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

/* the four tiles: a photo from a different shoot each, the first one whose faces sit above the word (v31 section 7) */
async function startTiles(){
  const T = SAMPLES ? (SAMPLES.tiles || []).map(ns => ({kit: '', sample: true, cands: (ns || []).map(nm => ({n: nm}))})) : (F.tiles || []);
  const facesFor = t => t.sample ? (t.cands.every(c => HERS[c.n]) ? Promise.resolve({}) : sampleFaces()) : facesOf(t.kit, t.cands.map(c => c.n));
  const urlFor = (t, c) => t.sample ? sampleUrl(c.n) : photoUrl(t.kit, c);
  document.querySelectorAll('#tiles .tl').forEach(async (el, i) => {
    const t = T[i]; if (!t || !t.cands || !t.cands.length || !live) return;
    const im = el.querySelector('img');
    const G = await soon(facesFor(t), 2500) || {};
    // a tile whose first photo she framed herself shows that one, as she framed it (no faces guess)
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
// every card records what was pressed, so the chat knows (journey.json); then it goes where it goes
document.querySelectorAll('[data-item]').forEach(b => b.addEventListener('click', () => clicked(b.dataset.item)));
// Dec 3, round 3: the ? at the top opens How it works; Got it, ×-less: Got it, Escape or a click outside closes it
(function(){
  const q = $('howQ'), w = $('howWrap'); if (!q || !w) return;
  const close = () => { w.hidden = true; q.focus(); };
  // ours (v42): each kit photo in the cards is framed on its faces like the tiles (the faces' middle TILE_AT down the
  // square, no zoom); with no faces known it keeps the square's own 50% 22%. Done once the box is open (it has a size)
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
// Dec 3 (one set of dates): Your grid's "Did you post it?": Yes, posted marks it posted on the calendar (POST /ideas, the
// calendar's own press); Move it opens the calendar with that post's day picker. Neither opens the card's link.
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
$('s2').onclick = () => assistant('/queue-url', $('editingWords'), W.opening_queue);
$('folder').onclick = () => assistant('/open-home', $('folder'), W.opening);
if (!live) $('offline').hidden = false;
startHello($('hello'));
startTiles();
// a picture that can't be shown (its small copy is still being made) leaves no broken frame
document.querySelectorAll('.now img, .fan img, .stack img').forEach(im => { const gone = () => { im.remove(); }; if (im.complete && !im.naturalWidth) gone(); else im.addEventListener('error', gone); });
// the monthly recap: the x opens two choices; the choice is saved with their records first, then the card goes.
// "Show my monthly recap" in the footer brings it back.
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
// Three of the four tiles are shortcuts (Nicole's v30, section 4): a press asks which shoot, then goes straight to that
// shoot's page (the reel page, the carousel designer, the stories designer). The fourth, Post kits (her v34), is a
// plain link to the post kits screen. (The box can still ask for captions; no tile opens it that way since v34.) "+ A new shoot" picks a folder,
// the Assistant makes its post kit, and the page lands where the tile was going. Every word is drawn as text.
const MK = (function(){
  const box = $('mk'); if (!box) return null;
  const TITLE = {reel: 'mk_reel', carousel: 'mk_carousel', stories: 'mk_stories', captions: 'mk_captions'};
  let make = 'reel', from = null, list = null, following = false, asked = 0, asking = null;
  const RECENT = 6;             // v36 section 16: how many post kits "Your most recent post kits" shows (the six worked on last)
  window.MK_HOLD = false;
  // v36: whether the one box (/box.js, Lane L's) is on this page, asked the same way everywhere and at the moment it
  // matters: NewKitBox.open (version 12's name) or open_new_kit_box (the older one). One test, so the window can't
  // show the box's rows in one place and the older Just one video rows in another.
  const hasBox = () => document.body.dataset.box === '1' && !!((window.NewKitBox && window.NewKitBox.open) || window.open_new_kit_box);
  // v36 section 18: leaving the page from inside the window (a post kit row, a made post kit) first takes back the
  // window's own history entry, so Back from the next page lands on home with the window closed and the Back after
  // that leaves home: no dead press. The entry is dropped (history.back()), and the page is left once that is done.
  let leaving = null;
  function leave(url){
    if (!(history.state && history.state.mk)) { location.href = url; return; }
    leaving = url; history.back();
    setTimeout(() => { if (leaving) { const u = leaving; leaving = null; location.href = u; } }, 600);   // a browser that didn't answer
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
  // + A new shoot whose name is taken (Nicole, Nov 23): the line above says so, and this is the name box under it,
  // starting from the folder's name. null puts it away.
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
    if (d && d.state === 'taken') { b.disabled = false; $('mkNm').focus(); } else nameBox(null);     // nothing is waiting for a name anymore
  }
  // Captions: a reel or a carousel? (Nicole, Nov 22) asked once the shoot is picked; the answer picks the words
  // page's tab. target: {go, name} for a shoot, {vault: true, name} for My vault.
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
  // Just one video (Nicole's v33, section 1), in Create a reel only: which kind of video it is, then the computer's
  // own file window; the Assistant makes its single post (one_video.py) and the page lands on the page for it.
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
    oneOff(false); say(d && d.cancelled ? '' : ((d && d.words) || W.mk_didnt));     // a closed window changes nothing
  }
  function draw(){
    if (one) return;
    if (asking) return;
    const L = $('mkL'), kits = (list && list.kits) || [], q = ($('mkF').value || '').trim().toLowerCase();
    $('mkS').textContent = (list && !kits.length) ? W.mk_sub_none : W.mk_sub;
    // v36 section 16 (Nicole, Dec 1): the search is always there once there are post kits; the label names the six
    // worked on last and hides while a search is typed, which looks through every post kit. My vault (now Your
    // library, reached through Create a single post) and Single posts (its own page) are no longer rows here.
    $('mkLab').hidden = !kits.length || !!q; $('mkF').hidden = !kits.length;
    L.textContent = '';
    const hit = q ? kits.filter(k => String(k.name).toLowerCase().includes(q))
                  : kits.slice().sort((a, b) => (b.worked || 0) - (a.worked || 0) || String(b.date || '').localeCompare(String(a.date || ''))).slice(0, RECENT);
    hit.forEach(k => { const a = row('a', '', [k.thumb], k.name, [niceDay(k.date), photos(k.photos)].filter(Boolean).join(' · '));
      a.setAttribute('href', k.go[make]); a.dataset.kit = k.folder;
      a.addEventListener('click', e => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault();
        if (make === 'captions') ask({go: k.go, name: k.name}); else leave(k.go[make]); });
      L.append(a); });
    // the single posts (Just one video made them): in Create a reel only, under their own heading, each straight to its page
    const singles = ((make === 'reel' && list && list.singles) || []).filter(s => !q || String(s.name).toLowerCase().includes(q));
    if (!q && kits.length > RECENT) { const m = el('p', 'mkmore', fill(W.mk_more, {n: many(kits.length)})); m.id = 'mkMore'; L.append(m); }
    if (hasBox()) {
      // v36: Single posts is a page of its own and is not a row here (v35 had one row that went there)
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
    one = false; $('mkOneAsk').hidden = true; $('mkOne').hidden = make !== 'reel';      // Just one video: a reel only
    if (hasBox()) { boxLabels(); $('mkOne').hidden = make === 'captions'; }   // v35: a single post can be a carousel or stories too
    $('mkAsk').hidden = true; $('mkTop').hidden = false; $('mkL').hidden = false;
    $('mkF').value = ''; if (!following) { say(''); nameBox(null); }
    $('mkNew').disabled = following;
    draw(); box.hidden = false; window.MK_HOLD = true; box.querySelector('.mkbox').focus();
    // v36 section 18 (Nicole, Dec 1): Back works. The window has ONE history entry of its own ({mk: 1}), so the
    // mouse's or the browser's Back closes it; an entry the box left ({box}) is taken over rather than stacked.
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
  // × (and Escape, a click outside) also drops the window's history entry, so no dead Back press is left behind
  function close(){
    if (box.hidden) return;
    closeQuiet();
    if (history.state && history.state.mk) { skipPop = true; history.back(); }
  }
  addEventListener('popstate', e => {
    if (leaving) { const u = leaving; leaving = null; skipPop = false; closeQuiet(); location.href = u; return; }   // the entry is gone: now leave
    if (skipPop) { skipPop = false; return; }
    const st = e.state || {};
    if (!box.hidden && !st.mk) {                // Back while the window is open
      if (one) { oneBack(); history.pushState({mk: 1}, ''); return; }       // a step inside it: back to the list first
      if (asking) { asking = null; $('mkAsk').hidden = true; $('mkTop').hidden = false; $('mkL').hidden = false; draw(); history.pushState({mk: 1}, ''); return; }
      closeQuiet(); return;
    }
    if (box.hidden && st.mk && !window.MK_HOLD) { skipPop = true; history.back(); }   // an entry left by a window that is gone
  });
  // Coming back to home on the window's own entry with the window closed (the page was left some way that didn't
  // drop it, or it was loaded again): the entry goes, so the next Back leaves home. Held back while the box is up.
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
    b.disabled = false; say(d && d.cancelled ? '' : ((d && d.words) || W.mk_didnt));     // a closed window changes nothing
  }
  // Nicole's v35: + A new shoot, and the single post, open the one box that adds photos like Lightroom (/box.js).
  // The page stays as it is while that box is up (MK_HOLD), as it does for this one.
  // v36 section 18: the box is opened with onBack, so its "← Back" (and the mouse's Back) brings this window back
  // where it was; this window's own history entry stays for the box to take over (closeQuiet, not close).
  // v36 section 13, third round: from Create a reel the box offers only the four reel kinds (only: 'reel'); from
  // Create a carousel / your stories only that one (kind). The box (new_kit_box_js) reads both.
  function boxFor(mode){
    const mk = make, back = from; closeQuiet(); window.MK_HOLD = true;
    // × on the box (onClose) with this window still closed: its history entry goes too, so no dead Back press is
    // left (a moment later, so a box that calls onClose and then onBack gets the window back instead)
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
  document.querySelectorAll('#tiles .tl[data-make]').forEach(t => t.addEventListener('click', e => {     // (Post kits has no data-make: its press is its link)
    if (!live || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;     // a saved copy, or a new tab: the plain link
    e.preventDefault(); open(t.dataset.make, t); }));
  return {open, close};
})();
// Reload when anything changes (a card goes in, a backup lands, a queue moves).
const STAMP = document.body.dataset.stamp;
if (live) setInterval(async () => { if (window.MK_HOLD || window.BK_HOLD || window.AY_HOLD) return; try { const r = await fetch('/home-state', {cache: 'no-store'}); const t = (await r.text()).trim(); if (t && STAMP && t !== STAMP) location.reload(); } catch (e) {} }, 4000);
"""


def _in_address(t):
    """A kit folder's name (or a picture named after it) as part of a page address: the three characters that
    would cut the address short or change it ("#", "?" and "%") written the way addresses write them, and
    nothing else, so every other name is exactly as before. A kit named "Smith #2" lost its pictures and its
    Open the post kit button before Nov 6 (both computers): the address stopped at the "#"."""
    return str(t).replace("%", "%25").replace("#", "%23").replace("?", "%3F")


def nice_day(iso):
    """ "Nov 13, 2026", as the screens write a day."""
    try:
        d = date.fromisoformat(str(iso)[:10])
        return d.strftime("%b ") + str(d.day) + d.strftime(", %Y")
    except ValueError:
        return ""


def _now(dot, big, small=None, late=False, img=None):
    """One step's box: a dot or a small picture, a line, and a quieter line under it. Words are escaped here."""
    e = html.escape
    lead = f"<img src='{e(img, quote=True)}' alt=''>" if img else f"<i class='dot{(' ' + dot) if dot else ''}'></i>"
    cls = " class='late'" if late else ""
    sm = f"<small{cls}>{e(small)}</small>" if small else ""
    return f"{lead}<span>{e(big)}{sm}</span>"


def _photograph(kit_name, n, rows_of):
    """Dec 4 (How it works): whether photo n of this kit looks like a photograph: a JPEG, HEIC or the like (never a
    PNG) whose sides are between 1:2 and 2:1 (a camera's 2:3, 3:4, 4:5 or 9:16; a phone screenshot is about 1:2.2,
    a website banner wider than 2:1). A photo that can't be looked up is passed over."""
    try:
        import arrange
        if kit_name not in rows_of:          # this page's own look-up: each kit's list read once per page
            kit = arrange.kit_by_name(kit_name)
            rows_of[kit_name] = {r["n"]: r for r in arrange.sheet_rows(kit)} if kit else {}
        r = rows_of[kit_name].get(int(n))
        if not r or str(r.get("file") or "").lower().endswith(".png"):
            return False
        w, h = float(r.get("w") or 0), float(r.get("h") or 0)
        return w > 0 and h > 0 and 0.5 <= w / h <= 2.0
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def _her_framing(sm, name):
    """ours (v42): a starter photo Nicole framed by hand (samples.json "framing", {x, y} in percent) keeps her point in
    How it works' square too; the middle of a wide photo cut her model off at the edge. Her zoom is the tile's, left out.
    Anything that isn't two numbers from 0 to 100 is passed over (the square's own 50% 22% stays)."""
    try:
        fr = ((sm or {}).get("framing") or {}).get(str(name)) or {}
        x, y = float(fr["x"]), float(fr["y"])
        if 0 <= x <= 100 and 0 <= y <= 100:
            return f" style='object-position:{x:g}% {y:g}%' data-hers='1'"
    except (KeyError, TypeError, ValueError):
        pass
    return ""


def how_box(f):
    """Dec 3, round 3 (Nicole's approved mock-up howitworks.html): "How it works", the pop-up the ? at the top opens.
    Four white cards, each with one square photo from their own home photos (the tiles' photos; before a first shoot,
    Nicole's starter photos, framed where she set them; since v42 the fourth is one photo too, not a 3x2 grid); the box about the pages and the chat
    box with its three steps; Got it, and "Watch the lessons in your course →" only when brand.COURSE_URL is set.
    Hidden until the ? is pressed (there is no first-time welcome). Never names Claude or a client."""
    import brand
    e = html.escape
    pics, rows_of = [], {}
    # Dec 4: the cards show real shoot photographs only: a picture that is the wrong shape for one (a phone
    # screenshot, about 1:2.2, or a wide banner) or a PNG is passed over for the tile's next photo
    for t in f.get("tiles") or []:
        c = next((x for x in ((t or {}).get("cands") or []) if t.get("kit") and _photograph(t["kit"], x.get("n"), rows_of)), None)
        if c:
            # ours (v42): the kit and number ride along, so the page can frame the photo on its faces as the tiles do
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
    # v42 (Nicole, Dec 15: step 4's "4 verticals... looks like shit", and the photos weren't centered): one photo a
    # step, the fourth tile's (or the feed's first), square and set a little high so faces aren't cut off
    four = img(3) if len(pics) > 3 else (f"<img class='wi' src='{e(grid[0], quote=True)}' alt=''>" if grid else img(3))
    cards = "".join(f"<li>{pic}<span class='wn'>{n}</span><b>{e(W(f'how_{n}'))}</b><p>{e(W(f'how_{n}p'))}</p></li>"
                    for n, pic in ((1, img(0)), (2, img(1)), (3, img(2)), (4, four)))
    line = W("how_line")      # her fill-in, "your shoot", lightly highlighted (markup of ours, no words of theirs)
    url = brand.COURSE_URL if isinstance(getattr(brand, "COURSE_URL", ""), str) and brand.COURSE_URL.startswith("https://") else ""
    course = f"<a class='skip' href='{e(url, quote=True)}' target='_blank' rel='noopener'>{e(W('how_course'))}</a>" if url else ""
    return ("<div class='wwrap' id='howWrap' hidden><div class='wbox' role='dialog' aria-modal='true' aria-labelledby='howH'>"
            f"<h2 id='howH'>{W('how_h')}</h2><p class='wsub'>{e(W('how_sub'))}</p><ol class='wc'>{cards}</ol>"
            f"<div class='wchat'><p>{W('how_home')}</p><p>{W('how_chat')}</p><p>{e(W('how_think'))}</p>"
            f"<div class='wsteps'><span class='wv'><span class='wcopy'><code>{line}</code><i>{e(W('how_copy'))}</i></span></span><span class='war'>→</span>"
            f"<span class='wv'><span class='wbub'>{line}</span></span><span class='war'>→</span>"
            f"<span class='wv'><span class='wdone'>{e(W('how_done'))}</span></span>"
            f"<small>{e(W('how_s1'))}</small><span></span><small>{e(W('how_s2'))}</small><span></span><small>{e(W('how_s3'))}</small></div></div>"
            f"<div class='wfoot'><button class='go' type='button' id='howGot'>{e(W('how_got'))}</button>{course}</div></div></div>")


def now_boxes(f):
    """What is going on right now, for each of the four cards (hers), in the order backup, editing queue, posts,
    posting queue (the ids n1 to n4, kept from v28 whatever order the page draws them in)."""
    boxes = []
    # 1. a card that is in; otherwise the last backup; otherwise nothing yet
    b = f.get("backup")
    if f.get("card"):
        boxes.append(_now("coral", W("n1_card"), W("n1_card_small").format(name=f["card"]["name"], files=f"{f['card']['files']:,}")))
    elif b:
        try:
            import clips
            count = clips.words(b["photos"], b.get("clips") or 0)
        except Exception:  # noqa: BLE001
            count = f"{b['photos']:,} photos"
        small, dot = {"safe": (W("n1_last_small").format(count=count), "green"), "sample": (W("n1_last_sample"), "yellow"),
                      "look": (b.get("words") or W("n1_last_look"), "red")}.get(b["state"], (W("n1_last_plain").format(count=count), ""))
        boxes.append(_now(dot, W("n1_last").format(day=short_day(b["when"])).strip(), small, late=b["state"] == "look"))
    else:
        boxes.append(_now("", W("n1_none"), W("n1_none_small")))
    # 2. how many are waiting, and the next one due (red when late)
    q = f.get("queue") or []
    if q:
        d = next((x for x in q if x.get("due")), None)
        late = bool(d) and d["due_in"] is not None and d["due_in"] < 0
        small = W("n2_due").format(name=d["name"], day=short_day(d["due"])) if d else q[0]["name"]
        boxes.append(_now("red" if late else "yellow", W("n2_one") if len(q) == 1 else W("n2_many").format(n=len(q)), small, late=late))
    else:
        boxes.append(_now("green", W("n2_none"), W("n2_none_small")))
    # 3. (gone in v30: the "Newest: ..." box beside See all my post kits. Nicole: "no one cares about the newest.")
    boxes.append("")
    # 4. Your grid (Dec 3, her approved mock-up): "Did you post Aurora's reel?" / "It was set for Dec 2." with Yes,
    # posted and Move it under it; otherwise the next post coming up; otherwise nothing on the calendar yet
    P = f.get("posting") or {}
    a, nx = P.get("ask"), P.get("next")
    a = None     # round 35 (Nicole, Dec 7): "Did you post...?" lives only on Your grid now; home shows Next up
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
    """v38: the Your posting calendar bar on home, in the monthly recap bar's look (Nicole chose it, Dec 2, after
    seeing a week strip, an up-next bar, date tiles, a card, a one-line bar and a photo band: "just keep the recap bar").
    Up to three photos of what goes out next, then "Your posting calendar" and chips: how many are coming up in the next
    two weeks (not posted), how many are ready, and the next one with its day. The whole bar opens Your posting calendar,
    its own page (/calendar). Reads only (ideas.calendar_state). Empty string when the calendar can't be read; "Nothing planned
    yet" when it's empty, so they can still find it."""
    e = html.escape
    try:
        import ideas
        st = ideas.calendar_state()
    except (Exception, SystemExit):  # noqa: BLE001  (a bar is a nicety, never a stop)
        return ""
    t0 = _today()
    soon = []
    for x in st.get("posts") or []:
        try:
            d = (date.fromisoformat(x["date"]) - t0).days
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= d <= 13 and x.get("stage") != "posted":
            soon.append((d, x))
    soon.sort(key=lambda z: (z[0], z[1].get("id", "")))
    pics = [x["thumb"] for _d, x in soon if isinstance(x.get("thumb"), str) and x["thumb"].startswith("/") and ".." not in x["thumb"].split("/")][:3]     # ours (v39 fix), as grid_now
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
    else:
        chips = "<span>Nothing planned yet</span>"
    return (f"<div class='rc pcal' id='pcal'><a class='all' href='/calendar' aria-label='Open your posting calendar'></a>"
            + (f"<div class='fan'>{fan}</div>" if fan else "")
            + f"<div><b>Your posting <em>calendar</em></b><div class='chips'>{chips}</div></div>"
            f"<span class='playbtn' aria-hidden='true'>Open</span></div>")


def _fan(photos):
    return "".join(f"<img src='{html.escape(photo_src(p), quote=True)}' alt=''>" for p in photos[:3])


def _parts(parts):
    """The hello's words (hello_lines' [{"text", "name"}]) as markup: every word escaped, the name in <em>."""
    out = []
    for p in parts or []:
        if not isinstance(p, dict):
            continue
        t = html.escape(str(p.get("text") or ""))
        out.append(f"<em>{t}</em>" if p.get("name") else t)
    return "".join(out)


# The four tiles (her section 4): which kind each one makes. A press opens "Create a reel: which shoot?" (make_box and
# the page's script); the post kits screen stays the plain link (a saved copy of the page, a new tab).
# Since her v34 (Nov 30) the fourth is Post kits: no "which shoot?", it opens the post kits screen itself (where the
# See all my post kits button went), so it carries no data-make and its press is a plain link.
TILES = (("", "t_kits"), ("reel", "t_reel"), ("carousel", "t_carousel"), ("stories", "t_stories"))   # v36 section 16: Post kits first
# What a press on Post kits is kept as. Ours to confirm: "posts", as the button it replaces was (so the chat may
# still treat it as "someone looking at their post kits"); "tile" would keep the chat quiet about it, as the other
# three tiles are.
TILE_KITS_ITEM = "posts"


# Nicole's v35, sections 2 and 3: "+ A new shoot" opens the one box that adds photos like Lightroom, and "Just one
# video" is a single post made in the same box (new_kit_box.py, single_posts.py). One switch: False puts back
# version 11's folder window and "Just one video". STUDIO_HOME_BOX_FOR_TESTS=v34 (only a test sets it) does the same
# for one page server, so the older routes (/make-new, /make-single: still the chat's and still served) keep their
# own checks.
BOX_V35 = True


def box_v35():
    return BOX_V35 and os.environ.get("STUDIO_HOME_BOX_FOR_TESTS") != "v34"


def make_box():
    """"Create a reel: which shoot?" (her section 4), drawn hidden: the page's script fills its title, its list (from
    /make-list) and its lines, all as text. + A new shoot is always there; Your shoots and the search box only when
    there are shoots (the search from 7)."""
    e = html.escape
    return (f"<div class='mk' id='mk' hidden><div class='mkbox' role='dialog' aria-modal='true' aria-labelledby='mkT' tabindex='-1'>"
            f"<div class='mkh'><h3 id='mkT'></h3><button type='button' id='mkX' aria-label='{e(W('mk_close'), quote=True)}'>&times;</button></div>"
            f"<p id='mkS'>{e(W('mk_sub'))}</p>"
            f"<div class='mklist' id='mkTop'><button type='button' class='mkr new' id='mkNew'><span class='im' aria-hidden='true'>+</span>"
            f"<span><b>{e(W('mk_new'))}</b><small>{e(W('mk_new_small'))}</small></span><span class='ar' aria-hidden='true'>&rarr;</span></button>"
            # Just one video (her v33, section 1): in Create a reel only (the script shows it there); then which kind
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
    """The home page. query: the address's own (?wrapped=1 shows the Your year bar any time, for testing: hers).
    start: have the small copies the page wants made when some are missing (the page server passes True)."""
    try:
        force_year = "1" in (parse_qs(query or "").get("wrapped") or [])
    except ValueError:
        force_year = False
    f = facts(force_year=force_year, start=start)
    e = html.escape
    boxes = now_boxes(f)
    try:        # a backup started from this page: how it is going, on the card (None: the card as it always was)
        bk_box = backup_popup.card_box()
    except (Exception, SystemExit):  # noqa: BLE001
        bk_box = None
    live_card = " live" if (f.get("card") and not bk_box) else ""
    # the hello (her section 3): a greeting and one line, made only from her approved lines, drawn here as text
    h = f.get("hello") or {}
    greet = _parts(h.get("greeting_parts")) if h.get("greeting_parts") else e(h.get("greeting") or W("hello_plain"))
    line = _parts(h.get("line_parts")) if h.get("line_parts") else e(h.get("line") or "")
    # (the first hello, her v34: her two lines, "Hi! I'm your Assistant." as the heading and the line under it, are
    # the greeting and the line of an "only" hello, drawn like any other; data-only marks it)
    hello = (f"<section class='hello' id='hello' data-group='{e(str(h.get('group') or ''), quote=True)}'{' data-only=1' if h.get('only') else ''}>"
             f"<div class='bgs' aria-hidden='true'><img alt=''><img alt=''></div>"
             f"<div class='tx'><h2 id='hi'>{greet}</h2>{f'<p>{line}</p>' if line else ''}</div>"
             + (f"<p class='samplenote' id='sampleNote' hidden>{e(f['samples']['note'])}</p>" if f.get("samples") else "")
             + "</section>")
    # Turn your shoots into posts and the four tiles (her v34: no Captions, Post kits fourth, no button under them)
    tiles = "".join(
        (f"<a class='tl' href='/make-posts' data-make='{make}' data-item='tile' aria-label='{e(W('t_aria').format(word=W(key)), quote=True)}'>"
         if make else
         f"<a class='tl' id='kitsTile' href='/make-posts' data-go='kits' data-item='{TILE_KITS_ITEM}' aria-label='{e(W('t_kits_aria').format(word=W(key)), quote=True)}'>")
        + f"<img alt=''><b>{e(W(key))}</b></a>" for make, key in TILES)
    big = (f"<section id='s3'><h1 class='big'>{W('s3_n')}</h1><p class='sub'>{e(W('s3_p'))}</p>"
           f"<div class='tiles' id='tiles'>{tiles}</div></section>")
    # v38 (Nicole, Dec 2): the way the work goes, left to right: Back up a card and My editing queue stacked on the
    # left, My posting queue (with the last six posts of their grid) on the right. "Back up a card, edit, and then
    # post." (Before v38 the posting queue was on the left.)
    grid = f.get("grid") or []
    stack = ("<div class='stack' id='stack'>" + "".join(f"<img src='{e(u, quote=True)}' alt=''>" for u in grid[:6])
             + f"<small>{e(W('s4_grid'))}</small></div>") if grid else ""
    posting = (f"<a class='pq{'' if grid else ' nogrid'}' id='s4' data-item='posting' href='/calendar?view=grid'>"   # Dec 3: Your grid
               f"<div><h2 class='n'>{W('s4_n')}</h2><p>{e(W('s4_p'))}</p><div class='now' id='n4'>{boxes[3]}</div>"
               f"<span class='lnk2'>{e(W('s4_go'))}</span></div>{stack}</a>")
    also = (f"<div class='also'>"
            # Back up a card opens its box on this page (Nicole's v31; backup_popup.py); See all my backups is the
            # link to the list. A backup that is running, has just finished or has stopped shows in the card's box.
            f"<div class='row{live_card}' id='s1' data-item='backup' role='button' tabindex='0' aria-haspopup='dialog'>"
            f"<div><span class='n'>{W('s1_n')}</span><p>{e(W('s1_p'))}</p>"
            f"<a class='seeall' id='seeAll' href='/backups'>{e(backup_popup.W('see_all'))}</a></div>"
            f"<div class='now' id='n1'{' data-bk=1' if bk_box else ''}>{bk_box or boxes[0]}</div><span class='ar' aria-hidden='true'>&rarr;</span></div>"
            f"<button class='row' id='s2' data-item='queue' type='button'><div><span class='n'>{W('s2_n')}</span><p>{e(W('s2_p'))}</p></div>"
            f"<div class='now' id='n2'>{boxes[1]}</div><span class='ar' aria-hidden='true'>&rarr;</span><span id='editingWords' hidden></span></button>"
            f"</div>")
    low = f"<div class='low'>{also}{posting}</div>"   # v38: back up, edit, then post
    # v38 (Nicole, Dec 2): Your posting calendar, a bar like the monthly recap's ("just something simple like that...
    # somewhere where they're gonna go at different times"): the next posts' photos, how many are coming up and ready,
    # the next one, and the whole bar opens Your posting calendar.
    pcal = _calendar_bar()
    # the monthly recap card (drawn hidden when they hid it, so Show my monthly recap brings it back at once)
    recap = ""
    foot = ""
    r = None    # v38 (Nicole, Dec 2): the monthly recap is off home ("I don't want to see that and have it interfere"); it moves
                # to the posting calendar once it's redesigned. Was: r = f.get("recap")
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
    # what the page's script draws from: kit folder NAMES and photo numbers only (never a path, never markup)
    sm = f.get("samples") or None
    data = {"hello_photos": f.get("hello_photos") or [], "tiles": f.get("tiles") or [],
            "samples": {"hello": sm["hello"], "tiles": sm["tiles"], "framing": sm.get("framing") or {}} if sm else None}
    words = dict(home_base.WORDS)
    words.update(home_base.OUR_WORDS)
    words.update({"rc_didnt": W("rc_didnt")})
    words.update({k: W(k) for k in list(WORDS) + list(OUR_WORDS) if k.startswith("mk_")})
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title())}</title><style>{look.head_css()}{CSS_EXTRA}{backup_popup.CSS}{about_you.HOME_CSS}</style></head><body class='home30' data-stamp='{e(fingerprint())}' data-box='{1 if box_v35() else 0}'>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}"
            f"<span class='when' id='when'>{e(f['today'])}</span>"
            f"<span class='fold'><button class='lnk' id='folder' data-item='folder' type='button'>{e(W('folder').format(short=brand.short()))}</button><span class='note' role='status'></span>"
            # Dec 3, round 3: a tiny ? to the right of Open my Assistant folder opens How it works (hover: its label)
            f"<button type='button' class='hq top' id='howQ' aria-label='{e(W('how_q'), quote=True)}' aria-haspopup='dialog'>?<span class='tip2' aria-hidden='true'>{e(W('how_q'))}</span></button></span></div>"
            f"<p class='offline' id='offline' hidden>{e(W('offline'))}</p>"
            + (f"<p class='offline' id='cantRead' role='status'>{e(f['settings'])}</p>" if f.get("settings") else "") +
            f"{hello}{big}{low}"
            f"{backup_popup.panel_html()}{pcal}{about_you.home_card()}{recap}{year}<p class='foot'>{foot}</p>{make_box()}{backup_popup.box_html()}{how_box(f)}{about_you.home_popup()}"
            f"</div><script type='application/json' id='facts'>{_json_for_script(data)}</script>"
            + ("<script src='/box.js'></script>" if box_v35() else "") +
            f"<script>const W = {_json_for_script(words)};{home_base.JS_SHARED}{HELLO_JS}{SCRIPT}{backup_popup.script()}</script></body></html>")


# ---------- the routes of the home page's own (the posting server hands them over) ----------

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
    """POST /home-recap {"hide": "month" | "all" | "show", "month": "YYYY-MM"}: the recap card's two choices and
    the footer's Show my monthly recap. Only from this server's own page (the pickers' guard: Host, Origin, type,
    length), every field checked. Answers {"ok": true, "hide": what is kept now} or {"ok": false, "problem": words}."""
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
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"home: POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _answer(handler, {"ok": False, "problem": W("rc_didnt")}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def write_page():
    HOME.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page_html(), encoding="utf-8")
    return PAGE


def url():
    """The live home page: on the posting server, started if it isn't running."""
    f = HOME / "posting-url.txt"
    def alive(u):
        try:
            # Never through a proxy (this_computer.open_local): a proxy can't see this computer's own pages, so the
            # check would fail and a second page server be started on the next address. With no proxy set (every
            # Mac and PC at home) this is exactly what it was.
            this_computer.open_local(u, timeout=1).read(1)
            return True
        except Exception:  # noqa: BLE001
            return False
    if f.exists():
        base = f.read_text(encoding="utf-8").strip().rsplit("/", 1)[0]
        if alive(base + "/home"):
            return base + "/home"
    HOME.mkdir(parents=True, exist_ok=True)
    import fresh
    try:  # its log is ~/.studio/logs/posting.log (fresh.server_log); the address comes from posting-url.txt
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
    fresh.announce()                       # this folder is where the Assistant's code is now (see fresh.py)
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
        # an order they arranged on a picker page and pressed the final button on: one line each, after the
        # list ("ARRANGED: <kit folder> | reel | 12 photos"). parts/arrange.md says what to do with one.
        try:
            import arrange
            for w in arrange.waiting():
                say(arrange.waiting_line(w))
        except Exception:  # noqa: BLE001  (no such file, or anything else: pending must still answer)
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
