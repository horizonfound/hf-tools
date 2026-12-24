#!/usr/bin/env python3
"""My editing queue, in Dustin's version 10 look (back since Nicole's v36, Dec 1,
section 15). On top the client shoots still to edit and deliver, one card each
with its fanned photos, its due tag, Set a due date, Take out of my queue and
Rename (the name shown here only; the folder keeps its name), soonest due
always on top; then Find a shoot; "Uploaded shoots" (every backed-up shoot that
is not in the queue), then Delivered and Archived (two sections that open and
close). Her v35 to-do list is kept whole as page_html_v35 (at /queue-v35.html,
for a test; nothing links to it). "show my queue" and "show the archive" both
open the one page.

It is the bridge between the backup and the reel: a backup's shoots are added
when the photographer says so (some shoots are just for them), "I'm done with
the beach shoot" takes one off and starts the next step, and a heads-up comes
three days before anything is due.

Kept in ~/.studio/queue.json with a few thumbnails per shoot copied to
~/.studio/queue-thumbs/, so the page works even when the drive is unplugged.
Nothing here ever touches a photo.

    python3 edit_queue.py add --night "<the night's folder or records>" --shoot s1 --due 2w
    python3 edit_queue.py add-manual --name "Garcia family" [--due 2026-11-07] [--shot 2026-10-18]
    python3 edit_queue.py add-list --file names.txt      a whole list, in their order, no dates needed
    python3 edit_queue.py add-list --names "Cassandra, Toni, Sarah"   (a name can carry a date: "Toni: 2026-11-07")
    python3 edit_queue.py list                      what's waiting, soonest due first
    python3 edit_queue.py done "beach"              mark as delivered (a word from the name is enough)
    python3 edit_queue.py undo "beach"              back in the queue
    python3 edit_queue.py unqueue "beach"           take it out of the queue: back in Uploaded shoots, no date
    python3 edit_queue.py undue "beach"             remove its due date (the date before is kept in the record)
    python3 edit_queue.py rename "beach" --to "The Garcias"   the name the queue shows (the folder keeps its name)
    python3 edit_queue.py posts "beach" [--json]    Make posts from this shoot: finds its edited photos, makes its
                                                    post kit (photos left where they are) or says why not
    python3 edit_queue.py store "beach"             archive a delivered shoot (nothing is deleted)
    python3 edit_queue.py unstore "beach"           bring an archived shoot back to Delivered
    python3 edit_queue.py where "beach"             which shoot that is and where it is (changes nothing)
    python3 edit_queue.py due "beach" 1w            a new due date (1w 2w 3w, this-week, or 2026-11-07)
    python3 edit_queue.py move "beach" --to 1       put it first among shoots due the same day
    python3 edit_queue.py options                   the due choices, their most-picked first
    python3 edit_queue.py reminders [--mark]        due in 3 days or late (--mark: for the daily check)
    python3 edit_queue.py page                      write ~/.studio/queue.html
    python3 edit_queue.py setup --on|--off          keep a queue or not (asked once)
    python3 edit_queue.py status                    on, off, or never asked
    python3 edit_queue.py offers [--mark]           shoots ticked off on the page that still need "want a reel?"
    python3 edit_queue.py register --night "<night>"  put every shoot of a night in the archive (night.py does this)
    python3 edit_queue.py scan                      find every night the Studio has done and register it (once, to backfill)
    python3 edit_queue.py scan --place "<folder>"   the same, and the backups put away in that place too
    python3 edit_queue.py follow-settle --from "<day folder>" --to "<records>"   a backup was put away (settle.py
                                                    runs this): its shoots here, and a post kit made from it, follow
    python3 edit_queue.py open "beach"              open that shoot's folder in Finder (File Explorer on a PC)
    python3 edit_queue.py serve                     the page, live: check off, drag, change dates, open folders

A shoot's status is "waiting" (in the queue), "finished" (delivered: ticked off
the queue) or "archived" (an uploaded shoot: backed up, not in the queue; the
word in the record is older than the page's). A delivered shoot the photographer
archived also carries "stored": true and "stored_at" (Nicole, v26): the page's
Archived section. So, on the page: the queue = waiting; Uploaded shoots =
"archived" (the page's "Uploaded shoots" until v35); Delivered = "finished"
without "stored"; Archived = "finished" with "stored". Nothing is ever deleted
from the list. "Remove the due date" (v35) keeps the date it took off as
"due_before" (and when, "due_removed_at"), so nothing they set is lost.
"""
import argparse
import errno
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import quote, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand  # noqa: E402
import fresh  # noqa: E402  (read at startup: which code this process loaded; see fresh.py)
import look  # noqa: E402  (the font, the colours and the rules every page shares)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import clips  # noqa: E402  (which files are video, and how to say a count)
import record_file  # noqa: E402  (a record read, changed and saved as one step, under a lock)
from where import place_key, same_place  # noqa: E402  (two recorded paths, the same folder? case-blind on a PC)
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
QFILE = HOME / "queue.json"
QLOCK = HOME / "queue.lock"      # held only while the list is read, changed and saved (update); never written
THUMBS = HOME / "queue-thumbs"
PAGE = HOME / "queue.html"
HEADS_UP_DAYS = 3
DUE_CHOICES = {"1w": ("1 week", 7), "2w": ("2 weeks", 14), "3w": ("3 weeks", 21)}
_POSTING_LOCK = threading.Lock() # one look for (or start of) the Assistant's own page server at a time
POST_CAP = 65536                 # a press on the queue page is a few hundred bytes (as the posting page's)
_QUEUE_LOCK = threading.Lock()   # the page server answers two presses at once: one reads, changes and saves at a time
_PAGE_LOCK = threading.Lock()    # ...and one writes queue.html at a time (outside the list's lock)
PRESS_WAIT = 10.0                # seconds a press or a chat command waits its turn for the list
REGISTER_WAIT = 60.0             # ...and the backup's last step (register), which must not give up early
BUSY_EXIT = 3                    # a command that could not get its turn ends with this, so a caller can tell
                                 # "busy just now, do it later" from a failure
# Ours, drafts, said in the chat only (never sent to the page, so the page's own table of words is as it was)
OUR_CHAT_WORDS = {
    "busy": "The editing queue is busy right now, so nothing was changed. Try again in a moment.",
    # follow-settle (T49): rows an older backup left behind under a day-folder name that has been used again
    "not_its": " {n} from another backup with the same day name {was} left as {it} {was}.",
}
_POSTS_LOCK = threading.Lock()   # Make posts from this shoot: one look for edited photos at a time
POSTS_MIN_MATCH = 3              # edited photos that must match the shoot before a folder is taken as its exports
                                 # with nobody asked (a shoot of fewer photos needs them all); theirs to confirm
POSTS_LIMIT = 180                # seconds the look for edited photos may take before the page is told it took too long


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


# ---------- the list ----------

def load():
    if QFILE.exists():
        try:
            q = json.loads(QFILE.read_text(encoding="utf-8"))
            q.setdefault("shoots", [])
            q.setdefault("picks", {})
            q.setdefault("manual_order", False)
            return q
        except ValueError:
            sys.exit(f"STOP: {QFILE} could not be read. Nothing changed.")
        except PermissionError as e:    # it would not open: "not now" (exit 3 from a command), as update() already says,
            raise Busy(str(e)) from None      # so a backup's last step is done later and never called a failure
    return {"shoots": [], "picks": {}, "manual_order": False}


def save(q):
    HOME.mkdir(parents=True, exist_ok=True)
    # A scratch name of this program's and this thread's own (as posting_queue.write_whole): the page server
    # answers two presses at once, and with one shared name ("queue.json.tmp", before Nov 6) one press could take
    # the other's file away mid-save and go unanswered. The bytes saved are the same as ever.
    tmp = QFILE.with_name(f"{QFILE.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, QFILE)  # never a half-written list (on a PC, waits a moment if a page is reading it)
    except BaseException:
        try:
            tmp.unlink()                   # only the scratch copy just written here, never the list itself
        except OSError:
            pass
        raise


class Busy(OSError):
    """The editing queue's list could not be had for this change: another program of the Assistant's kept its
    lock for longer than the wait, or the file would not open. Nothing was read into a save and nothing was
    saved. An OSError, so the page answers it as it answers any save that did not happen."""
    words = OUR_CHAT_WORDS["busy"]

    def __init__(self, why=""):
        super().__init__(self.words + (f" ({why})" if why else ""))


def update(change, wait=None, page=True):
    """Read the editing queue, change it, save it, as ONE step under one lock (queue.lock beside the list), so
    two programs changing it at the same moment each find the other's change (before this, each saved the list
    it had read and one change was lost without a word). Every change to queue.json goes through here.

    change(q) gets the list as load() hands it over and changes it in place. It may hand back
    record_file.SAME to say "nothing to save". What it raises is passed on, and then nothing is saved. It must
    not copy pictures, start a program or wait on anything: the lock is held only for read, change, save.
    When the list was changed, the page (queue.html) is rewritten afterwards, outside the lock (page_after);
    page=False leaves that to the caller, which this script's own commands use so each rewrites the page exactly
    when it always did.

    Returns the list as it is now. A list that comes out exactly as it went in is not saved again (so the
    version before, queue.prev.json, stays the list before the last real change).
    An unreadable list stops, as load() does, with "could not be read. Nothing changed.": it is never quietly
    replaced by its version before. No list yet is an empty one, as ever.
    A lock that something else keeps for longer than `wait` seconds (PRESS_WAIT when not said) raises Busy: it
    never saves unlocked."""
    wait = PRESS_WAIT if wait is None else wait
    HOME.mkdir(parents=True, exist_ok=True)
    out = {}

    def step(q):
        before = json.dumps(q, indent=1, ensure_ascii=False)
        q.setdefault("shoots", [])
        q.setdefault("picks", {})
        q.setdefault("manual_order", False)
        out["q"] = q
        if change(q) is record_file.SAME:
            return record_file.SAME
        if json.dumps(q, indent=1, ensure_ascii=False) == before:
            return record_file.SAME
        out["saved"] = True
        return None

    if not _QUEUE_LOCK.acquire(timeout=max(0.0, wait)):     # this program's own threads take turns first
        raise Busy("another press was still being answered")
    try:
        # prev_if_missing=False: no queue.json is "no queue yet", as it has always been, even beside an earlier copy
        record_file.update(QFILE, step, lock=QLOCK, wait=wait, prev=True, fall_back=False, prev_if_missing=False,
                           indent=1, ensure_ascii=False)
    except record_file.Busy as e:
        raise Busy(e.why) from None
    except record_file.Unreadable:
        sys.exit(f"STOP: {QFILE} could not be read. Nothing changed.")
    finally:
        _QUEUE_LOCK.release()
    if page and out.get("saved"):
        page_after(out["q"])                     # outside the lock
    return out["q"]


def page_after(q):
    """Rewrite queue.html after a change, outside the list's lock. One writer at a time in this program; written
    from the list as it is on the drive at that moment when it reads (another change may have landed since), so
    the last one to write always writes the newest it can see."""
    with _PAGE_LOCK:
        state_, cur = record_file.look(QFILE, wait=0.0)
        if state_ == "ok":
            cur.setdefault("shoots", [])
            cur.setdefault("picks", {})
            cur.setdefault("manual_order", False)
            q = cur
        return write_page(q)


def today():
    override = os.environ.get("STUDIO_TODAY")  # for tests
    return date.fromisoformat(override) if override else date.today()


def due_date(when, base=None, _quiet=False):
    """1w 2w 3w ("1 week", "2 weeks"...), this-week (the coming Friday), or a date."""
    base = base or today()
    w = str(when).strip().lower().replace(" ", "")
    for key, (_, days) in DUE_CHOICES.items():
        if w in (key, key[0] + "week", key[0] + "weeks", key[0] + "wk"):
            return (base + timedelta(days=days)).isoformat(), key
    if w in ("thisweek", "this-week", "friday"):
        return (base + timedelta(days=(4 - base.weekday()) % 7)).isoformat(), "this-week"
    try:
        return date.fromisoformat(str(when).strip()).isoformat(), "date"
    except ValueError:
        pass
    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%b %d %Y", "%B %d %Y", "%b %d", "%B %d"):
        try:
            d = datetime.strptime(str(when).strip().replace(",", ""), fmt).date()
            if d.year == 1900:  # no year given: the next one coming
                d = d.replace(year=base.year)
                if d < base:
                    d = d.replace(year=base.year + 1)
            return d.isoformat(), "date"
        except ValueError:
            continue
    if _quiet:
        return None, None
    sys.exit(f"STOP: I could not read '{when}' as a due date. Try 1w, 2w, 3w, this-week, or a date like 2026-11-07.")


def shown_name(s):
    """The name the queue shows for a shoot: the one they gave it on the queue page (Rename, Nicole's v36 section
    7, kept as "shown"), else the shoot's own name. The shoot's own name comes from its backup and is never
    changed here; a "shown" that is the same as it counts as none."""
    shown = s.get("shown")
    if isinstance(shown, str) and shown.strip() and shown != s.get("name"):
        return shown
    return s.get("name") or ""


RENAME_MOST = 80     # letters a name in the queue may have (the page's box stops there too)


def rename_shown(s, name):
    """Give a shoot the name the queue shows (any list it is in). The name is tidied (one space between words);
    typing the shoot's own name back clears the shown one. Returns True when the record changed. A name that is
    empty or too long is refused with ValueError, nothing changed."""
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if not name or len(name) > RENAME_MOST:
        raise ValueError(f"a name of up to {RENAME_MOST} letters is needed")
    if name == shown_name(s):
        return False
    if name == s.get("name"):
        s.pop("shown", None)
    else:
        s["shown"] = name
    return True


def is_waiting(s):
    return s.get("status", "waiting") == "waiting"


def waiting(q):
    """The shoots still to edit, soonest due always first (Dustin, Oct 24). Shoots due the same
    day keep the order they were dragged into; shoots with no due date come last."""
    w = [s for s in q["shoots"] if is_waiting(s)]
    if not q.get("manual_order"):
        w.sort(key=lambda s: s.get("added", ""))
    w.sort(key=lambda s: s.get("due") or "9999")  # stable: same-day shoots keep their order
    return w


def archive(q):
    """Every shoot not in the queue, newest shoot first (undated ones last)."""
    rest = [s for s in q["shoots"] if not is_waiting(s)]
    return sorted(rest, key=lambda s: (s.get("shot") or "", s.get("finished_at") or s.get("added") or ""), reverse=True)


def finished(q):
    """Shoots ticked off the queue, most recent first."""
    return sorted((s for s in q["shoots"] if s.get("status") == "finished"), key=lambda s: s.get("finished_at", ""), reverse=True)


def is_stored(s):
    """Delivered, then archived by the photographer (the page's Archived section). Only a delivered shoot can be."""
    return s.get("status") == "finished" and bool(s.get("stored"))


def uploaded(q):
    """The page's Uploaded shoots ("Not in your queue" on her v35 page): backed up (or taken out of the queue), not in the
    queue, not delivered."""
    return [s for s in archive(q) if s.get("status") != "finished"]


def delivered(q):
    """The page's Delivered: ticked off the queue and not archived, newest first."""
    return [s for s in finished(q) if not is_stored(s)]


def stored(q):
    """The page's Archived: delivered shoots put away, the one archived last first."""
    return sorted((s for s in q["shoots"] if is_stored(s)), key=lambda s: s.get("stored_at") or "", reverse=True)


# What a press on the page and a command from the chat both do (one copy of each change).
_QUEUE_ONLY = ("finished_at", "finished_by", "offered", "reminded", "stored", "stored_at")


def mark_delivered(s, by):
    s["status"], s["finished_at"], s["finished_by"] = "finished", datetime.now().isoformat(timespec="seconds"), by
    s.pop("stored", None)
    s.pop("stored_at", None)


def back_in_queue(q, s, due=None):
    """Into the queue (again): from Uploaded, Delivered or Archived. Nothing of a delivery is kept."""
    s["status"] = "waiting"
    for k in _QUEUE_ONLY:
        s.pop(k, None)
    s["due"] = due
    q["shoots"].remove(s)
    place(q, s)


def take_out(s):
    """Take out of my queue (Nicole, v26): not a client shoot after all. Back in Uploaded shoots, no date."""
    s["status"] = "archived"
    for k in ("due",) + _QUEUE_ONLY:
        s.pop(k, None)


def remove_due(s):
    """Remove the due date (Nicole, v35): the shoot stays in the queue, below the dated ones. The date it had is kept
    in the record ("due_before", and when it was taken off), never thrown away."""
    s["due_before"], s["due_removed_at"] = s["due"], datetime.now().isoformat(timespec="seconds")
    s["due"] = None
    s.pop("reminded", None)


def put_away(s):
    """Archive a delivered shoot (the page asks "Are you sure you want to archive this?" first)."""
    s["stored"], s["stored_at"] = True, datetime.now().isoformat(timespec="seconds")


def bring_back(s):
    """Bring it back: an archived shoot is in Delivered again, as it was."""
    s.pop("stored", None)
    s.pop("stored_at", None)


class Elsewhere(Exception):
    """A press (or a command) meant for a shoot that is somewhere else than it thought: an Archive on a shoot that
    is back in the queue, say. Nothing is changed; the page is handed the newest lists and redraws."""


def where_words(s):
    """Where a shoot is, in the page's own words."""
    if is_waiting(s):
        return "in the editing queue"
    if s.get("status") != "finished":
        return "in Uploaded shoots"
    return "in Archived" if is_stored(s) else "in Delivered"


def press(q, act, s, due=None, by="page"):
    """One press on the page, or the same thing asked in the chat. True when something changed; False when the
    shoot is already where the press would put it (a second press, or a page a step behind the chat: nothing is
    changed, no date is rewritten); Elsewhere when the press does not fit where the shoot is."""
    st = s.get("status", "waiting")
    if act == "done":                           # the check mark: Mark as delivered
        if st == "finished":
            return False
        if st != "waiting":
            raise Elsewhere(f"{s['name']} is {where_words(s)}")
        mark_delivered(s, by)
    elif act in ("undo", "requeue"):            # from Uploaded, Delivered or Archived, into the queue
        if st == "waiting":
            return False
        back_in_queue(q, s, due)
    elif act == "unqueue":                      # Take out of my queue: back to the uploaded shoots, no date
        if st == "finished":
            raise Elsewhere(f"{s['name']} is {where_words(s)}")
        if st != "waiting":
            return False
        take_out(s)
    elif act == "undue":                        # Remove the due date: still in the queue, the date before kept
        if st != "waiting":
            raise Elsewhere(f"{s['name']} is {where_words(s)}")
        if not s.get("due"):
            return False
        remove_due(s)
    elif act == "store":                        # Archive, after "Are you sure you want to archive this?"
        if st != "finished":
            raise Elsewhere(f"{s['name']} is {where_words(s)}")
        if is_stored(s):
            return False
        put_away(s)
    elif act == "unstore":                      # Bring it back: in Delivered again
        if st != "finished":
            raise Elsewhere(f"{s['name']} is {where_words(s)}")
        if not is_stored(s):
            return False
        bring_back(s)
    else:
        raise ValueError("no such action")
    return True


def reorder(q, ids):
    """Put the waiting shoots in this order; finished ones keep their place after them."""
    by_id = {s["id"]: s for s in q["shoots"]}
    head = [by_id[i] for i in ids if i in by_id and is_waiting(by_id[i])]
    rest = [s for s in waiting(q) if s not in head]
    q["shoots"] = head + rest + archive(q)
    q["manual_order"] = True


def find(q, text, include_finished=True):
    pool = q["shoots"] if include_finished else waiting(q)
    t = text.strip().lower()
    names = lambda s: {s["name"].lower(), shown_name(s).lower()}  # noqa: E731  the shoot's own name and the one the queue shows
    exact = [s for s in pool if s["id"] == text or t in names(s)]
    if len(exact) > 1:
        # two shoots read alike exactly (a shown name that is another shoot's own or shown name, Nicole's v36
        # Rename): the one in the queue when it is the only one there, else ask which, naming each shoot by its
        # own name and the name the queue shows for it, so the chat never acts on the wrong shoot without a word
        live = [s for s in exact if is_waiting(s)]
        if len(live) == 1:
            return live[0]
        sys.exit("STOP: more than one shoot is called '" + text + "': " + "; ".join(alike_words(s) for s in exact) + ". Say which (its own name, or its id).")
    if exact:
        return exact[0]
    hits = [s for s in pool if any(t in n for n in names(s))]
    if len(hits) > 1:
        live = [s for s in hits if is_waiting(s)]
        hits = live if len(live) == 1 else hits
    if len(hits) == 1:
        return hits[0]
    if not hits:
        if not include_finished:        # not in the queue: say where it is, never that it does not exist
            t2 = [s for s in q["shoots"] if s["id"] == text or any(t in n for n in names(s))]
            if len(t2) == 1:
                sys.exit(f"STOP: {t2[0]['name']} isn't in the editing queue: it is {where_words(t2[0])}. "
                         f"To put it back in the queue: edit_queue.py undo \"{text}\".")
        sys.exit(f"STOP: no shoot matches '{text}'.")
    sys.exit("STOP: more than one shoot matches '" + text + "': " + "; ".join(s["name"] for s in hits) + ". Say which.")


def alike_words(s):
    """One shoot named for the chat when two read alike: its own name, the name the queue shows when that
    differs, and where it is ("Shoot 2 (shown as Beach day in your queue, in the queue)")."""
    shown = shown_name(s)
    own = s.get("name") or ""
    return own + (f" (shown as {shown} in your queue, " if shown != own else " (") + where_words(s) + ")"


def same_name_as(q, s, name):
    """Another shoot whose own name or shown name reads the same as `name` (letters' case aside), or None: so a
    rename can say when two shoots will read alike in the queue. Never the shoot itself."""
    want = " ".join((name or "").split()).lower()
    for x in q["shoots"]:
        if x is s or not isinstance(x, dict) or not want:
            continue
        if want in {(x.get("name") or "").lower(), shown_name(x).lower()}:
            return x
    return None


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "shoot"


def new_id(q, name, shot):
    base = f"{slug(name)}-{shot or 'undated'}"
    have = {s["id"] for s in q["shoots"]}
    i, out = 2, base
    while out in have:
        out, i = f"{base}-{i}", i + 1
    return out


def note_pick(q, how):
    if how in DUE_CHOICES:
        q["picks"][how] = q["picks"].get(how, 0) + 1


def place(q, shoot):
    """A new shoot goes where its due date fits, even after they have reordered."""
    w = waiting(q)
    if not q.get("manual_order"):
        q["shoots"].append(shoot)
        return
    pos = next((i for i, s in enumerate(w) if (s.get("due") or "9999") > (shoot.get("due") or "9999")), len(w))
    w.insert(pos, shoot)
    q["shoots"] = w + archive(q)


# ---------- adding ----------

def night_shoots(night):
    """(root, studio, shoots, names, groups) for a night, before or after it settled."""
    from where import locate
    root, studio = locate(night)
    root, studio = as_spelled(root), as_spelled(studio)
    shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    names = json.loads((studio / "names.json").read_text(encoding="utf-8")) if (studio / "names.json").exists() else {}
    groups = {g["id"]: g for g in json.loads((studio / "groups.json").read_text(encoding="utf-8"))["groups"]} if (studio / "groups.json").exists() else {}
    return root, studio, shoots, names, groups


def as_spelled(path):
    """A folder that is there, with its capitals as the drive has them (N43): most Mac drives ignore capitals, so
    "big kahuna" typed in the chat finds "Big Kahuna", and what the list keeps is the drive's own spelling. Any other
    path, one already spelled right, and the way an accent is written all come back exactly as they were given. A PC:
    as given (two spellings are already one place there, where.place_key)."""
    p = Path(path)
    if this_computer.WINDOWS or not p.is_absolute():
        return p
    out = Path(p.anchor)
    for part in p.parts[1:]:
        names = this_computer.listing(out)
        if names is not None and part not in names:
            key = this_computer.name_key(part)
            if not any(this_computer.name_key(n) == key for n in names):
                hits = [n for n in names if this_computer.name_key(n).casefold() == key.casefold()]
                part = hits[0] if len(hits) == 1 else part
        out = out / part
    try:
        return out if out != p and os.path.samefile(out, p) else p
    except OSError:
        return p


def same_backup(a, b):
    """Do two places name the records of ONE backup? The same text (where.same_place), or, when both are there, the
    same folder on the drive however it was typed (its capitals, on a drive that ignores them). Asked of the drive,
    never decided by the spelling: on a drive that tells capitals apart, two folders stay two."""
    if same_place(a, b):
        return True
    if not a or not b or this_computer.name_key(a).casefold() != this_computer.name_key(b).casefold():
        return False                             # no drive is asked (or woken) about places that are plainly different
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def note_for(studio):
    """Which drive a backup is on (where.drive_note), kept on its rows so it is found again when that drive comes back
    under another name (T6). None on the computer's own disk, or with no ID to know the drive by: then nothing is
    kept. Asks the computer about the drive, so never under the list's lock."""
    from where import drive_note
    n = drive_note(studio)
    return n if isinstance(n, dict) and n.get("id") else None


def rel_in(path, top):
    """A path's place under a folder, by how the two are written; None when it is not under it."""
    try:
        return Path(path).relative_to(top)
    except (TypeError, ValueError):
        return None


def noted_same(s, note):
    """Is this row's backup the very one `note` is about, by the drive's own ID and its place on that drive?"""
    d = s.get("drive")
    return (isinstance(d, dict) and isinstance(note, dict) and bool(d.get("id")) and str(d["id"]) == str(note.get("id"))
            and this_computer.name_key(d.get("rel") or "") == this_computer.name_key(note.get("rel") or ""))


_FACTS = {}


def shoot_facts(studio):
    """What a backup's own records say of its shoots: {a shoot's id: {"folder", "shot", "count", "clips"}}; {} when they
    can't be read. Read once for each version of the two files, however many rows ask."""
    try:
        studio = Path(studio)
        key = (str(studio),) + tuple((st.st_mtime_ns, st.st_size) for st in (os.stat(studio / n) for n in ("shoots.json", "groups.json")))
        if key not in _FACTS:
            groups = {g["id"]: g for g in json.loads((studio / "groups.json").read_text(encoding="utf-8"))["groups"]}
            got = {}
            for x in json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]:
                gs = [groups[g] for g in x.get("groups", []) if g in groups]
                n, c = counted(x, groups)
                got[x["id"]] = {"folder": x.get("folder"), "shot": gs[0]["start"][:10] if gs else None, "count": n, "clips": c}
            if len(_FACTS) > 500:
                _FACTS.clear()
            _FACTS[key] = got
        return _FACTS[key]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def is_its_shoot(s, studio):
    """Is this row one of the shoots of the backup whose records are at `studio`? By what the row and the records both
    say: the shoot's id, its day, how many photos, its folder. Everything both know must agree, and the folder or the
    count must be among it. Never by where the records are: that is what is being asked."""
    x = shoot_facts(studio).get(s.get("shoot"))
    if not x:
        return False
    if s.get("shot") and x["shot"] and s["shot"] != x["shot"]:
        return False
    known = 0
    if type(s.get("count")) is int and type(x["count"]) is int:
        # (an older row counted the clips with the photos)
        if (s["count"], s.get("clips") or 0) not in ((x["count"], x["clips"]), (x["count"] + x["clips"], 0)):
            return False
        known += 1
    if s.get("folder") and x["folder"]:
        def last(p):
            return this_computer.name_key(str(p).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]).casefold()
        if last(s["folder"]) != last(x["folder"]):
            return False
        known += 1
    return known > 0


def studio_now(s):
    """Where a row's backup records are today: the place on record; the same place on that drive when it is plugged in
    under another name; None when the drive at the recorded place is positively another one, with another backup on it.
    (A new drive under the old name with everything copied across, or the same one erased and filled again, has
    another ID and this very backup at this very place: that is where the shoot is now.) A row with no note is never
    guessed at: its place as it is written."""
    if not s.get("studio"):
        return None
    if not isinstance(s.get("drive"), dict):
        return s["studio"]
    from where import today as now_at
    got = now_at(s["studio"], s["drive"])
    if got is not None:
        return s["studio"] if same_place(got, s["studio"]) else str(got)
    if Path(s["studio"]).exists():
        return s["studio"] if is_its_shoot(s, s["studio"]) else None
    return s["studio"]


def rows_of(q, studio, shoot_id, note=None):
    """Every row of one backed-up shoot, the one whose place is written the same first. One, on any list made since
    Dec 23; an older list can hold two (the backup's place typed with other capitals), and a change of name goes to both.
    `note` (note_for): a row of the same backup under the drive's earlier name is one of them too."""
    mine = [x for x in q["shoots"] if x.get("shoot") == shoot_id]
    if note:                                     # a row of another drive that had this name is not this backup's (studio_now)
        mine = [x for x in mine if not (isinstance(x.get("drive"), dict) and x["drive"].get("id") and str(x["drive"]["id"]) != str(note["id"]))
                or (same_backup(x.get("studio"), studio) and same_backup(studio_now(x), studio))]
    exact = [x for x in mine if same_place(x.get("studio"), studio)]
    return exact + [x for x in mine if not any(x is y for y in exact) and (same_backup(x.get("studio"), studio) or noted_same(x, note))]


def existing(q, studio, shoot_id, note=None):
    return next(iter(rows_of(q, studio, shoot_id, note)), None)


def keep_place(x, root, studio, note):
    """A row whose backup was just looked at: it learns which drive that is on, and when the drive has another name
    today its places are written as they are today."""
    if not note:
        return
    if noted_same(x, note) and not same_backup(x.get("studio"), studio):
        # (the records sit at the same depth under where the shoots are, under either name)
        was = Path(x["studio"]).parents[len(Path(studio).relative_to(root).parts) - 1]
        if rel_in(x.get("folder"), was) is not None:
            x["folder"] = str(Path(root) / rel_in(x["folder"], was))
        x["studio"] = str(studio)
    x["drive"] = note


def counted(s, groups):
    """(photos, clips) in a backed-up shoot, from its groups; (None, 0) when its groups are not known."""
    gs = [groups[g] for g in s.get("groups", []) if g in groups]
    if not gs:
        return s.get("photos"), 0
    return clips.count(f for g in gs for f in g.get("files", []))


def count_words(s):
    """ "212 photos and 6 clips" for a queue record; "" when it has no count. A clip is never called a photo."""
    n, c = s.get("count") or 0, s.get("clips") or 0
    return clips.words(n, c) if (n or c) else ""


def _pics(s, groups):
    """The (up to three) small previews a shoot's row shows, as build_entry has always chosen them."""
    gs = [groups[g] for g in s.get("groups", []) if g in groups]
    pics = [p for g in gs for p in g.get("previews", [])]
    if len(pics) > 3:
        pics = [pics[len(pics) // 2], pics[0], pics[-1]]
    return pics


class Staged:
    """A shoot's small pictures, copied BEFORE the list's lock is taken into a scratch folder of this run's own
    inside queue-thumbs (copying from a drive can take a while, and a press on the page must not wait on it).
    Under the lock build_entry only gives them their names (a rename each, on the same drive). clear() takes
    away what was not used: only this run's own scratch copies and its own scratch folders, never a row's
    pictures."""

    def __init__(self):
        self.root = THUMBS / f".new-{os.getpid()}-{threading.get_ident()}-{int(time.time() * 1000)}"
        self.shoots = {}            # a shoot's id in its backup -> [(i, the scratch copy)]

    def add(self, studio, s, groups):
        got = []
        for i, p in enumerate(_pics(s, groups)):
            src = studio / "groups" / p
            if src.exists():
                d = self.root / f"{len(self.shoots)}"
                d.mkdir(parents=True, exist_ok=True)
                tmp = d / f"{i}{src.suffix.lower()}"
                shutil.copyfile(src, tmp)  # a copy of a small preview, never the photo
                got.append((i, tmp))
        self.shoots[s["id"]] = got

    def clear(self):
        for got in self.shoots.values():
            for _, tmp in got:
                try:
                    tmp.unlink()           # a scratch copy made a moment ago by this run, never a row's picture
                except OSError:
                    pass
        if self.root.is_dir():
            for d in list(self.root.iterdir()):
                try:
                    d.rmdir()              # only when empty
                except OSError:
                    pass
            try:
                self.root.rmdir()
            except OSError:
                pass


def build_entry(q, root, studio, s, names, groups, status, due=None, staged=None, note=None):
    name = names.get(s["id"]) or s.get("name") or s.get("suggested") or s["id"]
    gs = [groups[g] for g in s.get("groups", []) if g in groups]
    shot = gs[0]["start"][:10] if gs else None
    sid = new_id(q, name, shot)
    thumbs = []
    (THUMBS / sid).mkdir(parents=True, exist_ok=True)
    ready = staged.shoots.get(s["id"]) if staged is not None else None
    if ready is not None:
        # copied before the lock was taken (Staged): here each only gets its name, the one the copy below gives
        for i, tmp in ready:
            dst = THUMBS / sid / f"{i}{tmp.suffix}"
            this_computer.replace(tmp, dst)
            thumbs.append(dst.relative_to(HOME).as_posix())
    else:
        for i, p in enumerate(_pics(s, groups)):
            src = studio / "groups" / p
            if src.exists():
                dst = THUMBS / sid / f"{i}{src.suffix.lower()}"
                shutil.copyfile(src, dst)  # a copy of a small preview, never the photo
                thumbs.append(dst.relative_to(HOME).as_posix())
    n_photos, n_clips = counted(s, groups)
    return {"id": sid, "name": name, "shot": shot, "due": due, "count": n_photos, "clips": n_clips,
            "folder": str(root / s["folder"]) if s.get("folder") else None,
            "studio": str(studio), "shoot": s["id"], "thumbs": thumbs, "status": status,
            "added": datetime.now().isoformat(timespec="seconds"), **({"drive": note} if note else {})}


def add_from_night(q, night, shoot_id, when, name=None, read=None, staged=None, note=None):
    """read: what night_shoots(night) answered, when the caller read it already (before taking the lock);
    staged: the shoot's small pictures copied already (Staged). Without them, everything is done here, as ever."""
    root, studio, shoots, names, groups = read or night_shoots(night)
    s = next((x for x in shoots if x["id"] == shoot_id), None)
    if not s:
        sys.exit(f"STOP: no shoot {shoot_id} in that backup. Its shoots: " + ", ".join(x["id"] for x in shoots))
    if name:
        names = dict(names, **{shoot_id: name})
    due, how = due_date(when)
    note_pick(q, how)
    x = existing(q, studio, shoot_id, note)
    if x:  # already known (in the archive, finished, or queued): this puts it in the queue with this due date
        was_waiting = is_waiting(x)
        keep_place(x, root, studio, note)
        x["due"], x["name"] = due, names.get(shoot_id) or x["name"]
        x["status"] = "waiting"
        for k in _QUEUE_ONLY:
            x.pop(k, None)
        if not was_waiting:
            q["shoots"].remove(x)
            place(q, x)
        return x, False
    entry = build_entry(q, root, studio, s, names, groups, "waiting", due, staged=staged, note=note)
    place(q, entry)
    return entry, True


def add_night_shoot(night, shoot_id, when, name=None, wait=None):
    """Put one backed-up shoot in the queue with a due date (the report's Add to my editing queue, and `add`):
    (entry, new, q). The backup's records are read and the shoot's small pictures copied BEFORE the list's lock
    is taken; the list is read, changed and saved under it (update); the page is rewritten after it."""
    read = night_shoots(night)
    root, studio, shoots, names, groups = read
    s = next((x for x in shoots if x["id"] == shoot_id), None)
    staged = Staged()
    note = note_for(studio)
    out = {}
    try:
        if s is not None and not existing(load(), studio, shoot_id, note):     # a look, no lock: only a new row needs pictures
            staged.add(studio, s, groups)

        def change(q):
            out["entry"], out["new"] = add_from_night(q, night, shoot_id, when, name, read=read, staged=staged, note=note)
        q = update(change, wait=wait, page=False)
    finally:
        staged.clear()
    page_after(q)
    return out["entry"], out["new"], q


def register(night, wait=None):
    """Every shoot of a backup goes in Uploaded shoots (the backup's last step, and `scan`): (how many were
    added, q). As add_night_shoot: the reading and the copying of small pictures happen before the lock, which
    is held only for read, change, save. The page is NOT rewritten here (the caller does it once, page_after)."""
    read = night_shoots(night)
    root, studio, shoots, names, groups = read
    staged = Staged()
    note, late = note_for(studio), queue_not_told(studio)
    out = {}
    try:
        q0 = load()                                                      # a look, no lock
        for s in shoots:
            if not existing(q0, studio, s["id"], note):
                staged.add(studio, s, groups)

        def change(q):
            out["added"] = register_night(q, night, read=read, staged=staged, note=note, late=late)
        q = update(change, wait=REGISTER_WAIT if wait is None else wait, page=False)
    finally:
        staged.clear()
    if late:
        told(root, studio)
    return out["added"], q


def told(root, studio):
    """The backup's own logs are told that the list has heard (N16, rename_shoot.queue_told_later, which writes "queue_told":
    true in them), so no later register looks again. After the list is saved and outside its lock, since that takes it
    itself; and only with the lock every rename and join holds, or a rename at work now could lose a line of its log
    to this. Not had at once: left for the next time, the list itself is right already. Never stops a register."""
    try:
        import join_shoots
        import rename_shoot
        with join_shoots.held(0) as got:
            if got:
                rename_shoot.queue_told_later(root, studio)
    except (Exception, SystemExit):  # noqa: BLE001
        pass


def queue_not_told(studio):
    """Does this backup's own rename or join log say the list could not be told of one ("queue_told": false; the
    Assistant's home could not be saved at that moment, N16)? Reads only."""
    for name in ("rename-log.json", "join-log.json"):
        d = record_file.look(Path(studio) / name, wait=0.0)[1] or {}
        for x in [d] + [e for v in d.values() if isinstance(v, list) for e in v]:
            if isinstance(x, dict) and x.get("queue_told") is False:
                return True
    return False


def tell_now(q, root, studio, shoots, note=None):
    """What a rename or a join of this backup never got to say (N16), from the backup's own records: each shoot's
    folder as it is today; a shoot joined into another leaves every list and is kept under "joined", as the join does
    it. Names and counts are register_night's own. Run twice it changes nothing."""
    ids = {s["id"] for s in shoots}
    into = {j.get("id"): s["id"] for s in shoots for j in (s.get("joined") or []) if isinstance(j, dict)}
    for s in shoots:
        for x in rows_of(q, studio, s["id"], note) if s.get("folder") else []:
            x["folder"] = str(root / s["folder"])
    for old, kept in into.items():
        for x in rows_of(q, studio, old, note) if old and old not in ids else []:
            q.setdefault("joined", []).append(dict(x, joined_into=kept, joined_at=datetime.now().isoformat(timespec="seconds")))
            q["shoots"] = [y for y in q["shoots"] if y is not x]


def register_night(q, night, read=None, staged=None, note=None, late=False):
    """Every shoot of a night goes in the archive (shoots already known are left as they are). late: a rename or a
    join of it was never told to this list (queue_not_told), so that is done here."""
    root, studio, shoots, names, groups = read or night_shoots(night)
    added = 0
    for s in shoots:
        rows = rows_of(q, studio, s["id"], note)
        for x in rows:
            keep_place(x, root, studio, note)
            x["name"] = names.get(s["id"]) or s.get("name") or x["name"]
            n_photos, n_clips = counted(s, groups)
            x["count"], x["clips"] = (n_photos if n_photos is not None else x.get("count")), n_clips
        if rows:
            continue
        q["shoots"].append(build_entry(q, root, studio, s, names, groups, "archived", staged=staged, note=note))
        added += 1
    if late:
        tell_now(q, root, studio, shoots, note)
    return added


def follow_settle(day, records):
    """A backup was put away (T49, settle.py's last word): what still points into its day folder is told where its
    records and its shoot folders are now. (how many rows, how many post kits, how many rows were another backup's).
    Rows of the list; and a post kit made from that backup the older way (its "night", and its "photos_dir" when the
    photos went along), under that kit's own lock. Only paths in the Assistant's records change; run twice it changes nothing.
    A day folder's name can be used again (two backups of one day), and versions before Dec 23 left an earlier one's
    rows pointing at it: only what belongs to THESE records follows (its_own); the rest stays as it is."""
    day, records = Path(day).expanduser(), Path(records).expanduser()
    if day.name == "_studio":
        day = day.parent
    if not (records / "shoots.json").is_file():
        sys.exit(f"STOP: no records of a backup at {records}. Nothing changed.")
    place_ = records.parent.parent               # <their place>/.studio/<backup>: the shoot folders moved up into <their place>
    note = note_for(records)

    def moved(p):
        """The new spelling of a path in the day folder; None when it is not in there."""
        if not isinstance(p, str) or not p:
            return None
        for top in {str(day), os.path.realpath(day)}:
            if this_computer.same_place(p, top) or this_computer.same_place(p, Path(top) / "_studio"):
                return str(records)
            if rel_in(p, top) is not None:
                return str(place_ / rel_in(p, top))
        return None

    began = str((record_file.look(records / "manifest.json", wait=0.0)[1] or {}).get("started") or "")

    def its_own(x):
        """Written down after this backup began: its own. Else (before it, or no such time on either side: a clock put
        back an hour, too) only when what both say of the shoot agrees (is_its_shoot)."""
        when = str(x.get("added") or "")
        return bool(when and began and when[:19] >= began[:19]) or is_its_shoot(x, records)

    def change(q):
        n, left = 0, 0
        for x in q["shoots"]:
            st = moved(x.get("studio"))
            if not st:
                continue
            if not its_own(x):
                left += 1
                continue
            x["studio"] = str(records)
            f = moved(x.get("folder"))
            if f and not Path(x["folder"]).is_dir():
                x["folder"] = f
            if note:
                x["drive"] = note
            n += 1
        out["rows"], out["left"] = n, left
    out = {"rows": 0, "left": 0}
    if any(moved(x.get("studio")) for x in load()["shoots"]):
        page_after(update(change, wait=REGISTER_WAIT, page=False))
    return out["rows"], _kits_follow(moved, records, its_own, began), out["left"]


def _kits_follow(moved, records, its_own, began):
    import kit as kit_mod
    import posts
    h, n = posts.home(), 0
    try:
        folders = sorted(d for d in (h / posts.CONTENT_NAME).iterdir() if d.is_dir() and not d.name.startswith(".")) if h else []
    except OSError:
        return 0
    for d in folders:
        rec = record_file.look(d / ".kit" / "kit.json", wait=0.0)[1]
        if not rec or not moved(rec.get("night")):
            continue
        pd = rec.get("photos_dir")
        new = moved(pd)
        # A post kit's own folder has a name of its own; the shoot's folder is where its photos were, inside the day folder.
        # With no time to go by and its photos elsewhere there is nothing to tell by, and it follows as before.
        inside = Path(new).relative_to(records.parent.parent).parts if new else ()
        if (inside or (rec.get("made") and began)) and not its_own(
                {"added": rec.get("made"), "shoot": rec.get("shoot_id"), "folder": inside[0] if inside else None}):
            continue
        new = new if new and not Path(pd).is_dir() and Path(new).is_dir() else None     # only when the photos really went there

        def change(r, night=rec["night"], pd=pd, new=new):
            if r.get("night") == night:
                r["night"] = str(records)
            if new and r.get("photos_dir") == pd:        # the earlier place is kept, as a rename keeps it (follow_kits)
                r["photos_dir"] = new
                r.setdefault("photos_dir_before", []).append(pd)
                del r["photos_dir_before"][:-12]
        kit_mod.update_rec(d, change)
        n += 1
    return n


def folder_of(s):
    """Where the shoot's photos are right now: read from its night's records, so renames and settling are followed."""
    if s.get("studio"):
        now = studio_now(s)
        if now is None:                 # another drive is plugged in under that name (T6): never that drive's folder
            return None
        try:
            from where import locate
            root, studio = locate(now)
            for x in json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]:
                if x["id"] == s.get("shoot") and x.get("folder"):
                    return root / x["folder"]
        except (SystemExit, OSError, ValueError, KeyError):
            pass
    return Path(s["folder"]) if s.get("folder") else None


def open_folder(s):
    """(ok, words) after asking Finder (File Explorer on a PC) to open the shoot's folder."""
    if s.get("studio") and studio_now(s) is None:       # another drive is plugged in under that name (T6)
        return False, f"Plug in {s['drive'].get('shown') or s['drive'].get('name')} to open this one."
    f = folder_of(s)
    if not f:
        return False, "I don't know where that shoot's folder is."
    if not f.is_dir():
        drive = this_computer.drive_words(f)
        return False, (f"Plug in {drive} to open this one." if drive else "That folder isn't where it used to be.")
    from finder import open_folder as show_in_finder
    APP = this_computer.FILES_APP   # "Finder" on a Mac, "File Explorer" on a PC
    ok, note = show_in_finder(f)
    if not ok:
        return False, f"Couldn't open {APP}; the folder is {f}."
    if note == "behind":
        return True, f"Opened {f.name} in {APP}, behind this window. Click {APP} in {this_computer.APP_BAR} to see it."
    return True, f"Opened {f.name} in {APP}."


# ---------- Make posts from this shoot (Nicole, v35) ----------

CHOOSE_AFTER = ("none", "nobackup", "gone", "taken", "slow", "problem")   # the page then offers Choose the photos myself


def kit_made_from(h, studio, shoot_id):
    """The post kit already made from this backed-up shoot (its record names the backup and the shoot), or None.
    Only read."""
    import posts
    from where import locate
    try:
        folders = sorted(d for d in (h / posts.CONTENT_NAME).iterdir() if d.is_dir() and not d.name.startswith("."))
    except OSError:
        return None
    for d in folders:
        try:
            rec = json.loads((d / ".kit" / "kit.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict) or rec.get("shoot_id") != shoot_id or not rec.get("night"):
            continue
        try:
            if same_backup(locate(rec["night"])[1], studio):
                return d
        except (SystemExit, OSError):
            continue
    return None


def drive_gone(path):
    """The name of the drive a recorded folder is on when that drive is not plugged in ("Big Kahuna"; on a PC
    "the drive that was E:"), else None."""
    drive = this_computer.drive_words(path)
    if not drive:
        return None
    top = Path(os.path.splitdrive(str(path))[0] + os.sep) if this_computer.WINDOWS else Path(*Path(path).parts[:3])
    try:
        return None if top.is_dir() else drive
    except OSError:
        return drive


def make_posts(s):
    """Make posts from this shoot: find the shoot's edited photos (find_exports, the same look "I'm done editing"
    takes in the chat), make its post kit from them, left where they are (kit.start_from_night), and say what
    happened: {"state", "words", "kit", "choose"}. `kit` is the post kit's folder NAME, never a path, and no path
    is in `words`. States: made, there (it already had a post kit: handed back exactly as it is), none (no edited
    photos found, or too few that match to take a folder unasked: POSTS_MIN_MATCH), nobackup (a shoot added by
    name), unplugged, gone, taken (a folder of that name that is not a post kit: left alone), problem.
    Nothing of theirs is copied, moved or changed; run twice, the second run opens the kit the first made."""
    name = shown_name(s)            # the words say the name the queue shows (the kit and the look for exports go by the shoot's own)

    def out(state, key, kit=None, **kw):
        return {"state": state, "words": OUR_WORDS[key].format(name=name, **kw), "kit": kit, "choose": state in CHOOSE_AFTER}

    if not s.get("studio") or not s.get("shoot"):
        return out("nobackup", "posts_nobackup")
    from where import locate
    try:
        now = studio_now(s)
        if now is None:                 # another drive is plugged in under that name (T6)
            return out("unplugged", "posts_unplugged", drive=s["drive"].get("shown") or s["drive"].get("name"))
        root, studio = locate(now)
        shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
        if not any(x.get("id") == s["shoot"] for x in shoots):
            raise KeyError(s["shoot"])
    except (SystemExit, OSError, ValueError, KeyError, TypeError):
        drive = drive_gone(s["studio"])
        if drive:
            return out("unplugged", "posts_unplugged", drive=drive)
        return out("gone", "posts_gone")
    import find_exports
    import kit as kit_mod
    import new_shoot
    import posts
    import studio_file

    def plain(words):                   # another script's own plain line, as it is
        return {"state": "problem", "words": words, "kit": None, "choose": False}
    studio_file.load()
    if studio_file.cant_read():         # T20: never taken for "no Assistant folder yet"
        return plain(studio_file.CANT_READ)
    full = studio_file.own_disk_full()  # T22
    if full:
        return plain(full)
    try:
        h = posts.home()
        if h is not None and h.is_dir():
            made = kit_made_from(h, studio, s["shoot"])
            if made:
                return out("there", "posts_there", kit=made.name)
        try:
            _, photos, found = find_exports.find(root, studio, s["shoot"], studio_file.load().get("exports") or [])
        except SystemExit:              # no photos on record for that shoot
            return out("none", "posts_none")
        best = found[0] if found else None
        if not best or not best.get("folder") or best.get("matched", 0) < min(POSTS_MIN_MATCH, max(1, len(photos))):
            return out("none", "posts_none")
        folder = Path(best["folder"])
        n = len(kit_mod.photo_files(folder))
        if not n:                       # only kinds a post kit does not take (TIFFs, say)
            return out("none", "posts_none")
        h, _ = new_shoot.ensure_home()  # only now: nothing is made for a shoot whose edits were not found
        content = h / posts.CONTENT_NAME
        before = {n for n in os.listdir(content) if not kit_mod.unfinished(content / n)}    # one cut off part way is finished now, not "there"
        try:
            kit = kit_mod.start_from_night(now, s["shoot"], folder=folder, only_new=True)
        except SystemExit as e:
            if e.code == 6:
                x = next(z for z in shoots if z.get("id") == s["shoot"])
                return out("taken", "posts_taken", folder=Path(x.get("folder") or name).name)
            return out("problem", "posts_cant")
        if kit.name in before:
            return out("there", "posts_there", kit=kit.name)
        return out("made", "posts_made", kit=kit.name, n=n, photos="photo" if n == 1 else "photos")
    except new_shoot.FoundBefore as e:  # T16: a second Assistant folder is never made
        return plain(str(e))
    except (SystemExit, OSError, ValueError, KeyError, TypeError, new_shoot.Trouble):
        return out("problem", "posts_cant")


def posts_for_page(sid):
    """What the page's press on Make posts from this shoot is answered with: make_posts in a process of its own
    (edit_queue.py posts --id <id> --json), so nothing it meets can stop the page server and it has a time limit,
    then the post kit's own page on the Assistant's page server (started if it is not running). {"state", "words",
    "choose", "url"}: an address on this computer or None, never a path."""
    def words(key, state="problem"):
        return {"state": state, "words": OUR_WORDS[key], "choose": state in CHOOSE_AFTER, "url": None}
    if not _POSTS_LOCK.acquire(False):
        return words("posts_busy", "busy")
    try:
        try:
            r = subprocess.run([sys.executable, str(HERE / "edit_queue.py"), "posts", "--id", sid, "--json"], capture_output=True,
                               encoding="utf-8", errors="replace", timeout=POSTS_LIMIT,
                               **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))   # CREATE_NO_WINDOW
        except subprocess.TimeoutExpired:
            return words("posts_slow", "slow")
        except OSError:
            return words("posts_cant")
        res = None
        for line in reversed((r.stdout or "").splitlines()):
            try:
                res = json.loads(line)
                break
            except ValueError:
                continue
        if not isinstance(res, dict) or not isinstance(res.get("words"), str):
            say(f"queue: Make posts from this shoot gave no answer (exit {r.returncode}): {(r.stderr or r.stdout or '')[-300:]}")
            return words("posts_cant")
        ans = {"state": res.get("state"), "words": res["words"], "choose": bool(res.get("choose")), "url": None}
        kit = res.get("kit")
        if ans["state"] in ("made", "there") and isinstance(kit, str) and kit:
            base = posting_up()
            if base:
                ans["url"] = base + look.kit_page_path(kit)
            else:
                ans["words"] = OUR_WORDS["posts_no_page"]
        return ans
    finally:
        _POSTS_LOCK.release()


def nights_known(place=None):
    """Every night's records the Studio can find: from the card ledger, and the hidden .studio folders where shoots
    settle (the photo drive's, under whatever name it is plugged in today, and `place`'s when one is given)."""
    out = []
    try:
        import cards
        for entry in cards.load().get("cards", {}).values():
            for x in entry.get("sessions", []):
                # (the card list's own look, T6: it follows the drive, so a day folder that was put away since is found too)
                out.append(cards.folder_today(x) or x["folder"])
    except Exception:  # noqa: BLE001
        pass
    places = [place] if place else []
    try:
        import studio_file
        d = studio_file.load().get("drives", {})
        if d.get("session"):
            at = studio_file.drive_today(d, "session")
            places.append(at["path"] if at.get("state") == "elsewhere" and at.get("path") else d["session"])
    except Exception:  # noqa: BLE001
        pass
    for place_ in places:
        try:
            if not Path(place_).is_dir():
                continue
            recs = Path(place_) / ".studio"
            if recs.is_dir():
                out += [str(r) for r in recs.iterdir() if (r / "shoots.json").exists()]
            out += [str(d) for d in Path(place_).iterdir() if (d / "_studio" / "shoots.json").exists()]
        except Exception:  # noqa: BLE001
            pass
    seen, uniq = set(), []
    for n in out:
        if place_key(n) not in seen:   # on a PC, one folder written two ways is still one folder
            seen.add(place_key(n))
            uniq.append(n)
    return uniq


def add_manual(q, name, when=None, shot=None, folder=None):
    due, how = due_date(when) if when else (None, None)
    shot = date.fromisoformat(shot).isoformat() if shot else None
    entry = {"id": new_id(q, name, shot), "name": " ".join(name.split()), "shot": shot, "due": due, "count": None,
             "folder": folder, "studio": None, "shoot": None, "thumbs": [], "status": "waiting",
             "added": datetime.now().isoformat(timespec="seconds")}
    if how:
        note_pick(q, how)
    place(q, entry)
    return entry


def add_list(q, names):
    """A whole editing list at once (Dustin, Oct 31: a student keeps hers as a checklist in Apple Notes,
    twenty first names in a row). Each line is a name, in their order; a line may end with a date after a
    colon ("Toni: 2026-11-07", or 1w/2w/3w). Undated shoots keep that order below any dated ones (the
    page's rule: soonest due on top). The same name twice makes two shoots; the caller says so."""
    added = []
    for raw in names:
        raw = " ".join(str(raw).split()).strip(" -*\u2022\u25cb\u25cf\u2610\u2611")
        if not raw:
            continue
        name, when = raw, None
        if ":" in raw:
            a, b = raw.rsplit(":", 1)
            if b.strip() and due_date(b.strip(), _quiet=True)[0]:
                name, when = a.strip(), b.strip()
        if not name:
            continue
        seen = [s for s in q["shoots"] if s["name"].lower() == name.lower()]
        entry = add_manual(q, name, when)
        entry["dup_of"] = len(seen)  # how many of this name were already there (reported, not stored for long)
        added.append(entry)
    return added


# ---------- words ----------

def nice_day(iso):
    d = date.fromisoformat(iso)
    return d.strftime("%a %b ") + str(d.day)


def due_words(iso):
    if not iso:
        return "no due date"
    n = (date.fromisoformat(iso) - today()).days
    if n < 0:
        return f"{-n} day{'s' if n != -1 else ''} late"
    if n == 0:
        return "due today"
    if n == 1:
        return "due tomorrow"
    if n <= 7:
        return f"due in {n} days"
    return "due " + nice_day(iso)


def heads_up(q):
    """Waiting shoots that are late or due within three days."""
    out = []
    for s in waiting(q):
        if not s.get("due"):
            continue
        n = (date.fromisoformat(s["due"]) - today()).days
        if n <= HEADS_UP_DAYS:
            out.append((n, s))
    return sorted(out, key=lambda t: t[0])


def options(q):
    order = sorted(DUE_CHOICES, key=lambda k: (-q["picks"].get(k, 0), k))
    return [DUE_CHOICES[k][0] for k in order]


# ---------- the page ----------

# The page's look: the home page's (home.HOME_LOOK), value for value, in ONE block (Nicole's v35 section 9; Dustin,
# Dec 1: Helvetica on these pages). A restyle is an edit here. tests/edit_queue_v35_check.py holds every name the
# two share to the same value. The last line is this page's own: the darker orange under the pointer, and the green
# of a delivered row. Nothing on the page is red (her "calm due words ... no red"): --late is carried, never used.
LOOK = r"""
:root{--accent:#D9603A;--cream:#EDEAE4;--paper:#F5F3EF;--tan:#DED8CD;--ink:#111;--ink-2:#6E6A64;--line:rgba(17,17,17,.14);
--placeholder:#D3CDC4;--late:#B3402A;
--coral:#D9603A;--coral-2:#D9603A;--coral-l:#E2DED6;--sand-l:#E2DED6;
--sans:"Helvetica Neue",Helvetica,Arial,sans-serif;--ease:cubic-bezier(.2,.7,.2,1);--corner:2px;
--accent-dark:#c4532f;--ok:#2f7d57;--ok-l:#eef6f0}
"""

# Her words (v35 section 8 and mock-ups/editing-queue.html, whole; the last block is hers from v26 and v28, for the
# parts of the page her v35 mock-up does not draw). {name}, {day}, {n}, {k} are filled in by the page, as text.
WORDS = {
    "title": "My editing queue",
    "h1": "My editing <em>queue</em>",
    "home": "← Home",
    "sub": "{n} {shoots} to edit · Next up: ",
    "sub_none": "All caught up.",
    "add": "+ Add a shoot",
    "how": "Soonest due date on top. Drag a shoot to move it. Check it off when the gallery is delivered.",
    "grip": "Drag to move",
    "no_date": "No date",
    "no_due": "No due date",
    "was_due": "Was due {day}",
    "due_today": "Due today",
    "due_in": "Due {day} · in {k} {days}",
    "shot": "Shot {day}",
    "open": "Open this folder",
    "set_due": "Set a due date",
    "change_due": "Change due date",
    "save": "Save",
    "cancel": "Cancel",
    "more": "More",
    "out": "Take out of my queue",
    "undue": "Remove the due date",
    "check_title": "Delivered",
    "check_aria": "Mark {name} delivered",
    "done_b": "✓ {name} is delivered.",
    "done_rest": "Nice work.",
    "posts": "Make posts from this shoot",
    "later": "Later",
    "empty": "Nothing to edit right now. Enjoy it.",
    "notq_h": "Not in your queue",                      # her v35 page's (page_html_v35) only: the live page says Uploaded shoots
    "notq_p": "Shoots you've backed up that aren't client galleries to edit, or not yet.",
    "add_to": "+ Add to my queue",
    "delivered": "Delivered",
    "archived": "Archived",
    "delivered_on": "Delivered {day}",
    "nothing_archived": "Nothing archived.",
    "pop_h": "Add a shoot to <em>your queue</em>",
    "pop_p": "Pick a shoot you've backed up. You can set its due date next.",
    "pop_none": "Every shoot you've backed up is already in your queue.",
    "close": "Close",
    "toast_due": "Due {day}",
    "toast_out": "{name} is out of your queue. It's under Not in your queue.",     # her v35 page's only (page_html_v35)
    "toast_in": "{name} is in your queue. Set a due date when you know it.",
    "toast_dated": "That one has a due date, so it stays in date order. Remove its date to move it freely.",
    # hers from v26 (Delivered and Archived) and v28 (the preview), still on the page
    "toast_delivered": "{name}: delivered, moved to Delivered below",
    "requeue": "Put back in my editing queue",
    "store": "Archive",
    "sure": "Are you sure you want to archive this?",
    "sure_yes": "Yes, archive it",
    "unstore": "Bring it back",
    "toast_stored": "Archived. You can bring it back any time.",
    "toast_unstored": "Back in Delivered.",
    "toast_requeued": "Back in your editing queue. No due date yet.",
    "nothing_delivered": "Nothing delivered yet. Press the check mark on a shoot once its gallery is delivered.",
    "preview": "That was a preview. Nothing changed.",
    "search": "Search your shoots",                 # her v30 Create box's words, for the same thing
    "offline": "This is a saved copy. Ask the Assistant to “pull up my queue” to check things off and change dates.",
    "offline_save": "Open the queue through the Assistant to save changes",
    "offline_open": "Ask the Assistant to “show my shoots” to open folders from here",
    # hers from v36 (Dec 1, sections 7 and 15): Rename, only the name shown in the queue
    "rename": "Rename",
    "renamed": "Renamed. Your folder keeps its name.",
    "rename_label": "Name in your queue",
}

# Ours, every one a draft for Dustin and Nicole: where her pack has no line. Never a path in any of them.
OUR_WORDS = {
    "stale": "This shoot was changed somewhere else. Here's the newest.",
    "not_saved": "That did not save. Try again.",
    "cant_open": "Could not open that folder.",
    "moved_up": "Moved up. New due date?",
    "moved_down": "Moved down. New due date?",
    "keep": "Keep {day}",
    "keep_none": "Keep no due date",
    "pick": "Pick a date",
    "toast_undated": "{name} has no due date, so it stays below the shoots that have one.",
    # after Rename, when another shoot already reads the same (its own name or its shown name): said after her
    # "Renamed." line, so they know two shoots now look alike in the queue (ours; the chat says it too)
    "rename_alike": "Another shoot is called {name} too, so the two read alike here.",
    "due_label": "Due date for {name}",
    "see_all": "See all {n}",
    "no_match": "No shoot by that name.",
    "by_name": "Not one you've backed up? Add it by name:",
    "by_name_box": "Client or shoot name",
    "by_name_go": "Add to my queue",
    "by_name_cant": "Could not add it. Try again.",
    "by_name_offline": "This is a saved copy. Ask the Assistant to pull up your queue, then add it there.",
    "more_for": "More for {name}",
    "delivered_look": "Delivered",
    "posts_looking": "Looking for your edited photos from {name}…",
    "posts_made": "Found {n} edited {photos} from {name}. Opening its post kit…",
    "posts_there": "{name} already has a post kit. Opening it…",
    "posts_none": ("I couldn't find edited photos from {name} yet. Export them the way you always do, then press "
                   "Make posts from this shoot again. Or choose the photos yourself."),
    "posts_nobackup": "{name} was added by name, so there are no backed-up photos to match its edits to. Choose its finished photos yourself.",
    "posts_unplugged": "This one's on {drive}. Plug it in to make its posts.",
    "posts_gone": "I can't find the backup {name} came from, so I can't look for its edits. Choose its finished photos yourself.",
    "posts_taken": ("There's already a folder called “{folder}” with your post kits that isn't a post kit, so I left it "
                    "alone. Choose the photos yourself and give the post kit another name."),
    "posts_slow": "That took too long, so I stopped looking. Try again, or choose the photos yourself.",
    "posts_cant": "I couldn't make that post kit just now. Try again in a moment, or choose the photos yourself.",
    "posts_busy": "Still looking for another shoot's photos. Try again in a little while.",
    "posts_no_page": "Its post kit is ready. I couldn't open it just now: go to Home, then Post kits.",
    "posts_offline": "Open the queue through the Assistant to make posts from here",
    "choose": "Choose the photos myself",
    "cant_go": "I couldn't open that just now. Go to Home, then Post kits.",
}

NOT_IN_MOST = 8          # her v35 page's "Not in your queue" shows this many (two rows), newest first, then "See all N" (ours)
ADD_SEARCH_FROM = 7      # the + Add a shoot box gets its search from this many shoots (as her v30 Create box)
ADD_BY_NAME = True       # the box also takes a shoot by name alone (Dustin, Oct 31: a list kept in Notes); ours
CONFETTI = 34            # her v28 count, kept: a small burst from the check circle when a row turns green

CSS = r"""
html{-webkit-text-size-adjust:100%;background:var(--cream)}
body{margin:0;min-height:100vh;background:var(--cream);color:var(--ink);font:400 15px/1.45 var(--sans);letter-spacing:-.01em;-webkit-font-smoothing:antialiased}
button,input{font:inherit;letter-spacing:inherit;color:inherit}
[hidden]{display:none!important}
.wrap{max-width:1100px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 64px}
.bar{display:flex;align-items:center;gap:14px;min-height:52px;border-bottom:1px solid var(--ink)}
.brand{margin-right:auto;white-space:nowrap;min-width:0}
.brand b{font:700 12px/1 var(--sans);color:var(--accent);letter-spacing:.02em;text-transform:uppercase}
.brand small{font:400 12px/1 var(--sans);color:var(--ink-2);margin-left:8px;letter-spacing:0}
.bar .homelink{display:inline;font:400 12px/1 var(--sans);color:var(--ink);background:none;padding:6px 0;border-radius:0;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.bar .homelink:hover{background:none;color:var(--accent)}
.bar .when{font:400 12px/1 var(--sans);color:var(--ink-2);white-space:nowrap}
@media(max-width:560px){.bar .when{display:none}.brand small{display:none}}
.lnk{background:none;border:0;padding:0;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.lnk:hover{color:var(--accent)}
.btn{border:1px solid var(--ink);background:#fff;padding:9px 12px;font:700 12.5px/1 var(--sans);cursor:pointer;white-space:nowrap;border-radius:0}
.btn:hover{background:var(--ink);color:#fff}
.btn.solid{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.solid:hover{background:var(--accent-dark);border-color:var(--accent-dark)}
.btn:disabled{opacity:.5;cursor:default}
.head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:34px 0 0}
h1{margin:0;font:700 clamp(28px,3vw,40px)/1.05 var(--sans);letter-spacing:-.01em}
h1 em{font-style:normal;color:var(--accent)}
.sub{margin:6px 0 0;color:var(--ink-2);font-size:15px;min-height:1.45em}
.sub b{color:var(--ink);font-style:normal;overflow-wrap:anywhere}
.new{display:inline-flex;align-items:center;gap:6px;background:var(--accent);color:#fff;border:0;padding:13px 18px;font:700 15px/1 var(--sans);cursor:pointer;border-radius:0}
.new:hover{background:var(--accent-dark)}
.how{margin:10px 0 0;font-size:13.5px;color:var(--ink-2)}
.offline{margin:10px 0 0;font-size:13.5px;color:var(--ink);background:var(--paper);padding:8px 12px}

/* the queue: rows led by the due date */
.queue{margin:24px 0 0;padding:0;list-style:none;border-top:1px solid var(--ink)}
.row{display:grid;grid-template-columns:22px 92px 120px minmax(0,1fr) auto 44px;gap:6px 16px;align-items:center;padding:14px 0;border-bottom:1px solid var(--line);background:var(--cream)}
.row.dragging{opacity:.4}
.row.over-top{box-shadow:inset 0 3px 0 var(--accent)}.row.over-bottom{box-shadow:inset 0 -3px 0 var(--accent)}
.grip{cursor:grab;color:#a39d94;font-size:16px;text-align:center;user-select:none;letter-spacing:-2px}
.grip:active{cursor:grabbing}.grip.off{cursor:default}
.date{background:var(--paper);height:72px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;line-height:1}
.date b{font:700 26px/1 var(--sans);letter-spacing:-.01em}
.date small{font:700 11px/1 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--accent);margin-bottom:5px}
.date.none{background:none;border:1.5px dashed #bdb7ae}
.date.none span{font-size:12px;color:var(--ink-2)}
.date.late small{color:var(--ink)}
.fan{position:relative;height:72px}
.fan span{position:absolute;top:6px;width:58px;height:60px;background:var(--placeholder);border:3px solid #fff;box-shadow:0 4px 10px -6px rgba(0,0,0,.5);overflow:hidden}
.fan img{width:100%;height:100%;object-fit:cover;display:block}
.fan span:nth-child(1){left:0;transform:rotate(-7deg)}
.fan span:nth-child(2){left:28px;transform:rotate(2deg);z-index:1}
.fan span:nth-child(3){left:56px;transform:rotate(8deg)}
.fan.one span:nth-child(1){transform:rotate(-4deg)}
.who{min-width:0}
.who .name{display:block;font:700 17px/1.2 var(--sans);overflow-wrap:anywhere}
.who small{display:block;font-size:13px;color:var(--ink-2);margin-top:3px}
.who .due{display:block;font-size:13px;margin-top:3px}
.who .due.none{color:var(--ink-2)}
.who .due.late{font-weight:700}
.acts{display:flex;gap:6px;align-items:center;flex-wrap:wrap;justify-content:flex-end}
.pick{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.pick input,.ask input[type=date]{font:400 13px/1 var(--sans);padding:7px 8px;border:1px solid var(--ink-2);background:#fff;border-radius:0}
.more{position:relative;display:inline-block}
.more>.dots{width:32px;height:32px;border:0;background:none;cursor:pointer;font:700 16px/1 var(--sans);padding:0}
.more>.dots:hover{color:var(--accent)}
.menu{position:absolute;right:0;top:34px;z-index:5;background:#fff;border:1px solid var(--ink);min-width:210px;display:none}
.menu.on{display:block}
.menu button{display:block;width:100%;text-align:left;border:0;background:none;padding:10px 12px;cursor:pointer;font-size:14px}
.menu button:hover{background:var(--cream)}
.check{width:36px;height:36px;border-radius:50%;border:1.5px solid var(--ink);background:#fff;cursor:pointer;font-size:16px;line-height:1;color:transparent;display:grid;place-items:center;padding:0;justify-self:center}
button.check:hover{color:var(--ink-2)}
.row.sending .check{color:var(--ink-2)}
.row.done{background:var(--ok-l)}
.row.done .check{background:var(--ok);border-color:var(--ok);color:#fff;cursor:default}
.donemsg{grid-column:3/6;display:flex;gap:8px 12px;align-items:center;flex-wrap:wrap;font-size:14px;min-width:0}
.donemsg>span{overflow-wrap:anywhere;min-width:0}
.donemsg b{color:var(--ok)}
.pnote{flex-basis:100%;margin:0;font-size:13px;color:var(--ink);overflow-wrap:anywhere}
.pnote:empty{display:none}
.pnote .choose{margin-left:8px}
.rnote{grid-column:4/-1;margin:0;font-size:13px;color:var(--ink-2);text-align:right;overflow-wrap:anywhere}
.rnote:empty{display:none}
.ask{grid-column:2/-1;display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;background:var(--paper);padding:10px 12px;font-size:14px}
.ask b{font-weight:700}
.ask .when{display:inline-flex;gap:6px;align-items:center}
.empty{padding:22px 0;color:var(--ink-2);list-style:none}
.confetti{position:fixed;border-radius:2px;z-index:9999;pointer-events:none}

/* below the queue */
.sec{margin-top:36px}
.sec h2{margin:0;font:700 18px/1.2 var(--sans);display:flex;align-items:baseline;gap:10px}
.sec h2 small{font:400 13px/1 var(--sans);color:var(--ink-2)}
.sec p{margin:6px 0 0;font-size:13.5px;color:var(--ink-2)}
.mini{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:12px 0 0;padding:0;list-style:none}
@media(max-width:860px){.mini{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:480px){.mini{grid-template-columns:minmax(0,1fr)}}
.mc{background:var(--paper);padding:10px;display:flex;gap:10px;align-items:flex-start;min-width:0}
.mc .th{width:52px;height:52px;flex:none;background:var(--placeholder);overflow:hidden;display:block}
.mc .th img{width:100%;height:100%;object-fit:cover;display:block}
.mc>div{min-width:0;flex:1}
.mc .name{display:block;font-size:14px;font-weight:700;overflow-wrap:anywhere}
.mc small{display:block;font-size:12px;color:var(--ink-2)}
.mc .macts{display:flex;flex-wrap:wrap;gap:2px 10px;align-items:center;margin-top:4px}
.mc .lnk{font-size:12.5px;text-align:left}
.mc .more>.dots{width:24px;height:22px}
.mc .menu{top:24px;right:auto;left:0}
.mc .pnote{margin-top:6px;font-size:12.5px}
.mc .pnote .choose{margin:6px 0 0;display:block}
.sure{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;margin-top:8px;font-size:12.5px}
.sure b{font-weight:700;flex-basis:100%}
.listnote{margin:10px 0 0;font-size:13.5px;color:var(--ink-2);list-style:none;grid-column:1/-1}
.seeall{margin-top:10px;font-size:13px}
details.fold{margin-top:22px;border-top:1px solid var(--line);padding-top:12px}
details.fold>summary{cursor:pointer;font:700 15px/1.2 var(--sans);list-style:none}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary::after{content:' +';color:var(--accent)}
details.fold[open]>summary::after{content:' \2013'}
details.fold>summary:focus-visible,.btn:focus-visible,.lnk:focus-visible,.check:focus-visible,.dots:focus-visible,.new:focus-visible{outline:2px solid var(--accent);outline-offset:2px}

/* + Add a shoot */
.pop{position:fixed;inset:0;z-index:20;background:rgba(17,17,17,.45);display:none;place-items:center;padding:16px}
.pop.on{display:grid}
.box{width:min(560px,100%);max-height:86vh;overflow:auto;background:var(--paper);padding:clamp(18px,3vw,26px)}
.box h2{margin:0;font:700 24px/1.1 var(--sans);letter-spacing:-.01em}
.box h2 em{font-style:normal;color:var(--accent)}
.box .x{float:right;border:0;background:none;font-size:22px;line-height:1;cursor:pointer;padding:0 0 0 10px}
.box p{margin:8px 0 14px;font-size:14px;color:var(--ink-2)}
.box ul{margin:0;padding:0;list-style:none}
.box .mc{background:#fff;margin-top:6px}
.box .find{display:block;width:100%;margin:0 0 8px;padding:9px 10px;border:1px solid var(--ink-2);background:#fff;font-size:14px;border-radius:0}
.byname{margin-top:18px;padding-top:14px;border-top:1px solid var(--line)}
.byname label{display:block;font-size:13.5px;color:var(--ink-2);margin-bottom:8px}
.byname .line{display:flex;gap:6px;flex-wrap:wrap}
.byname input{flex:1 1 12em;min-width:0;padding:9px 10px;border:1px solid var(--ink-2);background:#fff;font-size:14px;border-radius:0}
.byname .added{margin:8px 0 0;font-size:13px;color:var(--ink);min-height:1em}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:11px 16px;font-size:14px;opacity:0;transition:.25s;z-index:30;pointer-events:none;max-width:calc(100% - 32px)}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
@media(max-width:760px){.row{grid-template-columns:18px 72px minmax(0,1fr) 40px}.fan{display:none}
 .grip{grid-column:1;grid-row:1}.date{grid-column:2;grid-row:1;height:60px}.date b{font-size:20px}.who{grid-column:3;grid-row:1}.check{grid-column:4;grid-row:1}
 .acts{grid-column:2/-1;grid-row:2;justify-content:flex-start}.rnote{grid-column:2/-1;grid-row:3;text-align:left}.ask{grid-row:4}
 .donemsg{grid-column:3;grid-row:1}.menu{right:auto;left:0}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""

SCRIPT = r"""
const LIVE = location.protocol.startsWith('http');
let Q = JSON.parse(document.getElementById('data').textContent);
const W = JSON.parse(document.getElementById('words').textContent);
const $ = s => document.querySelector(s);
const TODAY = new Date(Q.today + 'T12:00:00');
const JUST = {};      // shoots marked delivered on this page a moment ago: their green row stays until Make posts or Later
let ALL_NQ = false;   // "See all N" was pressed under Not in your queue (her v35 page)
function at(iso){return new Date(iso + 'T12:00:00')}
function days(iso){return Math.round((at(iso) - TODAY) / 864e5)}
function day(iso, o){return at(iso).toLocaleDateString('en-US', o || {month:'short', day:'numeric'})}
function nice(iso){return day(iso, {weekday:'short', month:'short', day:'numeric'})}
function fill(t, o){return String(t).replace(/\{(\w+)\}/g, (m, k) => (o && o[k] != null) ? o[k] : '')}
function esc(s){return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function toast(t){const el = $('#toast');el.textContent = t;el.classList.add('on');clearTimeout(el._t);el._t = setTimeout(() => el.classList.remove('on'), 2600)}
function calm(){ return matchMedia('(prefers-reduced-motion: reduce)').matches }
// an animation's end, or a little after it should have ended: a page that is not in front may never play it,
// and nothing here may wait on one for ever
function played(a, ms){ return Promise.race([a.finished.catch(() => {}), new Promise(r => setTimeout(r, ms + 500))]) }
async function send(body){
  if(!LIVE){toast(W.offline_save);return false}
  try{const r = await fetch('/queue', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
      // 409: the shoot is somewhere else than this page thought (changed in the chat, or in another window):
      // nothing was changed, the answer is the newest lists, and the page shows them
      if(r.status == 409){ Q = await r.json(); render(); toast(W.stale); return false }
      if(!r.ok) throw 0; Q = await r.json(); return true}
  catch(e){toast(W.not_saved);return false}
}
function dueWords(s){
  if(!s.due) return `<span class="due none">${esc(W.no_due)}</span>`;
  const k = days(s.due);
  if(k < 0) return `<span class="due late">${esc(fill(W.was_due, {day:day(s.due)}))}</span>`;
  if(k == 0) return `<span class="due">${esc(W.due_today)}</span>`;
  return `<span class="due">${esc(fill(W.due_in, {day:nice(s.due), k:k, days:k == 1 ? 'day' : 'days'}))}</span>`;
}
function dateBlock(s){
  if(!s.due) return `<div class="date none"><span>${esc(W.no_date)}</span></div>`;
  return `<div class="date${days(s.due) < 0 ? ' late' : ''}"><small>${esc(day(s.due, {month:'short'}))}</small><b>${at(s.due).getDate()}</b></div>`;
}
// three photos fanned, or one: never empty squares beside a single photo (and one quiet square with none at all)
function fan(s){
  const t = s.thumbs || [], ims = t.length >= 3 ? t.slice(0, 3) : t.slice(0, 1);
  return `<div class="fan pics${ims.length == 3 ? '' : ' one'}">${ims.length ? ims.map(u => `<span><img src="${esc(u)}" alt="" loading="lazy"></span>`).join('') : '<span></span>'}</div>`;
}
function shotLine(s){
  return [s.shot ? fill(W.shot, {day:day(s.shot, {month:'short', day:'numeric', year:'numeric'})}) : '', s.count_words || ''].filter(Boolean).join(' · ');
}
function closeMenus(but){ document.querySelectorAll('.menu.on').forEach(m => { if(m !== but){ m.classList.remove('on'); const d = m.parentNode.querySelector('.dots'); if(d) d.setAttribute('aria-expanded', 'false') } }) }
function wireMenu(root){
  const dots = root.querySelector('.dots'), menu = root.querySelector('.menu'); if(!dots) return;
  dots.onclick = e => { e.stopPropagation(); closeMenus(menu); const on = menu.classList.toggle('on'); dots.setAttribute('aria-expanded', on ? 'true' : 'false') };
}
function row(s){
  const li = document.createElement('li'); li.className = 'card row'; li.dataset.id = s.id; li.draggable = true;
  const shot = shotLine(s);
  li.innerHTML = `<span class="grip" title="${esc(W.grip)}">&#8942;&#8942;</span>${dateBlock(s)}${fan(s)}
    <div class="who"><b class="name">${esc(s.name)}</b>${shot ? `<small>${esc(shot)}</small>` : ''}${dueWords(s)}</div>
    <div class="acts">${s.has_folder ? `<button class="btn open-folder" type="button">${esc(W.open)}</button>` : ''}
      <button class="btn setdue" type="button">${esc(s.due ? W.change_due : W.set_due)}</button>
      <span class="pick" hidden><input type="date" min="${esc(Q.today)}" value="${esc(s.due || '')}" aria-label="${esc(fill(W.due_label, {name:s.name}))}"><button class="btn solid save" type="button">${esc(W.save)}</button><button class="lnk cancel" type="button">${esc(W.cancel)}</button></span>
      <span class="more"><button type="button" class="dots" aria-label="${esc(fill(W.more_for, {name:s.name}))}" aria-expanded="false" title="${esc(W.more)}">&#8943;</button><span class="menu"><button type="button" class="unq">${esc(W.out)}</button>${s.due ? `<button type="button" class="undue">${esc(W.undue)}</button>` : ''}</span></span></div>
    <button class="check" type="button" title="${esc(W.check_title)}" aria-label="${esc(fill(W.check_aria, {name:s.name}))}">&#10003;</button>
    <p class="rnote" aria-live="polite"></p>`;
  const q = sel => li.querySelector(sel), pick = q('.pick'), input = q('.pick input');
  if(q('.open-folder')) q('.open-folder').onclick = () => openFolder(s.id, q('.rnote'));
  // Set a due date / Change due date: a date and Save open right in the row
  q('.setdue').onclick = () => { q('.setdue').hidden = true; pick.hidden = false; input.focus(); try{ input.showPicker() }catch(e){} };
  q('.cancel').onclick = () => { pick.hidden = true; q('.setdue').hidden = false; input.value = s.due || '' };
  q('.save').onclick = async () => { const v = input.value; if(!v) { input.focus(); return }
    if(v == s.due){ q('.cancel').onclick(); return }
    if(await send({action:'due', id:s.id, due:v})){ render(); toast(fill(W.toast_due, {day:day(v, {weekday:'long', month:'long', day:'numeric'})})) } };
  input.onkeydown = e => { if(e.key == 'Enter'){ e.preventDefault(); q('.save').onclick() } if(e.key == 'Escape'){ e.stopPropagation(); q('.cancel').onclick() } };
  wireMenu(li);
  // Take out of my queue: not a client gallery after all; it goes back to the uploaded shoots ("Not in your queue" on this v35 page only), no date
  q('.unq').onclick = async () => { if(await send({action:'unqueue', id:s.id})){ render(); toast(fill(W.toast_out, {name:s.name})) } };
  // Remove the due date: still in the queue, below the dated ones (the date it had is kept in the record)
  if(q('.undue')) q('.undue').onclick = async () => { if(await send({action:'undue', id:s.id})) render() };
  q('.check').onclick = () => finish(li, s);
  return li;
}
// A shoot just marked delivered: its row turns green, with her line and the two ways on. Its name is put in as text.
function doneRow(s, preview){
  const li = document.createElement('li'); li.className = 'card row done'; li.dataset.id = s.id;
  li.innerHTML = `<span class="grip off" aria-hidden="true"></span>${dateBlock(s)}
    <div class="donemsg"><span><b class="name"></b> ${esc(W.done_rest)}</span>
      <button class="btn solid posts" type="button">${esc(W.posts)}</button><button class="lnk later" type="button">${esc(W.later)}</button>
      <p class="pnote" aria-live="polite"></p></div>
    <span class="check on" role="img" aria-label="${esc(W.delivered_look)}">&#10003;</span>`;
  li.querySelector('.name').textContent = fill(W.done_b, {name:s.name});
  const posts = li.querySelector('.posts'), later = li.querySelector('.later');
  if(preview){ posts.disabled = true; later.disabled = true; return li }   // ?try=delivered: nothing here can send
  posts.onclick = () => makePosts(s, posts, li.querySelector('.pnote'));
  later.onclick = () => { delete JUST[s.id]; render(); toast(fill(W.toast_delivered, {name:s.name})) };
  return li;
}
function render(order){
  // order: ids to show while a moved shoot waits for its new due date (nothing is saved until a date is picked)
  const w = order ? order.map(id => Q.waiting.find(s => s.id == id)).filter(Boolean) : Q.waiting, list = $('#list'), first = Q.waiting[0];
  const n = Q.waiting.length;
  $('#sub').innerHTML = n ? esc(fill(W.sub, {n:n, shoots:n == 1 ? 'shoot' : 'shoots'})) + `<b>${esc(first.name)}</b>` : esc(W.sub_none);
  const rows = w.map(s => row(s));
  Object.keys(JUST).sort((a, b) => JUST[a].at - JUST[b].at).forEach(id => {
    const d = (Q.delivered || []).find(x => x.id == id);
    if(!d){ delete JUST[id]; return }                      // put back, archived or changed somewhere else meanwhile
    rows.splice(Math.min(JUST[id].at, rows.length), 0, doneRow(d, JUST[id].preview)) });
  list.replaceChildren(...rows);
  if(!rows.length) list.innerHTML = `<li class="empty">${esc(W.empty)}</li>`;
  renderBelow();
  // The first time the page opens, the rows deal in and their pictures fan in (Nicole, v28). Only drawn: nothing
  // waits on it, a press lands on a row that is still arriving, and it is skipped when the computer is set to
  // reduce motion. The stagger stops growing after the eighth row.
  if(!render.dealt && !order){ render.dealt = true;
    if(!calm()) [...list.querySelectorAll('.card')].forEach((c, i) => { const d = Math.min(i, DEAL_STEPS) * 90;
      c.animate([{opacity:0, transform:'translateY(26px) scale(.97)'},{opacity:1, transform:'none'}],{duration:520, delay:120 + d, easing:'cubic-bezier(.2,.8,.2,1)', fill:'backwards'});
      c.querySelectorAll('.pics span').forEach((p, j) => p.animate([{opacity:0, transform:`translateX(${-18 - j*10}px) rotate(${-6 + j*3}deg)`},{opacity:1}],{duration:480, delay:260 + d + j*60, easing:'cubic-bezier(.2,.8,.2,1)', fill:'backwards'})) }) }
}
const DEAL_STEPS = 8;
function mini(s, kind){
  const t = (s.thumbs || [])[0];
  const when = (kind == 'notq') ? (s.shot ? fill(W.shot, {day:day(s.shot, {month:'short', day:'numeric', year:'numeric'})}) : '')
    : (s.finished_at ? fill(W.delivered_on, {day:day(s.finished_at.slice(0, 10))}) : '');
  const meta = [when, s.count_words || ''].filter(Boolean).join(' · ');
  let acts = '';
  if(kind == 'notq') acts = `<button class="lnk requeue addq" type="button">${esc(W.add_to)}</button>`;
  if(kind == 'del') acts = `<button class="lnk mk" type="button">${esc(W.posts)}</button>
    <span class="more"><button type="button" class="dots" aria-label="${esc(fill(W.more_for, {name:s.name}))}" aria-expanded="false" title="${esc(W.more)}">&#8943;</button><span class="menu">${s.has_folder ? `<button type="button" class="open-folder">${esc(W.open)}</button>` : ''}<button type="button" class="requeue">${esc(W.requeue)}</button><button type="button" class="store">${esc(W.store)}</button></span></span>`;
  if(kind == 'sto') acts = `<button class="lnk unstore" type="button">${esc(W.unstore)}</button>${s.has_folder ? `<button class="lnk open-folder" type="button">${esc(W.open)}</button>` : ''}`;
  const li = document.createElement('li'); li.className = 'mc acard'; li.dataset.id = s.id;
  li.innerHTML = `<span class="th">${t ? `<img src="${esc(t)}" alt="" loading="lazy">` : ''}</span><div><b class="name">${esc(s.name)}</b>${meta ? `<small>${esc(meta)}</small>` : ''}
    <div class="macts">${acts}</div><p class="pnote" aria-live="polite"></p></div>`;
  const q = sel => li.querySelector(sel), note = q('.pnote');
  wireMenu(li);
  if(q('.open-folder')) q('.open-folder').onclick = () => { closeMenus(); openFolder(s.id, note) };
  if(q('.addq')) q('.addq').onclick = () => addToQueue(s);
  if(q('.mk')) q('.mk').onclick = () => makePosts(s, q('.mk'), note);
  if(kind == 'del'){
    q('.requeue').onclick = async () => { closeMenus(); if(await send({action:'requeue', id:s.id})){ render(); toast(W.toast_requeued); window.scrollTo({top:0, behavior:calm() ? 'auto' : 'smooth'}) } };
    // Archive asks first, right in the card
    q('.store').onclick = () => { closeMenus(); if(li.querySelector('.sure')) return;
      const box = document.createElement('div'); box.className = 'sure';
      box.innerHTML = `<b>${esc(W.sure)}</b><button class="btn yes" type="button">${esc(W.sure_yes)}</button><button class="lnk no" type="button">${esc(W.cancel)}</button>`;
      li.querySelector('div').appendChild(box);
      box.querySelector('.no').onclick = () => box.remove();
      box.querySelector('.yes').onclick = async () => { if(await send({action:'store', id:s.id})){ render(); toast(W.toast_stored) } } } }
  if(q('.unstore')) q('.unstore').onclick = async () => { if(await send({action:'unstore', id:s.id})){ render(); $('#delivered').open = true; toast(W.toast_unstored) } };
  return li;
}
async function addToQueue(s){
  if(await send({action:'requeue', id:s.id})){ closePop(); render(); toast(fill(W.toast_in, {name:s.name})) }
}
function renderBelow(){
  const a = Q.archive || [], box = $('#alist');
  $('#nqN').textContent = `(${a.length})`;
  const shown = ALL_NQ ? a : a.slice(0, NOT_IN_MOST);
  box.replaceChildren(...shown.map(s => mini(s, 'notq')));
  const all = $('#allnq'); all.hidden = a.length <= shown.length; all.textContent = fill(W.see_all, {n:a.length});
  // just-delivered shoots are still on their green row above: they join Delivered when it lets go (Later)
  const d = (Q.delivered || []).filter(s => !JUST[s.id] || JUST[s.id].preview), st = Q.stored || [];
  $('#dtitle').textContent = `${W.delivered} (${d.length})`; $('#stitle').textContent = `${W.archived} (${st.length})`;
  $('#dlist').replaceChildren(...d.map(s => mini(s, 'del')));
  if(!d.length) $('#dlist').innerHTML = `<li class="listnote">${esc(W.nothing_delivered)}</li>`;
  $('#slist').replaceChildren(...st.map(s => mini(s, 'sto')));
  if(!st.length) $('#slist').innerHTML = `<li class="listnote">${esc(W.nothing_archived)}</li>`;
  if($('#pop').classList.contains('on')) fillPop();
}
// A link to one of the Assistant's other pages (the post kits, Home): this server is asked where it is, and
// starts that page server if it is not running (after the computer was restarted, say). Never a dead link.
async function goTo(route, fallback){
  if(!LIVE){ if(fallback) location.href = fallback; else toast(W.posts_offline); return }
  try{ const r = await fetch(route); const j = await r.json(); if(j.url){ location.href = j.url; return } }catch(e){}
  if(fallback) location.href = fallback; else toast(W.cant_go);
}
// What a press on Open this folder did is said right by the button, never a path
async function openFolder(id, note){
  const tell = t => { if(note){ note.textContent = t } else toast(t) };
  if(!LIVE){ tell(W.offline_open); return }
  try{const r = await fetch('/open?id=' + encodeURIComponent(id)); const j = await r.json(); tell(j.words)}
  catch(e){ tell(W.cant_open) }
}
// Make posts from this shoot (Nicole, v35): the Assistant looks for the shoot's edited photos, makes its post
// kit and opens it. When it can't, it says why in plain words, with the way forward right there.
async function makePosts(s, btn, note){
  if(btn.disabled) return;
  if(!LIVE){ note.textContent = W.posts_offline; return }
  btn.disabled = true; note.textContent = fill(W.posts_looking, {name:s.name});
  let j = null;
  try{ const r = await fetch('/queue', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action:'posts', id:s.id})});
       if(r.status == 409){ Q = await r.json(); delete JUST[s.id]; render(); toast(W.stale); return }
       if(r.ok) j = await r.json() }catch(e){}
  btn.disabled = false;
  const p = j && j.posts;
  if(!p){ note.textContent = W.posts_cant; return }
  note.textContent = p.words;
  if(p.url){ location.href = p.url; return }
  if(p.choose){ const b = document.createElement('button'); b.type = 'button'; b.className = 'btn choose'; b.textContent = W.choose;
    b.onclick = () => newKitBox(s); note.appendChild(b) }
}
// Choosing the photos by hand: the + New post kit box (new_kit_box.py's open_new_kit_box). The box lives on the
// Assistant's page server, which is not this page's, so this goes to the post kits page with the box already
// open (/make-posts#new: post_kits.py opens it by itself).
async function newKitBox(s){
  if(!LIVE){ toast(W.cant_go); return }
  try{ const r = await fetch('/make-posts-url'); const j = await r.json();
       if(j.url && /^http:\/\/(127\.0\.0\.1|localhost):\d+\/make-posts$/.test(j.url)){ location.href = j.url + '#new'; return } }catch(e){}
  toast(W.cant_go);
}
// The check circle: the save comes first, always. A save that fails shows its line and nothing turns green.
async function finish(li, s){
  if(li.dataset.busy) return;                 // a second press while the first is on its way: one press, one save
  li.dataset.busy = '1'; li.classList.add('sending');
  const was = Math.max(Q.waiting.findIndex(x => x.id == s.id), 0);
  if(!(await send({action:'done', id:s.id}))){ delete li.dataset.busy; li.classList.remove('sending'); return }
  JUST[s.id] = {at:was};
  render();
  celebrate(s.id);
}
function celebrate(id){
  if(calm()) return;
  const li = document.querySelector(`#list .card.done[data-id="${CSS.escape(id)}"]`);
  if(li) confetti(li.querySelector('.check'));
}
function confetti(from){
  if(!from) return;
  const r = from.getBoundingClientRect(), cs = ['#D9603A','#F2CF72','#5EB5A9','#2f7d57','#B9A8F5'];
  for(let k = 0; k < CONFETTI; k++){ const c = document.createElement('i'), a = Math.random()*6.283, d = 70 + Math.random()*150, ms = 1000 + Math.random()*600;
    c.className = 'confetti'; c.setAttribute('aria-hidden', 'true');
    c.style.cssText = `left:${r.left + r.width/2}px;top:${r.top + r.height/2}px;width:${6+Math.random()*5}px;height:${4+Math.random()*4}px;background:${cs[k%cs.length]}`;
    document.body.appendChild(c);
    played(c.animate([{transform:'translate(-50%,-50%) rotate(0)',opacity:1},{transform:`translate(calc(-50% + ${Math.cos(a)*d}px),calc(-50% + ${Math.sin(a)*d + 50}px)) rotate(${Math.random()*540}deg)`,opacity:0}],{duration:ms,easing:'cubic-bezier(.2,.7,.3,1)',fill:'forwards'}), ms).then(() => c.remove()) }
}
// ?try=delivered (Nicole, v28): watch the first shoot turn green without changing anything (for showing people).
// Nothing is sent: this never reaches send(), and the green row's two buttons are switched off; the page draws a
// pretend "after", then draws what is really there again and says so.
function tryDelivered(){
  const s = Q.waiting[0]; if(!s) return;
  const real = Q, pretend = JSON.parse(JSON.stringify(real));
  pretend.waiting = pretend.waiting.filter(x => x.id != s.id);
  pretend.delivered = [Object.assign({}, s, {status:'finished', finished_at:new Date().toISOString()})].concat(pretend.delivered || []);
  Q = pretend; JUST[s.id] = {at:0, preview:true}; render(); celebrate(s.id);
  setTimeout(() => { delete JUST[s.id]; if(Q === pretend){ Q = real; render.dealt = false } render(); toast(W.preview) }, TRY_MS);
}
const TRY_MS = 2600;
// drag to move
let dragId = null;
document.addEventListener('dragstart', e => {const c = e.target.closest && e.target.closest('.card');if(!c || !c.draggable) return;dragId = c.dataset.id;c.classList.add('dragging');e.dataTransfer.effectAllowed = 'move'});
document.addEventListener('dragend', e => {dragId = null;document.querySelectorAll('.card').forEach(c => c.classList.remove('dragging','over-top','over-bottom'))});
document.addEventListener('dragover', e => {const c = e.target.closest && e.target.closest('.card');if(!c || !dragId || c.dataset.id == dragId || c.classList.contains('done')) return;e.preventDefault();
  const r = c.getBoundingClientRect(), top = e.clientY < r.top + r.height / 2;
  document.querySelectorAll('.card').forEach(x => x.classList.remove('over-top','over-bottom'));c.classList.add(top ? 'over-top' : 'over-bottom')});
document.addEventListener('drop', async e => {
  const c = e.target.closest && e.target.closest('.card');if(!c || !dragId || c.dataset.id == dragId || c.classList.contains('done')) return;e.preventDefault();
  const ids = Q.waiting.map(s => s.id), from = ids.indexOf(dragId);
  if(from < 0 || ids.indexOf(c.dataset.id) < 0) return;
  const r = c.getBoundingClientRect(), top = e.clientY < r.top + r.height / 2;
  ids.splice(from, 1);
  let to = ids.indexOf(c.dataset.id) + (top ? 0 : 1);
  ids.splice(to, 0, dragId);
  const moved = Q.waiting.find(s => s.id == dragId);
  const old = Q.waiting.map(s => s.id), now = ids.indexOf(dragId);
  // moved past a deadline that is now out of order? offer the moved shoot a new due date:
  // up past a shoot due sooner (theirs may need to come earlier), or down past one due later (theirs may need to move out)
  const wentUp = Q.waiting.filter(s => old.indexOf(s.id) < from && ids.indexOf(s.id) > now);
  const wentDown = Q.waiting.filter(s => old.indexOf(s.id) > from && ids.indexOf(s.id) < now);
  // the soonest due date is always on top, so a move across another shoot's date only sticks with a new date
  const key = s => s.due || '9999';
  const dir = wentUp.some(s => key(s) < key(moved)) ? 'up'
    : wentDown.some(s => key(s) > key(moved)) ? 'down' : null;
  const id = dragId; dragId = null;
  if(dir){ render(ids); askDue(id, dir); return }   // shown where they dropped it; Keep slides it back
  if(await send({action:'order', ids})) render();
});
// A shoot dragged past another's due date: one line in its row, where it was dropped. Keep slides it back into
// date order (her line says why); a new date, with its own Save, moves it for good.
function askDue(id, dir){
  const s = Q.waiting.find(x => x.id == id);const li = document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);if(!s || !li) return;
  const box = document.createElement('div');box.className = 'ask';
  box.innerHTML = `<b>${esc(dir == 'down' ? W.moved_down : W.moved_up)}</b>
    <button class="lnk keep" type="button">${esc(s.due ? fill(W.keep, {day:nice(s.due)}) : W.keep_none)}</button>
    <button class="btn pickd" type="button">${esc(W.pick)}</button>
    <span class="when" hidden><input type="date" min="${esc(Q.today)}" value="${esc(s.due || '')}" aria-label="${esc(fill(W.due_label, {name:s.name}))}"><button class="btn solid go" type="button" disabled>${esc(W.save)}</button></span>`;
  li.appendChild(box);
  const when = box.querySelector('.when'), input = box.querySelector('input'), go = box.querySelector('.go');
  box.querySelector('.keep').onclick = () => { render(); toast(s.due ? W.toast_dated : fill(W.toast_undated, {name:s.name})) };
  box.querySelector('.pickd').onclick = ev => {
    ev.target.hidden = true; when.hidden = false; input.focus();
    try{ input.showPicker() }catch(e){}   // opens the calendar where the browser allows it
  };
  input.oninput = () => { go.disabled = !input.value || input.value == s.due };
  go.onclick = async () => { const v = input.value; if(v && await send({action:'due', id, due:v})){render();toast(fill(W.toast_due, {day:day(v, {weekday:'long', month:'long', day:'numeric'})}))} };
  li.scrollIntoView({block:'nearest', behavior:calm() ? 'auto' : 'smooth'});
}
// + Add a shoot: pick from the shoots that are not in the queue (and, ours, one by name alone)
let POPF = '';
function fillPop(){
  const a = Q.archive || [], l = $('#plist'), f = POPF.trim().toLowerCase();
  $('#pfind').hidden = a.length < ADD_SEARCH_FROM;
  const hits = f ? a.filter(s => s.name.toLowerCase().includes(f)) : a;
  l.replaceChildren(...hits.map(s => mini(s, 'notq')));
  if(!a.length) l.innerHTML = `<li class="listnote">${esc(W.pop_none)}</li>`;
  else if(!hits.length) l.innerHTML = `<li class="listnote">${esc(W.no_match)}</li>`;
}
let popFrom = null;
function openPop(){ popFrom = document.activeElement; POPF = ''; $('#pfind').value = ''; $('#added').textContent = ''; $('#pop').classList.add('on'); fillPop(); ($('#pfind').hidden ? $('#px') : $('#pfind')).focus() }
function closePop(){ if(!$('#pop').classList.contains('on')) return; $('#pop').classList.remove('on'); if(popFrom && popFrom.isConnected) popFrom.focus() }
$('#addbtn').onclick = openPop;
$('#px').onclick = closePop;
$('#pop').onclick = e => { if(e.target.id === 'pop') closePop() };
$('#pfind').addEventListener('input', e => { POPF = e.target.value; fillPop() });
if($('#addform')) $('#addform').onsubmit = async e => {
  e.preventDefault(); const name = $('#addname').value.trim();
  if(!name){ $('#addname').focus(); return }
  if(!LIVE){ $('#added').textContent = W.by_name_offline; return }
  if(await send({action:'add', name})){ $('#addname').value = ''; closePop(); render(); toast(fill(W.toast_in, {name:name})) }
  else $('#added').textContent = W.by_name_cant;
};
$('#allnq').onclick = () => { ALL_NQ = true; renderBelow() };
document.addEventListener('click', e => { if(!(e.target.closest && e.target.closest('.more'))) closeMenus() });
document.addEventListener('keydown', e => { if(e.key == 'Escape'){ closeMenus(); closePop() } });
if(!LIVE) $('#offline').hidden = false;
render();
if(new URLSearchParams(location.search).get('try') === 'delivered' && Q.waiting.length) setTimeout(tryDelivered, 1800);
// #archive scrolls to Uploaded shoots ("Not in your queue" on the v35 page; "show the archive"); #delivered and #stored open that section and scroll
// to it ("show what I've delivered", "show my archived shoots")
if(location.hash == '#archive') setTimeout(() => document.getElementById('archive').scrollIntoView({behavior:calm() ? 'auto' : 'smooth'}), 200);
if(location.hash == '#delivered' || location.hash == '#stored') setTimeout(() => { const d = document.getElementById(location.hash.slice(1)); d.open = true; d.scrollIntoView({behavior:calm() ? 'auto' : 'smooth'}) }, 200);
{ const h = document.querySelector('.homelink'); if(h && LIVE) h.onclick = e => { e.preventDefault(); goTo('/home-url', h.getAttribute('href')) } }
"""


def state(q):
    def pub(s):
        d = {k: s.get(k) for k in ("id", "name", "shot", "due", "count", "thumbs", "finished_at", "status", "stored_at")}
        d["name"] = shown_name(s)                   # the name they gave it in the queue, else the shoot's own
        d["has_folder"] = bool(s.get("studio") or s.get("folder"))
        d["count_words"] = count_words(s)
        return d
    # "archive" is the page's Uploaded shoots (the key is older than the name); every shoot is in exactly one list
    return {"today": today().isoformat(), "waiting": [pub(s) for s in waiting(q)],
            "archive": [pub(s) for s in uploaded(q)],
            "delivered": [pub(s) for s in delivered(q)],
            "stored": [pub(s) for s in stored(q)],
            "make_posts": make_posts_link()}


def posting_base():
    """The address of the Assistant's own page server (home, posts), as it last wrote it in posting-url.txt:
    "http://127.0.0.1:8790". None when it has never run, or when the file holds anything but an address on this
    computer (the address goes into links on the page)."""
    try:
        f = HOME / "posting-url.txt"
        if f.exists():
            base = f.read_text(encoding="utf-8").strip().rsplit("/", 1)[0]
            if re.fullmatch(r"http://(127\.0\.0\.1|localhost):\d{2,5}", base):
                return base
    except (OSError, ValueError):
        pass
    return None


def posting_up(wait=8.0):
    """The Assistant's own page server's address ("http://127.0.0.1:8790"), started if it is not running (as the
    home page starts this one, the other way round: serve_report.queue_url). None if it could not be started.
    "Is it up?" is asked never through a proxy (this_computer.open_local). STUDIO_POSTING_PORT, when set, is the
    port a server started here begins looking at (the tests' own; a person's is the usual 8790)."""
    def alive(base):
        try:
            this_computer.open_local(base + "/home", timeout=1).read(1)
            return True
        except Exception:  # noqa: BLE001
            return False
    with _POSTING_LOCK:
        base = posting_base()
        if base and alive(base):
            return base
        cmd = [sys.executable, str(HERE / "posting_queue.py"), "serve"]
        port = os.environ.get("STUDIO_POSTING_PORT", "")
        if port.isdigit():
            cmd += ["--port", port]
        try:
            fresh.start_server(cmd, "posting")
        except OSError:
            return None
        end = time.time() + wait
        while time.time() < end:
            time.sleep(0.1)
            base = posting_base()
            if base and alive(base):
                return base
    return None


def make_posts_link():
    """Where choosing the photos by hand goes: the post kits screen on the posting server (/make-posts).
    None when that server's address is not known; a press asks /make-posts-url, which starts that server when it
    is not running (never a dead link)."""
    base = posting_base()
    return base + "/make-posts" if base else None


def home_link_v35():
    """Her "← Home" link to the home page, when its server has run (home.py; the address is kept in posting-url.txt)."""
    base = posting_base()
    if base:
        return f"<a class='homelink' href='{html.escape(base)}/home'>{html.escape(WORDS['home'])}</a>"
    return ""


def page_words():
    """Every line the page's script says: hers, then ours (no key is in both)."""
    return dict(WORDS, **OUR_WORDS)


def page_html_v35(q):
    """Her v35 to-do list (Dec 1), kept whole: reachable at /queue-v35.html for a test, linked from nowhere."""
    e = html.escape
    as_json = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")  # noqa: E731
    when = today().strftime("%A, %B ") + str(today().day)
    by_name = ("<form class='byname' id='addform'><label for='addname'>" + e(OUR_WORDS["by_name"]) + "</label>"
               "<span class='line'><input type='text' id='addname' placeholder='" + e(OUR_WORDS["by_name_box"], quote=True) + "' maxlength='80' autocomplete='off'>"
               "<button type='submit' class='btn'>" + e(OUR_WORDS["by_name_go"]) + "</button></span>"
               "<p class='added' id='added' aria-live='polite'></p></form>") if ADD_BY_NAME else "<p class='added' id='added' hidden></p>"
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title(WORDS['title']))}</title><style>{look.head_css()}{LOOK}{CSS}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}{home_link_v35()}"
            f"<span class='when'>{e(when)}</span></div>"
            f"<header class='head'><div><h1>{WORDS['h1']}</h1><p class='sub' id='sub'></p></div>"
            f"<button class='new' id='addbtn' type='button'>{e(WORDS['add'])}</button></header>"
            f"<p class='how'>{e(WORDS['how'])}</p>"
            f"<p class='offline' id='offline' hidden>{e(WORDS['offline'])}</p>"
            "<ol class='queue' id='list'></ol>"
            f"<section class='sec' id='archive'><h2>{e(WORDS['notq_h'])} <small id='nqN'></small></h2>"
            f"<p>{e(WORDS['notq_p'])}</p><ul class='mini' id='alist'></ul>"
            "<button class='lnk seeall' id='allnq' type='button' hidden></button></section>"
            f"<details class='fold' id='delivered'><summary id='dtitle'>{e(WORDS['delivered'])}</summary><ul class='mini' id='dlist'></ul></details>"
            f"<details class='fold' id='stored'><summary id='stitle'>{e(WORDS['archived'])}</summary><ul class='mini' id='slist'></ul></details></div>"
            "<div class='pop' id='pop'><div class='box' role='dialog' aria-modal='true' aria-labelledby='poph'>"
            f"<button class='x' type='button' id='px' aria-label='{e(WORDS['close'], quote=True)}'>&times;</button>"
            f"<h2 id='poph'>{WORDS['pop_h']}</h2><p>{e(WORDS['pop_p'])}</p>"
            f"<input class='find' id='pfind' type='search' placeholder='{e(WORDS['search'], quote=True)}' aria-label='{e(WORDS['search'], quote=True)}' autocomplete='off' hidden>"
            f"<ul id='plist'></ul>{by_name}</div></div>"
            "<div class='toast' id='toast' role='status'></div>"
            f"<script type='application/json' id='data'>{as_json(state(q))}</script>"
            f"<script type='application/json' id='words'>{as_json(page_words())}</script>"
            f"<script>const NOT_IN_MOST = {int(NOT_IN_MOST)}, ADD_SEARCH_FROM = {int(ADD_SEARCH_FROM)}, CONFETTI = {int(CONFETTI)};{SCRIPT}</script></body></html>")


V10_CSS = r"""
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--cream);color:var(--ink);font:400 16px/1.55 var(--sans);-webkit-font-smoothing:antialiased}
.wrap{max-width:1040px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand b{font:600 16px/1 var(--sans);letter-spacing:-.01em}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.bar .when{margin-left:auto;font:500 13px/1 var(--sans);color:var(--ink-2)}
.bar .homelink{display:inline-flex;align-items:center;gap:.45em;margin-right:.25rem;font:600 13.5px/1 var(--sans);color:#fff;background:var(--ink);text-decoration:none;padding:10px 16px 10px 13px;border-radius:999px;white-space:nowrap;transition:background .2s}.bar .homelink:hover{background:var(--coral-2)}.bar .homelink .short{display:none}@media(max-width:560px){.bar .homelink .long{display:none}.bar .homelink .short{display:inline}}
.head{padding:clamp(2rem,5vw,3.6rem) 0 1.2rem;display:grid;gap:.7rem}
.eyebrow{font:600 11px/1.3 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
h1{margin:0;font:600 clamp(34px,5vw,58px)/1.03 var(--sans);letter-spacing:-.035em;text-wrap:balance}
.lede{margin:0;color:var(--ink-2);font-size:clamp(16px,1.4vw,18px);max-width:38em}
#next em{font-style:normal;font-weight:600;color:var(--ink)}
.talk{margin-top:.6rem;display:flex;flex-wrap:wrap;gap:.3rem .7rem;align-items:baseline;background:var(--sun-l);border-radius:22px;padding:.65rem 1.1rem;font-size:14px;color:var(--ink-2);width:fit-content;max-width:100%}
.talk i{font:400 16px/1.3 var(--sans);color:var(--ink)}
.list{display:grid;gap:1rem;padding:1rem 0 2rem;margin:0;list-style:none}
.card{position:relative;display:grid;grid-template-columns:auto 168px 1fr auto;gap:clamp(.8rem,2vw,1.4rem);align-items:center;background:var(--paper);border-radius:var(--r);padding:1rem 1.2rem 1rem .6rem;box-shadow:0 1px 0 var(--line);transition:transform .45s var(--ease),box-shadow .45s var(--ease),opacity .6s var(--ease),filter .6s var(--ease);user-select:none}
.card:hover{box-shadow:var(--shadow);transform:translateY(-2px)}
.card.dragging{opacity:.45;transform:scale(.98)}
.card.over-top{box-shadow:inset 0 4px 0 var(--coral)}.card.over-bottom{box-shadow:inset 0 -4px 0 var(--coral)}
.grip{cursor:grab;color:#B7BBC4;font-size:20px;line-height:1;padding:.6rem .2rem;letter-spacing:-2px}
.grip:active{cursor:grabbing}
.pics{position:relative;height:104px}
.pics span{position:absolute;top:8px;width:84px;height:88px;border-radius:14px;overflow:hidden;background:var(--sand-l);border:3px solid var(--paper);box-shadow:0 10px 20px -12px rgba(31,36,48,.45);transition:transform .5s var(--ease)}
.pics span:nth-child(1){left:0;transform:rotate(-5deg);z-index:1}
.pics span:nth-child(2){left:42px;transform:rotate(2deg);z-index:2;top:0;width:90px;height:100px}
.pics span:nth-child(3){left:86px;transform:rotate(6deg);z-index:1}
.card:hover .pics span:nth-child(1){transform:rotate(-8deg) translateX(-6px)}.card:hover .pics span:nth-child(3){transform:rotate(9deg) translateX(6px)}
.pics img{width:100%;height:100%;object-fit:cover;display:block}
.pics .none{display:grid;place-items:center;font:400 15px/1.2 var(--sans);color:var(--ink-2);background:var(--sand-l);border-radius:14px;height:96px;width:150px}
.info{display:grid;gap:.35rem;min-width:0}
.name{font:600 clamp(19px,2vw,23px)/1.15 var(--sans);letter-spacing:-.02em;overflow-wrap:anywhere}
.meta{display:flex;flex-wrap:wrap;gap:.35rem .7rem;align-items:center;font-size:13.5px;color:var(--ink-2)}
.acard.justnow{outline:3px solid var(--coral);outline-offset:-3px;position:relative;z-index:1}
.acard .pnote{grid-column:1/-1;margin:0;font-size:13.5px;color:var(--ink-2)}.acard .pnote:empty{display:none}
.acard .pnote .choose{margin-left:.6rem;font:600 12.5px/1 var(--sans);padding:.45rem .8rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer}.acard .pnote .choose:hover{background:var(--ink);color:#fff}
.meta .more{position:relative;display:inline-block}.meta .dots{border:0;background:none;cursor:pointer;font:700 16px/1 var(--sans);padding:0 .3rem;color:var(--ink-2)}.meta .dots:hover{color:var(--ink)}
.meta .menu{position:absolute;left:0;top:26px;z-index:5;background:var(--paper);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow);min-width:200px;display:none;padding:.3rem}.meta .menu.on{display:block}
.meta .menu button{display:block;width:100%;text-align:left;border:0;background:none;padding:.55rem .7rem;border-radius:8px;cursor:pointer;font:500 13.5px/1.2 var(--sans);color:var(--ink)}.meta .menu button:hover{background:var(--sand-l)}
.rnbox{display:inline-flex;gap:.4rem;align-items:center;flex-wrap:wrap}
.rnbox input{font:600 16px/1.2 var(--sans);padding:.35rem .55rem;border:1px solid var(--line);border-radius:8px;min-width:12rem}
.rnbox button{font:600 13px/1 var(--sans);padding:.45rem .7rem;border-radius:999px;border:1px solid var(--line);background:var(--paper);cursor:pointer}
.rnbox .rnsave{background:var(--ink);color:#fff;border-color:var(--ink)}
.tag{display:inline-flex;align-items:center;gap:.35rem;padding:.32rem .7rem;border-radius:999px;font:600 12.5px/1 var(--sans);background:var(--sand-l);color:var(--ink)}
.tag.soon{background:var(--sun-l)}.tag.near{background:var(--coral-l);color:var(--coral-2)}.tag.today{background:var(--coral);color:#fff}.tag.late{background:#C8442A;color:#fff}
.n{font:600 30px/1 var(--sans);letter-spacing:-.03em;font-variant-numeric:tabular-nums;color:#C9CCD3;min-width:1.6em;text-align:right}
.check{display:grid;place-items:center;width:46px;height:46px;border-radius:50%;border:2px solid var(--line);background:var(--paper);cursor:pointer;transition:background .3s var(--ease),border-color .3s var(--ease),transform .3s var(--ease)}
.check:hover{border-color:var(--ocean);transform:scale(1.06)}
.check svg{width:22px;height:22px;stroke:#fff;stroke-width:3;fill:none;opacity:0;transition:opacity .2s}
.card.flipped{display:block;background:#E8F5EE;box-shadow:0 0 0 2px rgba(47,125,86,.35),0 18px 40px -18px rgba(47,125,86,.5)}
.dface{display:flex;align-items:center;gap:16px;padding:6px 4px 6px 10px}.dface .dcheck{width:46px;height:46px;border-radius:50%;background:#2f7d56;color:#fff;display:grid;place-items:center;font:700 22px/1 var(--sans);flex:none;box-shadow:0 8px 20px rgba(47,125,86,.35)}
.dface .dwords{min-width:0}.dface b{display:block;font:600 24px/1.1 var(--sans);letter-spacing:-.02em;color:#2f7d56}.dface .w{display:block;color:var(--ink-2);font-size:14px;margin-top:2px;overflow-wrap:anywhere}.dface .dp{margin-left:auto;display:flex;flex:none;padding-left:14px}.dface .dp img{width:44px;height:56px;object-fit:cover;border-radius:7px;margin-left:-14px;box-shadow:0 4px 12px rgba(0,0,0,.18);border:2px solid #fff}
.confetti{position:fixed;border-radius:2px;z-index:9999;pointer-events:none}
.card.done{filter:grayscale(1);opacity:.55}.card.done .check{background:var(--ocean);border-color:var(--ocean)}.card.done .check svg{opacity:1}
.card.done .name{text-decoration:line-through;text-decoration-color:var(--ink-2)}
.card.leaving{opacity:0;transform:translateY(12px) scale(.97)}
.right{display:flex;align-items:center;gap:.9rem}
.ask{grid-column:2/-1;display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;padding:.8rem 1rem;margin-top:.2rem;background:var(--sun-l);border-radius:16px;font-size:14px;animation:pop .45s var(--ease)}
.ask b{font-weight:600;margin-right:.3rem}
.addrow{margin-top:1rem}.addbtn{font:600 14px/1 var(--sans);padding:.65rem 1.1rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer;display:inline-flex;align-items:center;gap:.5rem}.addbtn:hover{background:var(--ink);color:#fff}.addbtn .plus{font-size:18px;line-height:1}
.addform{display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;padding:.9rem 1rem;background:var(--sun-l);border-radius:16px;animation:pop .45s var(--ease)}.addform[hidden]{display:none}
.addform input[type=text]{flex:1 1 14em;font:500 15px/1.2 var(--sans);padding:.55rem .8rem;border:1.5px solid var(--sand);border-radius:10px;background:var(--paper)}.addform input[type=date]{font:500 14px/1.2 var(--sans);padding:.5rem .7rem;border:1.5px solid var(--sand);border-radius:10px;background:var(--paper)}
.addform .go{font:600 13px/1 var(--sans);padding:.6rem 1rem;border-radius:999px;border:0;background:var(--coral);color:#fff;cursor:pointer}.addform .go:disabled{opacity:.45;cursor:default}.addform .cancel{font:600 13px/1 var(--sans);padding:.6rem .9rem;border-radius:999px;border:1.5px solid var(--ink);background:transparent;color:var(--ink);cursor:pointer}
.addform .hint{flex-basis:100%;font-size:13px;color:var(--ink-2)}.added{margin:.5rem 0 0;font-size:14px;color:var(--ink-2);min-height:1em}
.setdue{font:600 12.5px/1 var(--sans);padding:.32rem .7rem;border-radius:999px;border:1.5px solid var(--sand);background:transparent;color:var(--ink-2);cursor:pointer}.setdue:hover{border-color:var(--ink);color:var(--ink)}
.ask button{font:600 13px/1 var(--sans);padding:.55rem .9rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer;transition:background .2s,color .2s}
.ask button:hover{background:var(--ink);color:#fff}
.ask label{display:inline-flex;align-items:center;gap:.45rem;font:600 13px/1 var(--sans);color:var(--ink-2)}
.ask button.keep{border-color:transparent;background:transparent;text-decoration:underline;text-underline-offset:3px}
.ask input[type=date]{font:500 14px var(--sans);border:1.5px solid var(--ink);border-radius:999px;padding:.45rem .8rem;background:var(--paper);color:var(--ink)}
.ask .when{display:inline-flex;gap:.5rem;align-items:center}.ask .when[hidden]{display:none}
.ask .go{background:var(--coral);border-color:var(--coral);color:#fff}.ask .go:hover{background:var(--coral-2);border-color:var(--coral-2)}
.ask .go:disabled{opacity:.4;cursor:default;background:var(--coral);color:#fff}
@keyframes pop{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}
.empty{background:var(--paper);border-radius:var(--r);padding:2.4rem;text-align:center;display:grid;gap:.4rem}
.empty b{font:600 30px/1.1 var(--sans);letter-spacing:-.02em}.empty span{color:var(--ink-2)}
.line{display:flex;align-items:center;gap:1rem;margin:1.6rem 0 0;color:var(--ink-2)}
.line::before,.line::after{content:"";flex:1;height:1px;background:var(--line)}
.line span{font:600 11px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase}
.fold{margin-top:1rem}.fold>summary{list-style:none;cursor:pointer}.fold>summary::-webkit-details-marker{display:none}
.fold>summary .line span::after{content:' \25BE';font-size:10px}.fold[open]>summary .line span::after{content:' \25B4'}
.fold>summary:focus-visible{outline:2px solid var(--coral);outline-offset:4px;border-radius:8px}
.foldsay{margin:.8rem 0 .4rem;font-size:14px;color:var(--ink-2)}.foldempty{list-style:none;padding:.8rem 0;color:var(--ink-2);font-size:14px}
.fold .alist{padding-bottom:1rem}.fold .acts{flex-wrap:wrap;justify-content:flex-end;gap:.5rem 1rem;max-width:34rem}
.acts .mk{font:600 12.5px/1 var(--sans);color:var(--coral-2);text-decoration:none;padding:.45rem .2rem;white-space:nowrap;background:none;border:0;cursor:pointer}.acts .mk:hover{text-decoration:underline;text-underline-offset:3px}
.acts .store,.acts .unstore{font:500 12.5px var(--sans);background:none;border:0;color:var(--ink-2);cursor:pointer;text-decoration:underline;text-underline-offset:3px;padding:0;white-space:nowrap}
.acts .store:hover,.acts .unstore:hover{color:var(--coral-2)}
.meta .unq,.meta .ren{border:0;background:none;padding:0;font:500 12.5px/1 var(--sans);color:var(--ink-2);text-decoration:underline;text-underline-offset:3px;cursor:pointer}.meta .unq:hover,.meta .ren:hover{color:var(--coral-2)}
.sure{flex-basis:100%;display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .6rem;margin-top:.4rem;padding:.5rem .7rem;border-radius:12px;background:var(--coral-l);font-size:13px}
.sure b{font-weight:600}
.sure .yes{background:var(--ink);color:#fff;border:0;border-radius:999px;padding:.4rem .75rem;font:600 12.5px/1 var(--sans);cursor:pointer}
.sure .no{background:transparent;border:0;font:600 12.5px/1 var(--sans);color:var(--ink-2);cursor:pointer;text-decoration:underline}
.findall{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem 1rem;margin:1.8rem 0 0}.findall .findsay{font-size:13px;color:var(--ink-2)}
.arch-head{display:flex;flex-wrap:wrap;gap:.8rem 1rem;align-items:center;justify-content:space-between;padding:1.2rem 0 .2rem}
.arch-head .count{font:500 14px/1.4 var(--sans);color:var(--ink-2)}
.search{display:flex;align-items:center;gap:.5rem;background:var(--paper);border:1.5px solid var(--line);border-radius:999px;padding:.45rem .9rem;min-width:min(280px,100%);transition:border-color .2s}
.search:focus-within{border-color:var(--coral)}
.search input{border:0;outline:0;background:transparent;font:500 14px var(--sans);color:var(--ink);width:100%}
.search svg{width:16px;height:16px;stroke:var(--ink-2);fill:none;stroke-width:2;flex:none}
.month{font:400 17px/1 var(--sans);color:var(--ink-2);margin:1.4rem 0 .5rem;padding-left:.2rem}
.alist{display:block;margin:0;padding:0 0 1.4rem;list-style:none}.wrap{padding-bottom:3rem}
.acard{display:grid;grid-template-columns:78px 1fr auto;gap:1rem;align-items:center;background:var(--paper);padding:.6rem 1rem .6rem .8rem;border-bottom:1px solid var(--line);transition:background .25s}
.acard:hover{background:#FFFDF8}
.month + .acard{border-top-left-radius:16px;border-top-right-radius:16px}
.acard:has(+ .month),.acard:last-child{border-bottom:0;border-bottom-left-radius:16px;border-bottom-right-radius:16px;margin-bottom:.2rem}
.acard .pics{height:52px}
.acard .pics span{width:40px;height:44px;top:5px;border-width:2px;border-radius:9px;box-shadow:0 6px 12px -8px rgba(31,36,48,.45)}
.acard .pics span:nth-child(1){left:0}.acard .pics span:nth-child(2){left:20px;width:44px;height:50px;top:0}.acard .pics span:nth-child(3){left:38px}
.acard:hover .pics span:nth-child(1){transform:rotate(-7deg) translateX(-3px)}.acard:hover .pics span:nth-child(3){transform:rotate(8deg) translateX(3px)}
.acard .pics .none{height:46px;width:70px;font-size:11px;border-radius:9px}
.acard .info{display:flex;flex-wrap:wrap;align-items:baseline;gap:.15rem .9rem}
.acard .name{font:600 15.5px/1.3 var(--sans);letter-spacing:-.01em}
.acard .meta{font-size:13px;gap:.2rem .7rem}
.acts{display:flex;align-items:center;gap:1rem}
.open-folder{font:600 13px/1 var(--sans);color:var(--coral-2);background:transparent;border:1.5px solid var(--coral);border-radius:999px;padding:.5rem .85rem;cursor:pointer;white-space:nowrap;transition:background .2s,color .2s}
.open-folder:hover{background:var(--coral);color:#fff}
.requeue{font:500 12.5px var(--sans);background:none;border:0;color:var(--ink-2);cursor:pointer;text-decoration:underline;text-underline-offset:3px;padding:0;white-space:nowrap}
.requeue:hover{color:var(--coral-2)}
.requeue.addq{font:600 13px/1 var(--sans);color:var(--ink);background:transparent;border:1.5px solid var(--ink-2);border-radius:999px;padding:.5rem .85rem;text-decoration:none;transition:background .2s,color .2s,border-color .2s}
.requeue.addq:hover{background:var(--ink);border-color:var(--ink);color:#fff}
.tag.edited{background:var(--ocean-l);color:#2F6F6B;padding:.25rem .55rem;font-size:11.5px}
.nomatch{color:var(--ink-2);padding:1rem 0 0;margin:0}
.acard.fresh{animation:pop .6s var(--ease)}
.toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:.7rem 1.2rem;border-radius:999px;font:500 14px var(--sans);opacity:0;transition:opacity .3s,transform .3s;pointer-events:none}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
.offline{background:var(--coral-l);color:var(--coral-2);border-radius:14px;padding:.7rem 1rem;font-size:14px;margin-top:.4rem}
@media (max-width:720px){.card{grid-template-columns:auto 1fr auto;padding:.9rem}.card .pics{grid-column:2/3;height:96px}.card .info{grid-column:2/3}.right{grid-row:1/3;grid-column:3}.n{display:none}.ask{grid-column:1/-1}.acard{grid-template-columns:84px 1fr;column-gap:.7rem;row-gap:.45rem;padding:.7rem .8rem}.acard .pics{grid-column:1;grid-row:1/3;align-self:start}.acard .info{grid-column:2}.acard .acts{grid-column:2;flex-wrap:wrap;gap:.4rem .9rem}.fold .acts{justify-content:flex-start}.search{min-width:0;width:100%}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""

V10_SCRIPT = r"""
const LIVE = location.protocol.startsWith('http');
let Q = JSON.parse(document.getElementById('data').textContent);
const W = JSON.parse(document.getElementById('words').textContent);
const $ = s => document.querySelector(s);
const JUST = {};   // a card pressed Make posts from this shoot on: its line stays while the look runs
function fill(t, o){return String(t).replace(/\{(\w+)\}/g, (m, k) => (o && o[k] != null) ? o[k] : '')}
const TODAY = new Date(Q.today + 'T12:00:00');
function days(iso){return Math.round((new Date(iso + 'T12:00:00') - TODAY) / 864e5)}
function nice(iso){const d = new Date(iso + 'T12:00:00');return d.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})}
function dueTag(iso){
  if(!iso) return '<span class="tag">No due date</span>';
  const n = days(iso);
  if(n < 0) return `<span class="tag late">${-n} day${n==-1?'':'s'} late</span>`;
  if(n == 0) return '<span class="tag today">Due today</span>';
  if(n <= 3) return `<span class="tag near">Due in ${n} day${n==1?'':'s'}</span>`;
  if(n <= 7) return `<span class="tag soon">Due in ${n} days</span>`;
  return `<span class="tag">Due ${nice(iso)}</span>`;
}
function esc(s){return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function toast(t){const el = $('#toast');el.textContent = t;el.classList.add('on');clearTimeout(el._t);el._t = setTimeout(() => el.classList.remove('on'), 2200)}
async function send(body){
  if(!LIVE){toast(W.offline_save);return false}
  try{const r = await fetch('/queue', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
      // 409: the shoot is somewhere else than this page thought (changed in the chat, or in another window):
      // nothing was changed, the answer is the newest lists, and the page shows them
      if(r.status == 409){ Q = await r.json(); render(); toast(W.stale); return false }
      if(!r.ok) throw 0; Q = await r.json(); return true}
  catch(e){toast(W.not_saved);return false}
}
function render(order){
  // order: ids to show while a moved shoot waits for its new due date (nothing is saved until a date is picked)
  const w = order ? order.map(id => Q.waiting.find(s => s.id == id)) : Q.waiting, list = $('#list'), first = Q.waiting[0];
  // v42 (Nicole, Dec 15): the first time (nothing ever in the queue, delivered or archived), "Your editing queue" and
  // its how-to in place of "All caught up", the long paragraph and "Nothing waiting"; it goes once a shoot is added
  // v42 round 2: also shown the first time the page is opened even with shoots in it, until Got it or a later visit
  // (first_time.py: seen and done are remembered, so it never comes back)
  const fresh = !Q.waiting.length && !(Q.delivered || []).length && !(Q.stored || []).length;
  const ft = document.getElementById('ft');
  const showing = order ? !!(ft && !ft.hidden) : (window.FTSYNC ? window.FTSYNC(ft, fresh) : false);
  document.querySelectorAll('.head .talk').forEach(t => t.hidden = showing);
  $('#count').innerHTML = w.length ? `${w.length} shoot${w.length==1?'':'s'} to edit` : (fresh && showing ? 'Your editing queue' : 'All caught up');
  $('#next').innerHTML = first ? `Next up: <em>${esc(first.name)}</em>, ${esc(dueWords(first.due))}.` : '';
  list.innerHTML = w.length || (fresh && showing) ? '' : '<li class="empty"><b>Nothing waiting.</b><span>Shoots land here when you add them after a backup.</span></li>';
  w.forEach((s, i) => {
    const li = document.createElement('li');
    li.className = 'card'; li.dataset.id = s.id; li.draggable = true;
    const pics = (s.thumbs || []).length ? s.thumbs.map(t => `<span><img src="${esc(t)}" alt=""></span>`).join('') : '<div class="none">no previews</div>';
    li.innerHTML = `<span class="grip" title="Drag to reorder">&#8942;&#8942;</span>
      <div class="pics">${pics}</div>
      <div class="info"><div class="name">${esc(s.name)}</div>
        <div class="meta">${dueTag(s.due)}<button class="setdue" type="button">${s.due ? 'Change the date' : 'Set a due date'}</button><button class="unq" type="button">Take out of my queue</button><button class="ren" type="button">${esc(W.rename)}</button>${s.due ? `<span class="more"><button type="button" class="dots" aria-label="${esc(fill(W.more_for, {name:s.name}))}" aria-expanded="false" title="${esc(W.more)}">&#8943;</button><span class="menu"><button type="button" class="undue">${esc(W.undue)}</button></span></span>` : ''}${s.shot ? `<span>Shot ${nice(s.shot)}</span>` : ''}${s.count_words ? `<span>${esc(s.count_words)}</span>` : ''}</div></div>
      <div class="right"><span class="n">${String(i + 1).padStart(2, '0')}</span>
        <button class="check" title="Mark as delivered" aria-label="Mark ${esc(s.name)} as delivered"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></button></div>`;
    li.querySelector('.check').onclick = () => finish(li, s);
    li.querySelector('.setdue').onclick = () => pickDue(li, s);
    // Take out of my queue (Nicole, v26): not a client shoot after all; back to the uploaded shoots, no date
    li.querySelector('.unq').onclick = async () => { if(await send({action:'unqueue', id:s.id})){ render(); toast(`${s.name} is back in your uploaded shoots`) } };
    // Rename (Nicole, v36 section 7): only the name shown in the queue; the shoot's folder keeps its name
    li.querySelector('.ren').onclick = () => {
      const nm = li.querySelector('.name'); if (nm.querySelector('input')){ nm.querySelector('input').focus(); return }   // pressed again: the one box, with the keyboard in it (ours)
      li.draggable = false;
      nm.innerHTML = `<span class="rnbox"><input type="text" maxlength="80" aria-label="${esc(W.rename_label)}"><button class="rnsave" type="button">${esc(W.save)}</button><button class="rncancel" type="button">${esc(W.cancel)}</button></span>`;
      const inp = nm.querySelector('input'); inp.value = s.name; inp.focus(); inp.select();
      const close = () => { li.draggable = true; nm.textContent = s.name };
      const save = async () => { const v = inp.value.trim().replace(/\s+/g, ' '); if(!v){ inp.focus(); return } if(v == s.name){ close(); return }
        if(await send({action:'rename', id:s.id, name:v})){ const a = Q.alike, ch = Q.changed !== false; render();
          if(ch) toast(a ? W.renamed + ' ' + fill(W.rename_alike, {name:a}) : W.renamed); else close() } };
      nm.querySelector('.rnsave').onclick = save; nm.querySelector('.rncancel').onclick = close;
      inp.onkeydown = e => { if(e.key == 'Enter'){ e.preventDefault(); save() } if(e.key == 'Escape'){ e.stopPropagation(); close() } };
    };
    // Remove the due date (version 12's, kept in a small menu on a dated shoot): still in the queue, below the
    // dated ones; the date it had is kept in the record
    wireMenu(li);
    if(li.querySelector('.undue')) li.querySelector('.undue').onclick = async () => { if(await send({action:'undue', id:s.id})){ render(); toast(fill(W.toast_undated, {name:s.name})) } };
    list.appendChild(li);
  });
  renderBelow();
  // The first time the page opens, the shoots deal in like cards and their pictures fan in (Nicole, v28). Only
  // drawn: nothing waits on it, a press lands on a card that is still arriving, and it is skipped when the
  // computer is set to reduce motion. The stagger stops growing after the eighth card, so a long queue is all
  // there within about a second and a half.
  if(!render.dealt && !order){ render.dealt = true;
    if(!calm()) [...list.querySelectorAll('.card')].forEach((c, i) => { const d = Math.min(i, DEAL_STEPS) * 90;
      c.animate([{opacity:0, transform:'translateY(26px) scale(.97)'},{opacity:1, transform:'none'}],{duration:520, delay:120 + d, easing:'cubic-bezier(.2,.8,.2,1)', fill:'backwards'});
      c.querySelectorAll('.pics span').forEach((p, j) => p.animate([{opacity:0, transform:`translateX(${-18 - j*10}px) rotate(${-6 + j*3}deg)`},{opacity:1}],{duration:480, delay:260 + d + j*60, easing:'cubic-bezier(.2,.8,.2,1)', fill:'backwards'})) }) }
}
const DEAL_STEPS = 8;
function closeMenus(except){ document.querySelectorAll('.menu.on').forEach(m => { if(m !== except){ m.classList.remove('on'); const d = m.parentElement.querySelector('.dots'); if(d) d.setAttribute('aria-expanded', 'false') } }) }
document.addEventListener('click', () => closeMenus());
document.addEventListener('keydown', e => { if(e.key == 'Escape') closeMenus() });
function wireMenu(root){
  const dots = root.querySelector('.dots'), menu = root.querySelector('.menu'); if(!dots) return;
  dots.onclick = e => { e.stopPropagation(); closeMenus(menu); const on = menu.classList.toggle('on'); dots.setAttribute('aria-expanded', on ? 'true' : 'false') };
}
function calm(){ return matchMedia('(prefers-reduced-motion: reduce)').matches }
// ours (v42 ci): every scroll the page makes itself is instant when the computer asks for reduced motion (some
// glided anyway, and a press aimed while the page was still moving landed on the wrong card)
function glide(){ return calm() ? 'auto' : 'smooth' }
// an animation's end, or a little after it should have ended: a page that is not in front may never play it,
// and nothing here may wait on one for ever
function played(a, ms){ return Promise.race([a.finished.catch(() => {}), new Promise(r => setTimeout(r, ms + 500))]) }
function renderBelow(){ renderArchive(); renderFolds(); searchAll() }
let FILTER = '';
function renderArchive(fresh){
  const a = Q.archive, box = $('#alist');
  $('#acount').textContent = (a.length ? `${a.length} shoot${a.length==1?'':'s'}, newest first. ` : '') + 'Every shoot you back up lands here. When one is a client gallery you need to edit and deliver, add it to your editing queue.';
  const f = FILTER.trim().toLowerCase();
  const shown = f ? a.filter(s => s.name.toLowerCase().includes(f)) : a;
  let html = '', month = null;
  shown.forEach(s => {
    const m = s.shot ? new Date(s.shot + 'T12:00:00').toLocaleDateString('en-US', {month:'long', year:'numeric'}) : 'No date';
    if(m != month){ html += `<li class="month">${esc(m)}</li>`; month = m }
    const pics = (s.thumbs || []).length ? s.thumbs.map(t => `<span><img src="${esc(t)}" alt="" loading="lazy"></span>`).join('') : '<div class="none">no previews</div>';
    html += `<li class="acard${fresh == s.id ? ' fresh' : ''}" data-id="${esc(s.id)}"><div class="pics">${pics}</div>
      <div class="info"><div class="name">${esc(s.name)}</div>
        <div class="meta">${s.shot ? `<span>Shot ${nice(s.shot)}</span>` : ''}${s.count_words ? `<span>${esc(s.count_words)}</span>` : ''}</div></div>
      <div class="acts">${s.has_folder ? `<button class="open-folder" data-id="${esc(s.id)}">Open photo folder</button>` : ''}
        <button class="requeue addq" data-id="${esc(s.id)}">Add to my editing queue</button></div></li>`;
  });
  box.innerHTML = html;
  // (the "No shoot by that name." line is decided once every section has been searched: searchAll)
  box.querySelectorAll('.open-folder').forEach(b => b.onclick = () => openFolder(b.dataset.id));
  box.querySelectorAll('.requeue').forEach(b => b.onclick = async () => {
    if(await send({action:'requeue', id:b.dataset.id})){render(); toast('Added to your editing queue. No due date yet.'); window.scrollTo({top:0, behavior:glide()})}});
}
// Delivered and Archived (Nicole, v26): the galleries they delivered, then the ones they put away. Nothing is deleted.
function smallCard(s, acts){
  const pics = (s.thumbs || []).length ? s.thumbs.map(t => `<span><img src="${esc(t)}" alt="" loading="lazy"></span>`).join('') : '<div class="none">no previews</div>';
  return `<li class="acard" data-id="${esc(s.id)}"><div class="pics">${pics}</div>
    <div class="info"><div class="name">${esc(s.name)}</div>
      <div class="meta">${s.finished_at ? `<span class="tag edited">Delivered ${nice(s.finished_at.slice(0,10))}</span>` : ''}${s.shot ? `<span>Shot ${nice(s.shot)}</span>` : ''}${s.count_words ? `<span>${esc(s.count_words)}</span>` : ''}</div></div>
    <div class="acts">${acts}</div><p class="pnote" aria-live="polite"></p></li>`;
}
function renderFolds(){
  const f = FILTER.trim().toLowerCase(), hit = s => !f || s.name.toLowerCase().includes(f);
  const d = (Q.delivered || []).filter(hit), st = (Q.stored || []).filter(hit);
  if(f){ if(d.length) $('#delivered').open = true; if(st.length) $('#stored').open = true; }   // a match in there opens it
  $('#dtitle').textContent = `Delivered (${d.length})`; $('#stitle').textContent = `Archived (${st.length})`;
  // Make posts from this shoot: the Make posts screen on the Assistant's own page server, when its address is known
  // always shown (Nicole, v26); a press asks this server where that screen is, which starts the page server if it is not up
  const posts = `<button class="mk" type="button">${esc(W.posts)}</button>`;
  $('#dlist').innerHTML = d.map(s => smallCard(s,
    `${s.has_folder ? `<button class="open-folder" data-id="${esc(s.id)}">Open photo folder</button>` : ''}
     ${posts}
     <button class="requeue" data-id="${esc(s.id)}">Put back in my editing queue</button>
     <button class="store" data-id="${esc(s.id)}">Archive</button>`)).join('') || '<li class="foldempty">Nothing delivered yet. Press the check mark on a shoot once its gallery is delivered.</li>';
  $('#slist').innerHTML = st.map(s => smallCard(s,
    `${s.has_folder ? `<button class="open-folder" data-id="${esc(s.id)}">Open photo folder</button>` : ''}
     <button class="unstore" data-id="${esc(s.id)}">Bring it back</button>`)).join('') || '<li class="foldempty">Nothing archived.</li>';
  document.querySelectorAll('#dlist .open-folder, #slist .open-folder').forEach(b => b.onclick = () => openFolder(b.dataset.id));
  document.querySelectorAll('#dlist .mk').forEach(b => { const li = b.closest('.acard'), s = d.find(x => x.id == li.dataset.id); if(!s) return;
    const note = li.querySelector('.pnote'); if(JUST[s.id]){ note.textContent = JUST[s.id] } b.onclick = () => makePosts(s, b, note) });
  document.querySelectorAll('#dlist .requeue').forEach(b => b.onclick = async () => { if(await send({action:'requeue', id:b.dataset.id})){render(); toast(W.toast_requeued); window.scrollTo({top:0, behavior:glide()})} });
  document.querySelectorAll('#dlist .store').forEach(b => b.onclick = () => {
    const acts = b.closest('.acts'); if(acts.querySelector('.sure')) return;
    const box = document.createElement('div'); box.className = 'sure';
    box.innerHTML = `<b>Are you sure you want to archive this?</b><button class="yes" type="button">Yes, archive it</button><button class="no" type="button">Cancel</button>`;
    acts.appendChild(box);
    box.querySelector('.no').onclick = () => box.remove();
    box.querySelector('.yes').onclick = async () => { if(await send({action:'store', id:b.dataset.id})){ render(); toast(W.toast_stored) } };
  });
  document.querySelectorAll('#slist .unstore').forEach(b => b.onclick = async () => { if(await send({action:'unstore', id:b.dataset.id})){ render(); $('#delivered').open = true; toast(W.toast_unstored) } });
}
// A link to one of the Assistant's other pages (Make posts, Back to home): this server is asked where it is, and
// starts that page server if it is not running (after the computer was restarted, say). Never a dead link.
async function goTo(route, fallback){
  if(!LIVE){ if(fallback) location.href = fallback; else toast(W.posts_offline); return }
  try{ const r = await fetch(route); const j = await r.json(); if(j.url){ location.href = j.url; return } }catch(e){}
  if(fallback) location.href = fallback; else toast(W.cant_go);
}
// Make posts from this shoot (Nicole, v35): the Assistant looks for the shoot's edited photos, makes its post
// kit and opens it. When it can't, it says why in plain words, with the way forward right there.
async function makePosts(s, btn, note){
  if(btn.disabled) return;
  if(!LIVE){ note.textContent = W.posts_offline; return }
  btn.disabled = true; note.textContent = JUST[s.id] = fill(W.posts_looking, {name:s.name});
  let j = null;
  try{ const r = await fetch('/queue', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action:'posts', id:s.id})});
       if(r.status == 409){ delete JUST[s.id]; Q = await r.json(); render(); toast(W.stale); return }
       if(r.ok) j = await r.json() }catch(e){}
  btn.disabled = false; delete JUST[s.id];
  const p = j && j.posts;
  if(!p){ note.textContent = W.posts_cant; return }
  note.textContent = p.words;
  if(p.url){ location.href = p.url; return }
  if(p.choose){ const b = document.createElement('button'); b.type = 'button'; b.className = 'choose'; b.textContent = W.choose;
    b.onclick = () => newKitBox(s); note.appendChild(b) }
}
// Choosing the photos by hand: the + New post kit box (new_kit_box.py's open_new_kit_box). The box lives on the
// Assistant's page server, which is not this page's, so this goes to the post kits page with the box already
// open (/make-posts#new: post_kits.py opens it by itself).
async function newKitBox(s){
  if(!LIVE){ toast(W.cant_go); return }
  try{ const r = await fetch('/make-posts-url'); const j = await r.json();
       if(j.url && /^http:\/\/(127\.0\.0\.1|localhost):\d+\/make-posts$/.test(j.url)){ location.href = j.url + '#new'; return } }catch(e){}
  toast(W.cant_go);
}
async function openFolder(id){
  if(!LIVE){toast(W.offline_open);return}
  try{const r = await fetch('/open?id=' + encodeURIComponent(id)); const j = await r.json(); toast(j.words)}
  catch(e){toast(W.cant_open)}
}
function dueWords(iso){if(!iso) return 'no due date';const n = days(iso);if(n<0) return `${-n} day${n==-1?'':'s'} late`;if(n==0) return 'due today';if(n==1) return 'due tomorrow';if(n<=7) return `due in ${n} days`;return 'due ' + nice(iso)}
async function finish(li, s, after){
  // after: only for ?try=delivered. Nothing is sent and nothing is saved; `after` runs once the card has left.
  if(li.classList.contains('done') || li.classList.contains('flipped')) return;   // a second press while the first is on its way: one press, one toast
  li.classList.add('done');
  // the save comes first, always: a save that fails shows its line (send's toast) and nothing flips
  if(!after && !(await send({action:'done', id:s.id}))){li.classList.remove('done');return}
  toast(`${s.name}: delivered, moved to Delivered below`);
  const leave = ms => setTimeout(() => {li.classList.add('leaving'); setTimeout(() => { if(after) after(); else if(li.isConnected){ render(); showDelivered(s.id) } }, 600)}, ms);
  if(calm() || !li.isConnected){ leave(1400); return }
  // Delivered (Nicole, v28): the card flips over to its delivered side, with a little celebration
  li.draggable = false; li.style.pointerEvents = 'none';
  await played(li.animate([{transform:'perspective(900px) rotateX(0)'},{transform:'perspective(900px) rotateX(90deg)'}],{duration:260,easing:'ease-in',fill:'forwards'}), 260);
  if(!li.isConnected) return;                 // the page was drawn again meanwhile (a press somewhere else): it already shows the newest
  li.classList.remove('done'); li.classList.add('flipped');
  li.replaceChildren(deliveredFace(s));
  await played(li.animate([{transform:'perspective(900px) rotateX(-90deg)'},{transform:'perspective(900px) rotateX(0)'}],{duration:420,easing:'cubic-bezier(.2,.9,.3,1.25)',fill:'forwards'}), 420);
  if(li.isConnected) confetti(li.querySelector('.dcheck'));
  leave(2000);
}
// After the check mark, Delivered opens and scrolls to the shoot, so Make posts from this shoot is right there (Nicole, v36 section 15)
function showDelivered(id){
  const d = $('#delivered'); if(!d) return; d.open = true;
  const c = [...document.querySelectorAll('#dlist .acard')].find(x => x.dataset.id == id);
  (c || d).scrollIntoView({behavior: calm() ? 'auto' : 'smooth', block: 'center'});
  if(c){ c.classList.add('justnow'); setTimeout(() => c.classList.remove('justnow'), 2600) }
}
// The delivered side of a card. The shoot's name is put in as text, never as markup.
function deliveredFace(s){
  const el = (tag, cls, text) => { const e = document.createElement(tag); if(cls) e.className = cls; if(text != null) e.textContent = text; return e };
  const face = el('div', 'dface'), words = el('div', 'dwords'), pics = el('div', 'dp');
  words.append(el('b', '', 'Delivered.'), el('span', 'w', `${s.name}: gallery sent. Make posts from it whenever you're ready.`));
  (s.thumbs || []).slice(0, 3).forEach(t => { const im = el('img'); im.alt = ''; im.src = t; pics.append(im) });
  face.append(el('span', 'dcheck', '\u2713'), words, pics);
  return face;
}
const CONFETTI = 34;
function confetti(from){
  if(!from) return;
  const r = from.getBoundingClientRect(), cs = ['#F07F5A','#F2CF72','#5EB5A9','#2f7d56','#B9A8F5'];
  for(let k = 0; k < CONFETTI; k++){ const c = document.createElement('i'), a = Math.random()*6.283, d = 70 + Math.random()*150, ms = 1000 + Math.random()*600;
    c.className = 'confetti'; c.setAttribute('aria-hidden', 'true');
    c.style.cssText = `left:${r.left + r.width/2}px;top:${r.top + r.height/2}px;width:${6+Math.random()*5}px;height:${4+Math.random()*4}px;background:${cs[k%cs.length]}`;
    document.body.appendChild(c);
    played(c.animate([{transform:'translate(-50%,-50%) rotate(0)',opacity:1},{transform:`translate(calc(-50% + ${Math.cos(a)*d}px),calc(-50% + ${Math.sin(a)*d + 50}px)) rotate(${Math.random()*540}deg)`,opacity:0}],{duration:ms,easing:'cubic-bezier(.2,.7,.3,1)',fill:'forwards'}), ms).then(() => c.remove()) }
}
// ?try=delivered (Nicole, v28): watch the Delivered flip on the first shoot without changing anything (for
// showing people). Nothing is sent: the press here never reaches send(), so the record is exactly as it was;
// the page only draws a pretend "after", then draws what is really there again and says so.
function tryDelivered(){
  const li = document.querySelector('#list .card'), s = Q.waiting[0];
  if(!li || !s || li.dataset.id != s.id) return;
  const real = Q;
  finish(li, s, () => {
    if(Q !== real) return;                    // a real press happened meanwhile: the page already shows what is saved
    const pretend = JSON.parse(JSON.stringify(real));
    pretend.waiting = pretend.waiting.filter(x => x.id != s.id);
    pretend.delivered = [Object.assign({}, s, {status:'finished', finished_at:new Date().toISOString()})].concat(pretend.delivered || []);
    Q = pretend; render();
    setTimeout(() => { if(Q === pretend){ Q = real; render.dealt = false; render() } toast(W.preview) }, 1900);
  });
}
// drag to reorder
let dragId = null;
document.addEventListener('dragstart', e => {const c = e.target.closest('.card');if(!c) return;dragId = c.dataset.id;c.classList.add('dragging');e.dataTransfer.effectAllowed = 'move'});
document.addEventListener('dragend', e => {document.querySelectorAll('.card').forEach(c => c.classList.remove('dragging','over-top','over-bottom'))});
document.addEventListener('dragover', e => {const c = e.target.closest('.card');if(!c || c.dataset.id == dragId) return;e.preventDefault();
  const r = c.getBoundingClientRect(), top = e.clientY < r.top + r.height / 2;
  document.querySelectorAll('.card').forEach(x => x.classList.remove('over-top','over-bottom'));c.classList.add(top ? 'over-top' : 'over-bottom')});
document.addEventListener('drop', async e => {
  const c = e.target.closest('.card');if(!c || !dragId || c.dataset.id == dragId) return;e.preventDefault();
  const ids = Q.waiting.map(s => s.id), from = ids.indexOf(dragId);
  const r = c.getBoundingClientRect(), top = e.clientY < r.top + r.height / 2;
  ids.splice(from, 1);
  let to = ids.indexOf(c.dataset.id) + (top ? 0 : 1);
  ids.splice(to, 0, dragId);
  const moved = Q.waiting.find(s => s.id == dragId);
  const old = Q.waiting.map(s => s.id), at = ids.indexOf(dragId);
  // moved past a deadline that is now out of order? offer the moved shoot a new due date:
  // up past a shoot due sooner (theirs may need to come earlier), or down past one due later (theirs may need to move out)
  const wentUp = Q.waiting.filter(s => old.indexOf(s.id) < from && ids.indexOf(s.id) > at);
  const wentDown = Q.waiting.filter(s => old.indexOf(s.id) > from && ids.indexOf(s.id) < at);
  // the soonest due date is always on top, so a move across another shoot's date only sticks with a new date
  const key = s => s.due || '9999';
  const dir = wentUp.some(s => key(s) < key(moved)) ? 'up'
    : wentDown.some(s => key(s) > key(moved)) ? 'down' : null;
  const id = dragId; dragId = null;
  if(dir){ render(ids); askDue(id, dir); return }   // shown where they dropped it; Keep slides it back
  if(await send({action:'order', ids})) render();
});
function askDue(id, dir){
  const s = Q.waiting.find(x => x.id == id);const li = document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);if(!s || !li) return;
  const box = document.createElement('div');box.className = 'ask';
  box.innerHTML = `<b>Moved ${dir == 'down' ? 'down' : 'up'}. New due date?</b>
    <button class="keep" data-v="keep">Keep ${s.due ? esc(nice(s.due)) : 'no due date'}</button>
    <button class="pick">Pick a date</button>
    <span class="when" hidden><input type="date" min="${Q.today}" value="${esc(s.due || '')}"><button class="go" disabled>Change date</button></span>`;
  li.appendChild(box);
  const when = box.querySelector('.when'), input = box.querySelector('input'), go = box.querySelector('.go');
  box.querySelector('.keep').onclick = () => { render(); toast(`Kept the date, so ${s.name} goes back in due-date order`) };
  box.querySelector('.pick').onclick = ev => {
    ev.target.hidden = true; when.hidden = false; input.focus();
    try{ input.showPicker() }catch(e){}   // opens the calendar where the browser allows it
  };
  input.oninput = () => { go.disabled = !input.value || input.value == s.due };
  go.onclick = async () => { if(input.value && await send({action:'due', id, due:input.value})){render();toast('Due date changed to ' + nice(input.value))} };
  li.scrollIntoView({block:'nearest', behavior:glide()});
}
function pickDue(li, s){
  // "Set a due date" on a card (Dustin, Oct 31): the calendar opens right there; a date moves the shoot into date order.
  if(li.querySelector('.ask')) return;
  const box = document.createElement('div');box.className = 'ask';
  box.innerHTML = `<b>${s.due ? 'New due date for ' + esc(s.name) + '?' : 'When is ' + esc(s.name) + ' due?'}</b>
    <span class="when"><input type="date" min="${Q.today}" value="${esc(s.due || '')}"><button class="go" disabled>${s.due ? 'Change date' : 'Save'}</button></span>
    <button class="keep">${s.due ? 'Keep ' + esc(nice(s.due)) : 'Not now'}</button>`;
  li.appendChild(box);
  const input = box.querySelector('input'), go = box.querySelector('.go');
  input.focus(); try{ input.showPicker() }catch(e){}
  input.oninput = () => { go.disabled = !input.value || input.value == s.due };
  go.onclick = async () => { if(input.value && await send({action:'due', id:s.id, due:input.value})){render();toast(s.name + ' due ' + nice(input.value))} };
  box.querySelector('.keep').onclick = () => box.remove();
  li.scrollIntoView({block:'nearest', behavior:glide()});
}
// "Add a shoot" (Dustin, Oct 31): a name and an optional date, right under the heading. No photos behind it yet.
$('#addbtn').onclick = () => { const f = $('#addform'); f.hidden = !f.hidden; if(!f.hidden){ $('#addname').focus() } };
$('#addcancel').onclick = () => { $('#addform').hidden = true; $('#addname').value = ''; $('#adddue').value = '' };
$('#addform').onsubmit = async e => {
  e.preventDefault(); const name = $('#addname').value.trim(), due = $('#adddue').value;
  if(!name){ $('#addname').focus(); return }
  if(!LIVE){ $('#added').textContent = 'This is a saved copy. Ask the Assistant to pull up your queue, then add it there.'; return }
  if(await send({action:'add', name, due})){ render(); $('#addname').value = ''; $('#adddue').value = '';
    $('#added').textContent = name + (due ? ' added, due ' + nice(due) + '.' : ' added, no due date yet.'); toast(name + ' is in your queue'); $('#addname').focus() }
  else $('#added').textContent = 'Could not add it. Tell the Assistant instead.';
};
$('#q').addEventListener('input', e => {FILTER = e.target.value; renderBelow()});
// One search for every shoot (Nicole, v26): the queue, uploaded, delivered and archived
function searchAll(){
  const f = FILTER.trim().toLowerCase();
  let n = 0;
  document.querySelectorAll('#list .card').forEach(c => { const ok = !f || (c.querySelector('.name') || c).textContent.toLowerCase().includes(f); c.style.display = ok ? '' : 'none'; if(ok) n++; });
  n += document.querySelectorAll('#alist .acard, #dlist .acard, #slist .acard').length;
  $('#nomatch').hidden = !(f && !n);
}
if(!LIVE) $('#offline').hidden = false;
render();
if(new URLSearchParams(location.search).get('try') === 'delivered' && Q.waiting.length) setTimeout(tryDelivered, 1800);
if(location.hash == '#archive') setTimeout(() => document.getElementById('archive').scrollIntoView({behavior:glide()}), 200);
// #delivered and #stored open that section and scroll to it ("show what I've delivered", "show my archived shoots")
if(location.hash == '#delivered' || location.hash == '#stored') setTimeout(() => { const d = document.getElementById(location.hash.slice(1)); d.open = true; d.scrollIntoView({behavior:glide()}) }, 200);
{ const h = document.querySelector('.homelink'); if(h && LIVE) h.onclick = e => { e.preventDefault(); goTo('/home-url', h.getAttribute('href')) } }
"""


def home_link():
    """A Home link to the Studio's home page, when its server has run (home.py; the address is kept in posting-url.txt)."""
    base = posting_base()
    if base:
        return f"<a class='homelink' href='{html.escape(base)}/home'><span aria-hidden='true'>&larr;</span><span class='long'>Back to home</span><span class='short'>Home</span></a>"
    return ""


# v42 (Nicole, Dec 15, her approved mock-up): the first-time how-to (first_time.py's look), her words
# ours (v42): "with the Assistant", not "with your Assistant" (her own Nov 22 rule, tests/the_assistant_check.py)
FIRST_LEAD = "Your editing queue keeps every shoot you need to edit in one place, so you always know what’s due next and nothing gets forgotten."
FIRST_STEPS = [("Add your shoots.", "Press + Add a shoot below and type the client’s name. Shoots you back up with the Assistant show up below too, so you can easily add them to your queue."),
               ("Give each one a due date.", "The one due soonest is always at the top, and I’ll remind you when a due date is coming up."),
               ("Check it off when the gallery is delivered.", "It moves to Delivered, and you can make posts from it whenever you’re ready.")]
FIRST_NOTE = "These steps go away once you add your first shoot."


def page_html(q):
    import first_time
    # Dustin's editing queue look (version 10, Nov 23) is back (Nicole, Dec 1, her v36 section 15); her v35 to-do list is page_html_v35
    data = json.dumps(state(q)).replace("</", "<\\/")
    words = json.dumps(page_words(), ensure_ascii=False).replace("</", "<\\/")
    when = today().strftime("%A, %B ") + str(today().day)
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(brand.title('Your shoots'))}</title><style>{look.head_css()}{V10_CSS}{first_time.CSS}.head .talk[hidden]{{display:none}}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{home_link()}{brand.bar()}"
            f"<span class='when'>{html.escape(when)}</span></div>"
            "<header class='head'><span class='eyebrow'>Editing queue</span><h1 id='count'></h1><p class='lede' id='next'></p>"
            "<span class='talk'>This is your editing queue: the client shoots you need to edit and deliver. The soonest due date is always on top, and shoots with no due date keep the order you put them in. Press Set a due date on any shoot, or drag one up or down. When a gallery is delivered, press the check mark. Not a client shoot? Take it out of your queue and it goes back to your uploaded shoots below.</span>"
            + first_time.block(FIRST_LEAD, FIRST_STEPS, FIRST_NOTE, page="queue") +
            "<div class='addrow'><button class='addbtn' id='addbtn' type='button'><span class='plus'>+</span> Add a shoot</button>"
            "<form class='addform' id='addform' hidden><input type='text' id='addname' placeholder='Client or shoot name' maxlength='80' autocomplete='off'>"
            "<input type='date' id='adddue' title='Due date (optional)'><button type='submit' class='go'>Add to the queue</button><button type='button' class='cancel' id='addcancel'>Cancel</button>"
            "<span class='hint'>The date is optional. A shoot added here has no photos behind it yet, so its card shows no previews.</span></form><p class='added' id='added'></p></div>"
            "<p class='offline' id='offline' hidden>This is a saved copy. Ask the Assistant to “pull up my queue” to check things off and change dates.</p></header>"
            "<ol class='list' id='list'></ol>"
            "<div class='findall'><label class='search'><svg viewBox='0 0 24 24'><circle cx='11' cy='11' r='7'/><path d='M20 20l-3.5-3.5'/></svg>"
            "<input id='q' type='search' data-nomag placeholder='Find a shoot' autocomplete='off'></label>"
            "<span class='findsay'>Looks through every shoot: your queue, uploaded, delivered and archived.</span></div>"
            "<p class='nomatch' id='nomatch' hidden>No shoot by that name.</p>"
            "<div class='line' id='archive'><span>Uploaded shoots</span></div>"
            "<div class='arch-head'><span class='count' id='acount'></span></div>"
            "<ul class='alist' id='alist'></ul>"
            "<details class='fold' id='delivered'><summary><span class='line'><span id='dtitle'>Delivered</span></span></summary>"
            "<p class='foldsay'>Galleries you've delivered, newest first. When you're done with one, archive it to keep this list tidy. Nothing is deleted.</p><ul class='alist' id='dlist'></ul></details>"
            "<details class='fold' id='stored'><summary><span class='line'><span id='stitle'>Archived</span></span></summary>"
            "<p class='foldsay'>Shoots you've archived. Bring one back any time.</p><ul class='alist' id='slist'></ul></details></div>"
            "<div class='toast' id='toast'></div>"
            f"<script type='application/json' id='data'>{data}</script>"
            f"<script type='application/json' id='words'>{words}</script>"
            "<script>window.FT_POST = (page, what) => fetch('/queue', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'first_time', page, what})}).catch(() => {});"
            "window.FT_AFTER = () => { if (typeof render === 'function') render(); };</script>"
            + first_time.script_tag() +
            f"<script>{V10_SCRIPT}</script></body></html>")


def write_page(q):
    HOME.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page_html(q), encoding="utf-8")
    return PAGE


# ---------- the live page ----------

def _thumb_wanted(p):
    """One small picture the queue page shows (queue-thumbs/<shoot>/<n>.jpg), checked after the address is
    decoded, part by part: the same rule as the posting server's (posting_queue.thumb_wanted). Before Nov 6 the
    check was for ".." in the address as sent, so "%2e%2e" (the same two dots, written another way) reached the
    Studio File and the queue, and "/queue-thumbs/" listed the folder (both computers)."""
    import posting_queue
    return p.startswith("/queue-thumbs/") and posting_queue.thumb_wanted(p)


class Handler(SimpleHTTPRequestHandler):
    def ours(self):
        """Was this request sent to this server by its own name (127.0.0.1 or localhost, and this port)? The queue
        page is always opened that way. A web page on another site pointed at this computer by a trick of names
        still carries its own name in Host, and is refused before anything is looked at (as the posting server)."""
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        if host in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.send_error(HTTPStatus.FORBIDDEN)
        return False

    def same_page(self):
        """A press comes from the queue page itself: an Origin, when the browser sends one, is this server's own,
        and the press is never another website's (the posting page's rule, and the pickers'). Before v26 only the
        Host was looked at, so a page on another site could press the buttons here."""
        port = self.server.server_address[1]
        origin = self.headers.get("Origin")
        if ((origin is not None and origin.strip().lower() not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"))
                or (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"):
            self.send_error(HTTPStatus.FORBIDDEN)
            return False
        return True

    def answer(self, d, code=HTTPStatus.OK):
        out = json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def list_directory(self, path):
        """Never a folder's list of files (Python's own server makes one for a folder's address)."""
        self.send_error(HTTPStatus.NOT_FOUND)
        return None

    def do_HEAD(self):
        # only for the pictures a GET would serve (no page here asks for HEAD; before Nov 6 it told any file's
        # size and date in the Studio folder)
        if not self.ours():
            return
        if _thumb_wanted(urlsplit(self.path).path):
            return super().do_HEAD()
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_GET(self):
        if not self.ours():
            return
        p = urlsplit(self.path).path
        if fresh.page_path(p) and fresh.stale() and fresh.restart(self):
            return
        if p == look.FONT_ROUTE:                # the page's font: the plugin's own DM Sans (look.py)
            return look.serve_font(self, urlsplit(self.path).query)
        if p in ("/", "/queue.html", "/queue-v35.html"):
            # /queue-v35.html: her v35 to-do list, kept for a test; nothing links to it
            body = (page_html_v35 if p == "/queue-v35.html" else page_html)(load()).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if p.startswith("/queue-thumbs/"):
            if _thumb_wanted(p):                # one small picture the page shows, nothing else
                return super().do_GET()
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if p in ("/make-posts-url", "/home-url"):
            # where "Make posts from this shoot" and "Back to home" go: the Assistant's own page server, started
            # if it is not running. Only this page asks (it starts a program).
            if not self.same_page():
                return
            base = posting_up()
            return self.answer({"url": (base + ("/make-posts" if p == "/make-posts-url" else "/home")) if base else None})
        if p == "/open":
            if not self.same_page():        # it opens a folder's window: never at another website's asking
                return
            from urllib.parse import parse_qs
            sid = parse_qs(urlsplit(self.path).query).get("id", [""])[0]
            s = next((x for x in load()["shoots"] if x["id"] == sid), None)  # only a shoot's own folder, never a path from the page
            ok, words = open_folder(s) if s else (False, "I don't know that shoot.")
            return self.answer({"ok": ok, "words": words})
        self.send_error(HTTPStatus.NOT_FOUND)  # nothing else in ~/.studio is served

    def do_POST(self):
        if not self.ours():
            return
        if urlsplit(self.path).path != "/queue":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not self.same_page():
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if not 0 <= n <= POST_CAP:          # nothing is read
            self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
            if body.get("action") == "posts":
                # Make posts from this shoot (v35): the queue itself is not changed. Only a delivered shoot has
                # the button; the look for its edited photos runs outside the queue's lock, one at a time.
                sid = body.get("id")
                q = load()
                s = next((x for x in q["shoots"] if x["id"] == sid), None) if isinstance(sid, str) else None
                if s is None:
                    raise ValueError("no such shoot")
                if s.get("status") != "finished":
                    return self.answer(state(q), HTTPStatus.CONFLICT)
                return self.answer(dict(state(q), posts=posts_for_page(sid)))
            if body.get("action") == "first_time":
                # v42 round 2: the first-time how-to was seen, or Got it (first_time.py keeps it, not the queue)
                import first_time
                try:
                    if (set(body) - {"action", "page", "what"} or body.get("page") != "queue"   # ours (v42): this page's how-to only
                            or not first_time.mark(body.get("page"), body.get("what"))):
                        raise ValueError("not a how-to we know")
                except first_time.CantRead:   # ours (v42 pc): first-time.json busy just now: a quiet answer, not the queue's "couldn't be saved"
                    return self.answer({"ok": False, "busy": True}, HTTPStatus.SERVICE_UNAVAILABLE)
                return self.answer({"ok": True})
            act = body.get("action")
            box = {"alike": None, "changed": True, "elsewhere": False}

            def change(q):
                # read, change, save as one step under the list's lock (update): two presses at once, or a press
                # and a chat command or the end of a backup, each find the other's change
                if act in ("done", "undo", "due", "requeue", "unqueue", "undue", "store", "unstore"):
                    sid = body.get("id")
                    s = next((x for x in q["shoots"] if x["id"] == sid), None) if isinstance(sid, str) else None
                    if s is None:
                        raise ValueError("no such shoot")       # a plain refusal (400), nothing changed
                    try:
                        if act == "due":
                            if not is_waiting(s):               # only a shoot in the queue has a due date
                                raise Elsewhere(f"{s['name']} is {where_words(s)}")
                            s["due"], how = due_date(body.get("due"))
                            s.pop("reminded", None)
                        else:
                            # a second press (a double click, a page a step behind the chat) finds the shoot
                            # already there: nothing is changed or saved, and the answer is the lists as they are
                            box["changed"] = press(q, act, s, due_date(body["due"])[0] if act == "requeue" and body.get("due") else
                                                   (s.get("due") if act == "undo" else None))
                    except Elsewhere:
                        box["elsewhere"] = True
                        return record_file.SAME
                elif act == "rename":
                    # Rename (Nicole, v36 section 7): only the name the queue shows. The shoot's own name, from its
                    # backup, and its folder on the drive are never changed; a page can only name a shoot by id
                    sid = body.get("id")
                    s = next((x for x in q["shoots"] if x["id"] == sid), None) if isinstance(sid, str) else None
                    if s is None:
                        raise ValueError("no such shoot")
                    box["changed"] = rename_shown(s, body.get("name"))
                    box["alike"] = same_name_as(q, s, shown_name(s)) if box["changed"] and s.get("shown") else None
                elif act == "order":
                    reorder(q, [str(i) for i in body.get("ids", [])])
                elif act == "add":
                    name = body.get("name")
                    name = " ".join(name.split()) if isinstance(name, str) else ""
                    if not name or len(name) > 80:              # the page's box stops at 80
                        raise ValueError("a name of up to 80 letters is needed")
                    add_manual(q, name, body.get("due") or None)
                else:
                    raise ValueError("no such action")
                return None if box["changed"] else record_file.SAME

            q = update(change, page=False)
            if box["elsewhere"]:
                return self.answer(state(q), HTTPStatus.CONFLICT)
            changed, alike = box["changed"], box["alike"]
            if changed:
                page_after(q)               # outside the lock
            out = state(q)
            if act == "rename":
                out["changed"] = bool(changed)              # so the page says Renamed only when something changed
                if alike is not None:                        # two shoots now read alike: the page says so
                    out["alike"] = shown_name(alike)
        except (StopIteration, ValueError, SystemExit, TypeError, AttributeError) as e:   # AttributeError: a body that isn't {...}
            self.send_error(HTTPStatus.BAD_REQUEST, str(e)[:200])
            return
        except OSError as e:
            # the queue couldn't be saved (on a PC, another program held it longer than a few seconds; a full
            # drive): an answer all the same, never a dropped connection
            say(f"queue: couldn't save the editing queue ({e.__class__.__name__}: {str(e)[:160]})")
            self.send_error(HTTPStatus.SERVICE_UNAVAILABLE, "The editing queue couldn't be saved just now")
            return
        self.answer(out)

    def log_message(self, fmt, *args):
        pass


def serve(port):
    HOME.mkdir(parents=True, exist_ok=True)
    for p in range(port, port + 20):
        try:
            srv = fresh.Server(("127.0.0.1", p), partial(Handler, directory=str(HOME)))  # Python's own on a Mac
            break
        except OSError:
            continue
    else:
        sys.exit(f"STOP: no free port between {port} and {port + 19}.")
    url = f"http://127.0.0.1:{p}/queue.html"
    (HOME / "queue-url.txt").write_text(url, encoding="utf-8")
    print(f"Editing queue: {url}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


# ---------- commands ----------

def show(q, all_=False):
    w = waiting(q)
    if not w:
        say("Nothing waiting in the editing queue.")
    for i, s in enumerate(w, 1):
        extra = f", {count_words(s)}" if count_words(s) else ""
        say(f"{i}. {shown_name(s)}: {due_words(s.get('due'))}{extra}")
    if all_:
        for title, rows in (("Uploaded shoots", uploaded(q)), ("Delivered", delivered(q)), ("Archived", stored(q))):
            say(f"{title} ({len(rows)}):")
            for s in rows:
                say(f"   {s.get('shot') or 'no date'}  {shown_name(s)}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("add"); a1.add_argument("--night", required=True); a1.add_argument("--shoot", required=True)
    a1.add_argument("--due", required=True); a1.add_argument("--name")
    a2 = sub.add_parser("add-manual"); a2.add_argument("--name", required=True); a2.add_argument("--due")
    a2.add_argument("--shot"); a2.add_argument("--folder")
    a3 = sub.add_parser("add-list"); a3.add_argument("--file", help="one name per line"); a3.add_argument("--names", help="names separated by commas")
    l = sub.add_parser("list"); l.add_argument("--all", action="store_true")
    for c in ("done", "undo", "unqueue", "undue", "store", "unstore", "where"):
        x = sub.add_parser(c); x.add_argument("which")
    mp = sub.add_parser("posts"); mp.add_argument("which", nargs="?"); mp.add_argument("--id"); mp.add_argument("--json", action="store_true")
    d = sub.add_parser("due"); d.add_argument("which"); d.add_argument("when")
    rn = sub.add_parser("rename", help="the name the queue shows for a shoot (its folder keeps its name)"); rn.add_argument("which"); rn.add_argument("--to", required=True)
    m = sub.add_parser("move"); m.add_argument("which"); m.add_argument("--to", type=int, required=True)
    sub.add_parser("options")
    r = sub.add_parser("reminders"); r.add_argument("--mark", action="store_true", help="only ones not yet sent today, and remember them")
    sub.add_parser("page")
    st = sub.add_parser("setup"); g = st.add_mutually_exclusive_group(required=True)
    g.add_argument("--on", action="store_true"); g.add_argument("--off", action="store_true")
    sub.add_parser("status")
    o = sub.add_parser("offers"); o.add_argument("--mark", action="store_true", help="remember they were offered")
    rg = sub.add_parser("register"); rg.add_argument("--night", required=True)
    sc = sub.add_parser("scan"); sc.add_argument("--place", help="look in this place too (a drive or folder backups were put away in)")
    fs = sub.add_parser("follow-settle", help="a backup was put away: what points into its day folder is told where it is now")
    fs.add_argument("--from", dest="day", required=True); fs.add_argument("--to", dest="records", required=True)
    op = sub.add_parser("open"); op.add_argument("which")
    s = sub.add_parser("serve"); s.add_argument("--port", type=int, default=8770)
    a = ap.parse_args()

    if a.cmd != "serve":
        fresh.announce()
    if a.cmd == "serve":
        write_page(load())
        return serve(a.port)
    try:
        return run_command(a)
    except Busy as e:
        # the list's lock was kept by something else for longer than this command waits: nothing was changed,
        # nothing was saved unlocked. Its own exit code, so the backup can do its last step later instead.
        say("STOP: " + e.words)
        sys.exit(BUSY_EXIT)


def run_command(a):
    """Every command but serve. A command that changes the list does it inside update(): read, change, save as
    one step under the list's lock; what it says and the page it rewrites come after, outside the lock."""
    q = load()
    got = {}
    if a.cmd == "add":
        entry, new, q = add_night_shoot(a.night, a.shoot, a.due, a.name)
        say(f"{'Added' if new else 'Updated'}: {entry['name']}, {due_words(entry['due'])}.")
    elif a.cmd == "add-manual":
        def change(q):
            got["entry"] = add_manual(q, a.name, a.due, a.shot, a.folder)
        q = update(change, page=False)
        page_after(q)
        entry = got["entry"]
        say(f"Added: {entry['name']}, {due_words(entry['due'])}.")
    elif a.cmd == "add-list":
        names = Path(a.file).read_text(encoding="utf-8").splitlines() if a.file else [n for n in (a.names or "").split(",")]

        def change(q):
            got["added"] = add_list(q, names)
            if not got["added"]:
                sys.exit("STOP: I didn't find any names in that list.")
            got["twins"] = [e.pop("dup_of", 0) for e in got["added"]]    # reported below, never kept in the list
        q = update(change, page=False)
        page_after(q)
        added = got["added"]
        say(f"Added {len(added)} shoot{'s' if len(added) != 1 else ''} to the editing queue, in this order:")
        for e, dup in zip(added, got["twins"]):
            twin = f"  (there was already a {e['name']}; this is a second one)" if dup else ""
            say(f"  {e['name']}" + (f", {due_words(e['due'])}" if e.get("due") else "") + twin)
        dated = [e for e in added if e.get("due")]
        if len(dated) < len(added):
            say("No due dates yet on the rest; they sit in this order below anything with a date. Set one on the page (Set a due date on the shoot) or just say it: \"Cassandra's due Friday.\"")
    elif a.cmd == "list":
        show(q, a.all)
    elif a.cmd in ("done", "undo"):
        def change(q):
            s = got["s"] = find(q, a.which)
            if a.cmd == "done":
                if not is_waiting(s):            # only a shoot in the queue is ticked off (as before v26)
                    got["said"] = (f"{shown_name(s)} was already delivered." if s.get("status") == "finished"
                                   else f"{shown_name(s)} isn't in the editing queue, so there is nothing to mark.")
                    return record_file.SAME
                mark_delivered(s, "claude")
            else:
                if is_waiting(s):
                    got["said"] = f"{shown_name(s)} is already in the queue."
                    return record_file.SAME
                back_in_queue(q, s, s.get("due"))
        q = update(change, page=False)
        if got.get("said"):
            say(got["said"])
            return
        page_after(q)
        s = got["s"]
        say(f"{'Delivered' if a.cmd == 'done' else 'Back in the queue'}: {shown_name(s)}.")
        if a.cmd == "done" and s.get("studio"):
            say(f"backup: {Path(s['studio'])}  shoot: {s['shoot']}")  # for the next step (finding the exports)
    elif a.cmd == "where":
        # which shoot they mean and where it is; changes nothing ("I'm done editing the beach shoot": the next
        # step needs the backup and the shoot, and the shoot stays in the queue until its gallery is delivered)
        s = find(q, a.which)
        say(f"{shown_name(s)}: {where_words(s)}" + (f", {due_words(s.get('due'))}" if is_waiting(s) else "") + ".")
        if s.get("studio"):
            say(f"backup: {Path(s['studio'])}  shoot: {s['shoot']}")
    elif a.cmd == "posts":
        # Make posts from this shoot: what the page's button does, also for the chat. Exit 0 a post kit is there
        # (made now, or already), 7 no edited photos found (as find_exports), 2 anything else.
        if a.id:
            s = next((x for x in q["shoots"] if x["id"] == a.id), None)
            if s is None:
                sys.exit("STOP: no shoot with that id.")
        elif a.which:
            s = find(q, a.which)
        else:
            sys.exit("STOP: say which shoot.")
        res = make_posts(s)
        say(json.dumps(res, ensure_ascii=False) if a.json else res["words"] + (f"\npost kit: {res['kit']}" if res.get("kit") else ""))
        sys.exit(0 if res["state"] in ("made", "there") else 7 if res["state"] == "none" else 2)
    elif a.cmd in ("unqueue", "undue", "store", "unstore"):
        # the shoot is looked for where the command would find it first (two shoots may share a word), then
        # over everything, so a repeat or a shoot that is somewhere else is named with where it is
        def change(q):
            pool = {"unqueue": waiting(q), "undue": waiting(q), "store": delivered(q), "unstore": stored(q)}[a.cmd]
            t = a.which.strip().lower()
            hits = [x for x in pool if x["id"] == a.which or t in x["name"].lower() or t in shown_name(x).lower()]
            exact = [x for x in hits if x["id"] == a.which or t in (x["name"].lower(), shown_name(x).lower())]
            hits = exact[:1] or hits
            if len(hits) > 1:
                sys.exit("STOP: more than one shoot matches '" + a.which + "': " + "; ".join(x["name"] for x in hits) + ". Say which.")
            s = got["s"] = hits[0] if hits else find(q, a.which)
            try:
                got["changed"] = press(q, a.cmd, s)
            except Elsewhere:
                sys.exit(f"STOP: {shown_name(s)} is {where_words(s)}, so there is nothing to " +
                         {"unqueue": "take out of the queue.", "store": "archive: only a delivered shoot can be archived.",
                          "undue": "take a due date off: only a shoot in the queue has one.",
                          "unstore": "bring back: it isn't archived."}[a.cmd])
            return None if got["changed"] else record_file.SAME
        q = update(change, page=False)
        s = got["s"]
        if not got["changed"]:          # asked twice: nothing changed, and that is fine
            say({"unqueue": f"{shown_name(s)} is already out of your queue.", "store": f"{shown_name(s)} is already archived.",
                 "undue": f"{shown_name(s)} has no due date.",
                 "unstore": f"{shown_name(s)} is already in Delivered."}[a.cmd])
            return
        was = s.get("due_before")
        page_after(q)
        say({"unqueue": f"{shown_name(s)} is out of your queue. It's back in Uploaded shoots.",
             "undue": f"{shown_name(s)}: no due date now" + (f" (it was {nice_day(was)})." if was else "."),
             "store": f"Archived: {shown_name(s)}. Nothing is deleted; it can come back any time.",
             "unstore": f"Back in Delivered: {shown_name(s)}."}[a.cmd])
    elif a.cmd == "rename":
        # the name the queue shows, in any list (Nicole, v36 section 7). Never the folder, never the backup's records.
        def change(q):
            s = got["s"] = find(q, a.which)
            got["before"] = shown_name(s)
            try:
                got["changed"] = rename_shown(s, a.to)
            except ValueError as e:
                sys.exit(f"STOP: {e}.")
            return None if got["changed"] else record_file.SAME
        q = update(change, page=False)
        s, before = got["s"], got["before"]
        if not got["changed"]:
            say(f"{before} is already called that in your queue.")
            return
        page_after(q)
        if s.get("shown"):
            say(f"Renamed: {before} is {shown_name(s)} in your queue now. Your folder keeps its name.")
        else:
            say(f"{shown_name(s)} shows its own name again in your queue. Your folder keeps its name.")
        other = same_name_as(q, s, shown_name(s))
        if other is not None:       # two shoots now read alike: say so, and how to tell them apart
            say(f"Another shoot is called that too ({alike_words(other)}), so the two read alike in your queue. "
                f"To tell them apart, say the shoot's own name, or its id: {s['id']}.")
    elif a.cmd == "due":
        def change(q):
            s = got["s"] = find(q, a.which, include_finished=False)
            s["due"], how = due_date(a.when)
            s.pop("reminded", None)
        q = update(change, page=False)
        page_after(q)
        s = got["s"]
        say(f"{shown_name(s)}: now {due_words(s['due'])}.")
    elif a.cmd == "move":
        def change(q):
            s = got["s"] = find(q, a.which, include_finished=False)
            ids = [x["id"] for x in waiting(q) if x["id"] != s["id"]]
            got["want"] = max(0, min(len(ids), a.to - 1))
            ids.insert(got["want"], s["id"])
            reorder(q, ids)
        q = update(change, page=False)
        page_after(q)
        s, want = got["s"], got["want"]
        w = waiting(q)
        at = [x["id"] for x in w].index(s["id"])
        if at != want:  # soonest due is always on top, so a move across due dates needs a new date
            other = w[want]
            say(f"{shown_name(s)} is {due_words(s.get('due'))} and {shown_name(other)} is {due_words(other.get('due'))}, "
                f"so the soonest stays on top. To move {shown_name(s)} there, give it a new due date.")
        show(q)
    elif a.cmd == "options":
        say(json.dumps(options(q)))
    elif a.cmd == "reminders":
        hits = heads_up(q)
        if a.mark:
            def change(q):
                stamp = today().isoformat()
                got["hits"] = [(n, s) for n, s in heads_up(q) if s.get("reminded") != stamp]
                for _, s in got["hits"]:
                    s["reminded"] = stamp
                return None if got["hits"] else record_file.SAME
            update(change, page=False)
            hits = got["hits"]
        for n, s in hits:
            say(f"{shown_name(s)} is {due_words(s['due'])}.")
    elif a.cmd == "page":
        say(str(write_page(q)))
    elif a.cmd == "setup":
        def change(q):
            q["enabled"] = bool(a.on)
        update(change, page=False)
        say("The editing queue is on." if a.on else "No editing queue. Ask any time to turn it on.")
    elif a.cmd == "status":
        say("on" if q.get("enabled") else ("off" if "enabled" in q else "never asked"))
    elif a.cmd == "register":
        # the backup's last step: it waits its turn for up to a minute. Small pictures are copied before the lock
        # is taken, so a press on the queue page meanwhile is answered at once.
        n, q = register(a.night)
        page_after(q)
        say(f"{n} shoot{'s' if n != 1 else ''} added, in Uploaded shoots." if n else "Those shoots were already there.")
    elif a.cmd == "scan":
        import studio_file
        studio_file.load()
        if studio_file.cant_read():     # T20: which drive to look on is in the settings
            sys.exit("STOP: " + studio_file.CANT_READ)
        total = 0
        for night in nights_known(a.place):
            try:
                total += register(night, wait=PRESS_WAIT)[0]     # each backup its own read, change, save
            except Busy:
                raise     # the list is busy: stop here and say so (what was added stays; run it again)
            except (SystemExit, OSError, ValueError, KeyError):
                continue  # a night that never finished, or a drive that is not plugged in
        q = update(lambda q: None, page=False)      # the list as it is now (and, the first time ever, an empty list saved)
        page_after(q)
        say(f"Found {total} shoot{'s' if total != 1 else ''} not on the queue page yet; added. {len(archive(q))} in all, {len(waiting(q))} in the queue.")
    elif a.cmd == "follow-settle":
        rows, kits, left = follow_settle(a.day, a.records)
        say((f"{rows} shoot{'s' if rows != 1 else ''} and {kits} post kit{'s' if kits != 1 else ''} follow the backup to where it was put away."
             if rows or kits else "Nothing pointed at the day folder." if not left else "None of this backup's shoots pointed at the day folder.")
            + (OUR_CHAT_WORDS["not_its"].format(n=f"{left} shoot{'s' if left != 1 else ''}", was="was" if left == 1 else "were", it="it" if left == 1 else "they") if left else ""))
    elif a.cmd == "open":
        ok, words = open_folder(find(q, a.which))
        say(words)
        if not ok:
            sys.exit(1)
    elif a.cmd == "offers":
        # delivered on the page and not yet offered; not one they have since archived (put away: it waits, unmarked,
        # and is offered once if it is brought back)
        def pick(q):
            return [s for s in delivered(q) if s.get("finished_by") == "page" and not s.get("offered")]
        hits = pick(q)
        if a.mark:
            def change(q):
                got["hits"] = pick(q)
                for s in got["hits"]:
                    s["offered"] = datetime.now().isoformat(timespec="seconds")
                return None if got["hits"] else record_file.SAME
            update(change, page=False)
            hits = got["hits"]
        for s in hits:
            say(f"{shown_name(s)}" + (f"  (backup: {s['studio']}  shoot: {s['shoot']})" if s.get("studio") else ""))


if __name__ == "__main__":
    main()
