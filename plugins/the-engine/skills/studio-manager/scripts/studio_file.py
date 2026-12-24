#!/usr/bin/env python3
"""The Studio File: what the Studio knows about the photographer, asked once, on the first
run, and never again. Lives in ~/.studio/ as studio.json (what the scripts
read) with a plain-words mirror in studio-file.md (what they can read).

    python3 studio_file.py show
    python3 studio_file.py drives                         the drives it can see, to pick from
    python3 studio_file.py defaults [--drive "<path>"] [--computer] [--dry-run]
                                                          the first backup's setup, chosen by itself (asks nothing)
    python3 studio_file.py set --drive "/Volumes/Big Kahuna" [--second "/path"] \
        [--example "2026-10-18 Smith Family" | --folder-pattern "{shoot}, {date}" --date-format "%b %-d %Y"] \
        [--file-names original|shoot]
    python3 studio_file.py pattern "Smith Family - 10.18.26"    show what a pasted example teaches it
    python3 studio_file.py render "Smith Family" 2026-10-18     the folder name their pattern gives

Naming: a folder pattern made of {shoot} and {date}, with a strftime format
for the date, worked out from an example folder name they paste (so their
drive looks the same before and after the Studio) or picked from two
offered patterns. Photos either keep their original frame names or take the
shoot's name with a running number ("shoot").
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import record_file  # noqa: E402  (a record saved whole, and "can't read it" told apart from "nothing there")
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
JSON = HOME / "studio.json"
MD = HOME / "studio-file.md"
PREV = HOME / "studio.prev.json"      # the Studio File as it was before the last save (drive safety, Dec 23)

# Lines of ours, drafts (drive safety, Dec 23).
CANT_READ = "I can't read your settings right now, so I haven't changed anything. Tell the Assistant."
CARD_WORDS = "That is a memory card. Photos belong on a drive that never gets formatted."   # as the home page box says it
FOUND_WORDS = ("I found an Assistant folder on one of your drives from before. Say hi to the Assistant and it will "
               "pick it up.")
OUR_WORDS = {
    # a save of the settings that the computer refused (T20): nothing was changed
    "not_saved": "I couldn't save that just now, so your settings are as they were. Try again in a moment.",
    # something else the computer refused while a command ran (not a save): it claims nothing about the settings
    "trouble": "Something on this computer got in the way just now. Tell the Assistant.",
    # the Assistant folder on file isn't there, and one is on a plugged-in drive (said to the Assistant, in the chat)
    "home_lost": ("The Assistant folder on file is {was}, and it isn't there. If they say this one is it (a drive that was "
                  "renamed), on their yes:  posts.py setup --home \"{home}\"   Nothing is moved or copied."),
    # a drive left off a list, or refused, because it has a camera folder at its top (T5): the reason, and the way out
    "card_like": "{name} has a camera folder ({folder}) at its top, so I'm treating it as a memory card. "
                 "If it is your photo drive, say so.",
    # a different drive sits where the saved one was (T8, a Mac)
    "other_session": "The drive called {name} that is plugged in today is not the one your photos go on. Plug that "
                     "one in. If this is your new drive, pick it again in the box, or tell the Assistant.",
    "other_second": "The drive called {name} that is plugged in today is not the one your second copies go on. Plug "
                    "that one in. If this is your new drive, pick it again, or tell the Assistant.",
    "followed": "{name} is plugged in under another name today, so photos go to it where it is now.",
    "found_named": "I found an Assistant folder on {drive} from before. Say hi to the Assistant and it will pick it up.",
    "mine_no_id": "I can't tell that drive apart from others by its own ID, so I can't remember it as yours.",
    "mine_not_needed": "That drive has no camera folder at its top, so it is already treated as a drive. Nothing to remember.",
    "mine_not_there": "That drive is not plugged in right now.",
    "mine_own_disk": "That is this computer's own disk, which is never taken for a memory card.",
    "adopt_drive_on_file": "A place for your photos is already on file, so I left it as it is.",
    "adopt_home_on_file": "An Assistant folder is already on file, so I left it as it is.",
    "adopt_not_home": "That is not an Assistant folder I can see.",
    "adopt_not_place": "That is not a folder I can see.",
}

# The folders the Assistant itself makes (posts.py: HOME_NAME and the folder it was called before; CONTENT_NAME and
# its two earlier names). Here as constants so find_existing() needs nothing from posts.py; a test holds them equal.
ASSISTANT_NAMES = ("The Assistant", "The Studio")
CONTENT_NAMES = ("Your Content", "Your content", "Content")
RECORDS_NAME = ".studio"      # the hidden folder beside the shoots that keeps the backups' records (where.RECORDS; the test holds them equal)


class Unreadable(record_file.Unreadable):
    """The Studio File is there and could not be read (or was only read from its version before while the real
    file was in use), so nothing may be saved over it. An OSError; `words` is CANT_READ."""
    words = CANT_READ

    def __init__(self, path=None, why=""):
        super().__init__(path or JSON, why)


class NotSaved(OSError):
    """The computer refused the save of the Studio File itself (a full disk, a folder that can't be written to).
    A save is whole or not at all, so the settings on the drive are exactly as they were. Raised by save() in
    place of the plain OSError (it is one), so a command can tell "the save failed" from any other trouble."""


class _NotRead(dict):
    """What load() and peek() hand back when the Studio File is there and could not be read ("busy" or
    "unreadable"): {} or, for looking only, the version before. A dict in every way; save() refuses one whatever
    has been read since, so settings that are not the real ones are never saved over the real ones."""

# The two ways offered. 1 is the one every new backup gets (Nicole and Dustin, Nov 22 to 23: the shoot's name,
# then the date, no periods: "Aurora_11-22-26"); 2 is year first, for anyone who wants folders in date order.
OFFERED = [
    {"label": "Smith Family_10-18-26", "folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y"},
    {"label": "2026-10-18 Smith Family", "folder_pattern": "{date} {shoot}", "date_format": "%Y-%m-%d"},
]
# What was offered before Nov 23. A Studio File still on one of these moves to OFFERED[0] once, for its next
# backups (Nicole, Nov 23: "all new name"). Folders already on a drive are never renamed by this.
OFFERED_BEFORE = [
    ("{date} {shoot}", "%Y-%m-%d"),
    ("{shoot}, {date}", "%b %-d %Y"),
]
NAMING_SINCE = 9   # the version whose naming a Studio File has been brought to (so a later choice is never undone)
# How photos are named when they are backed up (Nicole, v35 section 7 item 8: "we shouldn't be renaming the photo
# names... it should back up just the regular file names"): "original" keeps the camera's own names; "shoot" is the
# earlier way (Smith_0001_IMG_4471.CR2), kept for a photographer who asked for it in the chat
# (`studio_file.py set --file-names shoot`, which marks the choice as theirs: "file_names_chosen").
FILE_NAMES_DEFAULT = "original"
FILES_SINCE = 12   # the version whose photo naming a Studio File has been brought to ("files_since": never switched twice)

# date spellings a photographer might use in a folder name, most specific first
DATE_FORMS = [
    (r"(?<![A-Za-z0-9])(\d{4})-(\d{2})-(\d{2})(?![A-Za-z0-9])", "%Y-%m-%d"),
    (r"(?<![A-Za-z0-9])(\d{4})_(\d{2})_(\d{2})(?![A-Za-z0-9])", "%Y_%m_%d"),
    (r"(?<![A-Za-z0-9])(\d{4})\.(\d{2})\.(\d{2})(?![A-Za-z0-9])", "%Y.%m.%d"),
    (r"(?<![A-Za-z0-9])(\d{4})(\d{2})(\d{2})(?![A-Za-z0-9])", "%Y%m%d"),
    (r"(?<![A-Za-z0-9])(\d{1,2})-(\d{1,2})-(\d{4})(?![A-Za-z0-9])", "%m-%d-%Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})\.(\d{1,2})\.(\d{4})(?![A-Za-z0-9])", "%m.%d.%Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})_(\d{1,2})_(\d{4})(?![A-Za-z0-9])", "%m_%d_%Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})-(\d{1,2})-(\d{2})(?![A-Za-z0-9])", "%m-%d-%y"),
    (r"(?<![A-Za-z0-9])(\d{1,2})\.(\d{1,2})\.(\d{2})(?![A-Za-z0-9])", "%m.%d.%y"),
    (r"(?<![A-Za-z0-9])(\d{2})(\d{2})(\d{2})(?![A-Za-z0-9])", "%m%d%y"),
    (r"(?<![A-Za-z0-9])(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})(?![A-Za-z0-9])", "%B %-d, %Y"),
    (r"(?<![A-Za-z0-9])(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}) (\d{4})(?![A-Za-z0-9])", "%B %-d %Y"),
    (r"(?<![A-Za-z0-9])(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.? (\d{1,2}), (\d{4})(?![A-Za-z0-9])", "%b %-d, %Y"),
    (r"(?<![A-Za-z0-9])(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.? (\d{1,2}) (\d{4})(?![A-Za-z0-9])", "%b %-d %Y"),
    (r"(?<![A-Za-z0-9])(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})(?![A-Za-z0-9])", "%-d %b %Y"),
    (r"(?<![A-Za-z0-9])(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})(?![A-Za-z0-9])", "%B %Y"),
    (r"(?<![A-Za-z0-9])(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})(?![A-Za-z0-9])", "%b %Y"),
    (r"(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])", "%Y"),
]


def newer_naming(sf):
    """Bring a Studio File's naming to today's, once. True when something changed. A naming that was one of the
    two offered before Nov 23 becomes OFFERED[0]; a way of their own (learned from a folder they pasted) is left
    exactly as it is. Either way the file is marked, so choosing year first later on the report sticks."""
    n = sf.get("naming")
    if not isinstance(n, dict) or not n.get("folder_pattern") or n.get("since"):
        return False
    if (n.get("folder_pattern"), n.get("date_format")) in OFFERED_BEFORE:
        n.update(OFFERED[0])
        n.pop("example", None)
        sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                           "Folders for new backups are now named like Smith Family_10-18-26. "
                                           "Folders already on your drive keep their names."})
    n["since"] = NAMING_SINCE
    return True


def camera_names(naming=None):
    """Do photos keep the camera's own names when they are backed up? `naming` is a Studio File's naming (read
    afresh when left out). The one place that knows the default, so no script spells it out for itself."""
    if naming is None:
        naming = load().get("naming") or {}
    return (naming or {}).get("file_names", FILE_NAMES_DEFAULT) == "original"


def newer_file_names(sf):
    """Bring a Studio File's photo naming to today's, once. True when something changed. Until version 12 every
    setup wrote "shoot" by itself (nobody was asked), so a file still saying "shoot" with no mark that the
    photographer chose it switches to the camera's own names for its NEXT backups; one they set in the chat since
    (`set --file-names shoot` marks "file_names_chosen") is left exactly as it is. Either way the file is marked,
    so it is never switched again. Photos already on a drive are never renamed by this."""
    n = sf.get("naming")
    if not isinstance(n, dict) or n.get("files_since"):
        return False
    if n.get("file_names") == "shoot" and not n.get("file_names_chosen"):
        n["file_names"] = FILE_NAMES_DEFAULT
        sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                           "Photos from new backups keep the camera's own names. "
                                           "Photos already on your drive keep the names they have."})
    n["files_since"] = FILES_SINCE
    return True


_STATE = {"how": None}     # how the last read of the Studio File went (state())
_BAD = {"version": None}   # the version of studio.json (size, time) that last read as damaged or in use


def _version():
    try:
        st = os.stat(JSON)
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def _read(wait=1.0):
    """(the Studio File, how it was read), with no side effect at all. how:
      "ok"          read.
      "none"        there is no Studio File and no version before: a first-timer.
      "prev"        the file is damaged (cut short, not a record), or MISSING while its version before is there
                    (a save that was cut off: the Assistant never deletes the Studio File, so that is never a
                    first-timer); read from the version before. The next save puts it right.
      "busy"        the file is in use this instant (a PC, while another program puts a new one in place); read
                    from the version before when there is one, FOR LOOKING ONLY.
      "unreadable"  the file is damaged and there is no version before: {} is handed back, as before.
    A file that is empty, cut short or in use is looked at again for about a second before it is called that
    (record_file.look). That patience is given once per version of the file: the same file (same size and time)
    that already read as damaged or in use is looked at once, with no wait, so a page that reads the settings
    sixteen times does not wait sixteen seconds."""
    before = _version()
    if before is not None and before == _BAD["version"]:
        wait = 0.0
    state, sf = record_file.look(JSON, dict, wait)
    if state in ("damaged", "busy"):
        after = _version()
        _BAD["version"] = after if after == before else None    # changed meanwhile: the next read is patient again
    else:
        _BAD["version"] = None
    if state == "ok":
        return sf, "ok"
    pstate, prev = record_file.look(PREV, dict, 0.3 if wait else 0.0)
    if state == "missing":
        return (prev, "prev") if pstate == "ok" else ({}, "none")
    if pstate == "ok":
        return prev, ("prev" if state == "damaged" else "busy")
    return {}, ("unreadable" if state == "damaged" else "busy")


def load():
    """The Studio File. Never raises, and never hands back {} for a file that is damaged while a good version
    before exists (then it is the version before). Ask state() or cant_read() how the read went before treating
    "no Studio File" as a first-timer, or before changing a setting."""
    sf, how = _read()
    _STATE["how"] = how
    if how in ("busy", "unreadable"):
        sf = _NotRead(sf)     # not the real settings: save() refuses these whatever is read afterwards
    if sf and (newer_naming(sf) | newer_file_names(sf)) and how in ("ok", "prev"):
        try:
            save(sf)
        except OSError:
            pass     # a Studio File that can't be written today is still read the new way
    return sf


def peek():
    """The Studio File, read with no side effect at all on the drive: the one-time naming switch is applied to the
    copy handed back and never saved. For look-only commands. state() and cant_read() answer for this read too."""
    sf, how = _read()
    _STATE["how"] = how
    if how in ("busy", "unreadable"):
        sf = _NotRead(sf)
    if sf:
        newer_naming(sf)
        newer_file_names(sf)
    return sf


def state():
    """How the last read of the Studio File went: "ok", "none", "prev", "busy" or "unreadable" (see _read).
    Looks now when nothing has read it yet."""
    if _STATE["how"] is None:
        _STATE["how"] = _read(0.3)[1]
    return _STATE["how"]


def cant_read():
    """True when the Studio File is there and could not be read ("busy" or "unreadable"): the one thing to ask
    before treating "no Studio File" as a first-timer or changing a setting."""
    return state() in ("busy", "unreadable")


def save(sf, afresh=False):
    """Save the Studio File whole (studio.json, then its plain-words mirror), keeping the version before as
    studio.prev.json. Raises Unreadable (an OSError) when the settings handed over are ones load() gave back
    for a Studio File it could not read (whatever has been read since), or when cant_read() is true now: a
    Studio File that could not be read is never saved over, and settings read from the version before while the
    real file was busy are never saved back over the newer file.
    Raises NotSaved (an OSError) when the computer refuses the save itself: the file is then exactly as it was.
    The mirror (studio-file.md) is not the record: if only it can't be written, the save has still happened and
    nothing is raised.
    afresh=True is adopt()'s alone: new settings (never ones load() could not read) go in over a Studio File
    that is damaged with no version before; the damaged file's bytes are kept beside it, and it is never moved
    away first."""
    if isinstance(sf, _NotRead):
        raise Unreadable()
    if cant_read() and not (afresh and state() == "unreadable"):
        raise Unreadable()
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        sf["updated"] = datetime.now().isoformat(timespec="seconds")
        if isinstance(sf.get("naming"), dict) and sf["naming"].get("folder_pattern"):
            sf["naming"].setdefault("since", NAMING_SINCE)
        if isinstance(sf.get("naming"), dict) and sf["naming"].get("file_names"):
            sf["naming"].setdefault("files_since", FILES_SINCE)     # written today: today's rule, never switched later
        record_file.write_whole(JSON, sf, prev=PREV, indent=1, ensure_ascii=False)
    except record_file.Unreadable:
        raise                                  # the file would not open at the moment of the save: nothing changed
    except OSError as e:
        raise NotSaved(*e.args) from e
    _STATE["how"] = "ok"
    _BAD["version"] = None
    try:
        record_file.write_text_whole(MD, as_markdown(sf))
    except OSError:
        pass                                   # the settings are saved; the mirror is written again by the next save


def own_disk_full():
    """Plain words when the computer's own disk (where the Assistant keeps its own records) has under 50 MB free,
    else None. One cheap question a command asks before it starts."""
    return this_computer.own_disk_full(HOME)


def _say_label(d, key):
    """A drive's name is written beside its path only on a PC (where the path is a letter), as before; on a Mac
    the name is in the path itself, though the name is now kept on file there too."""
    return bool(this_computer.WINDOWS and d.get(f"{key}_label"))


CLIENT_NOTES = False   # True puts "Client notes written ..." back in the glance (notes to clients were taken out Nov 23)


def as_markdown(sf):
    d, n = sf.get("drives", {}), sf.get("naming", {})
    import brand
    who = brand.name()
    lines = ["# Studio File", "", f"What {who} knows about you. Asked once; change any line by telling {who}.", ""]
    if sf.get("name"):
        lines += [f"- You call your helper **{sf['name']}**.", ""]
    lines += [
             "## Drives", "",
             f"- Sessions go on: `{d.get('session', '(not set)')}`" + (f" ({d['session_label']})" if _say_label(d, "session") else ""),
             (f"- Second copy: `{d.get('second')}`" + (f" ({d['second_label']})" if _say_label(d, "second") else ""))
             if d.get("second") and second_remembered() else SECOND_EACH_TIME_MD, "",
             "## Naming", ""]
    if n.get("folder_pattern"):
        lines += [f"- Shoot folders look like: **{render(n, 'Smith Family', date(2026, 10, 18))}**",
                  f"- Pattern: `{n['folder_pattern']}` with the date as `{n['date_format']}`"
                  + (f", learned from your example `{n['example']}`" if n.get("example") else "")]
    else:
        lines += ["- Shoot folders: (not set)"]
    lines += [f"- Photos: {'keep the names your camera gave them' if camera_names(n) else 'take the shoot name and a running number, with the original frame name kept at the end'}",
              ]
    # Notes to clients are no longer written with a backup (Nicole and Dustin, Nov 23), so nothing about them is
    # shown unless this photographer had set up how they write before; that is kept, never thrown away.
    c = sf.get("note", {})
    if c and c.get("on"):
        lines += ["", "## Client notes", ""]
        tones = {"warm": "warm and personal", "plain": "short and plain", "playful": "playful"}
        lines += ["- How you write to clients, kept from before (notes to clients are no longer written with a backup).",
                  "- Written to match a note you sent before:" if c.get("sample") else f"- Tone: {tones.get(c.get('tone', 'warm'), 'warm and personal')}"]
        if c.get("sample"):
            lines += ["", "  > " + c["sample"].strip().replace("\n", "\n  > "), ""]
        lines += [f"- Signed: {c['sign_off']}" if c.get("sign_off") else "- Sign-off: (not set)"]
    if sf.get("notes"):
        lines += ["", "## Notes", ""] + [f"- {x['on']}: {x['note']}" for x in sf["notes"]]
    lines += ["", f"_Updated {sf.get('updated', '')}_", ""]
    return "\n".join(lines)


PHOTO_EXT = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".jpg", ".jpeg", ".heic", ".tif", ".tiff"}
# Whole words only (Nov 19 review: as letters inside a word, "raw" made Drawings a shoot folder, "work" Homework
# and "photo" an Apple Photos library).
SHOOT_WORDS = re.compile(r"(?<![a-z])(photo ?shoots?|shoots?|sessions?|clients?|weddings?|photos?|photography|raws?|jobs?)(?![a-z])")
# Never where shoots go, whatever is inside: a package (Finder shows it as one file, so nothing put inside it can
# be browsed), and folders named for something else that often holds dated folders too.
PACKAGES = (".photoslibrary", ".photolibrary", ".aplibrary", ".lrlibrary", ".lrdata", ".lrcat-data", ".cocatalog",
            ".cosessiondb", ".fcpbundle", ".imovielibrary", ".tvlibrary", ".musiclibrary", ".app", ".sparsebundle",
            ".backupbundle", ".bundle", ".pkg", ".framework", ".logicx", ".band", ".dvdmedia")
NOT_SHOOTS = re.compile(r"(?<![a-z])(backups?|back ?ups?|time machine|exports?|exported|delivered|deliver(y|ies)|finals?|"
                        r"edit(s|ed)?|librar(y|ies)|catalogs?|trash|downloads?|installers?|applications?)(?![a-z])")
# A memory card is never a drive, whichever camera wrote it: these sit at the top of a card.
CARD_FOLDERS = ("DCIM", "PRIVATE/M4ROOT", "PRIVATE/AVCHD", "PRIVATE/SONY", "AVCHD", "M4ROOT", "XDROOT", "CONTENTS/CLIPS001",
                "MP_ROOT", "AVF_INFO")
# a year-first date, a bare year, or the date our own folders end in since Nov 23 ("Aurora_11-22-26")
DATED = re.compile(r"(19|20)\d\d[-._ ]?\d\d[-._ ]?\d\d|\b(19|20)\d\d\b|(?<![0-9])\d{1,2}-\d{1,2}-\d{2}(?![0-9])")


def _looks_like_shoot(folder, limit=40):
    """A folder of dated subfolders, or of photos, is a shoot folder. Returns (score, shoots)."""
    dated = photos = subs = 0
    try:
        for i, p in enumerate(folder.iterdir()):
            if i >= limit:
                break
            if p.name.startswith("."):
                continue
            if p.is_dir():
                subs += 1
                if DATED.search(p.name):
                    dated += 1
            elif p.suffix.lower() in PHOTO_EXT:
                photos += 1
    except OSError:
        return 0, 0
    return dated * 3 + (2 if photos >= 5 else 0) + (1 if subs >= 3 else 0), subs


def shoot_folders(drive, limit=2):
    """Top-level folders on a drive that look like where their shoots live, best first, at most `limit`."""
    found = []
    try:
        tops = [p for p in Path(drive).iterdir() if p.is_dir() and not p.name.startswith(".")]
    except OSError:
        return []
    for p in tops[:60]:
        if p.name in ("Backups.backupdb", "System Volume Information", "$RECYCLE.BIN"):
            continue
        low = p.name.lower()
        if low.endswith(PACKAGES) or p.is_symlink():
            continue   # a package or a link: never offered, never chosen
        score, subs = _looks_like_shoot(p)
        named = bool(SHOOT_WORDS.search(low))
        if named:
            score += 2
        if score >= 3:
            # sure: sure enough to be chosen with nobody asked (the first backup, and the report's next drive).
            # It must be named for shoots, not named for something else, and have folders in it. Anything less
            # is only ever a suggestion beside a question; unasked, photos go right on the drive, in plain sight.
            found.append({"path": str(p), "name": p.name, "shoots": subs, "score": score,
                          "sure": named and not NOT_SHOOTS.search(low) and subs >= 2})
    found.sort(key=lambda f: -f["score"])
    return found[:limit]


def looks_like_card(top):
    """True when this folder is the top of a memory card: one of the folders a camera makes sits there. A card
    formatted on the computer and never put in a camera has none of them; see maybe_card in drives()."""
    top = Path(top)
    for rel in CARD_FOLDERS:
        try:
            if top.joinpath(*rel.split("/")).is_dir():
                return True
        except OSError:
            return True    # it will not even say: never treated as a drive
    return False


def card_above(path):
    """The top of the memory card a folder is on (the folder itself, or one above it, up to the top of its
    drive), or None when it is not on a card."""
    try:
        p = Path(path).expanduser().resolve()
    except OSError:
        p = Path(path).expanduser()
    for q in (p, *p.parents):
        if q == q.parent:
            break          # the very top of the computer's own disk is never a card
        if looks_like_card(q):
            return q
        try:
            if os.path.ismount(str(q)):
                break
        except OSError:
            break
    return None


# ---------------------------------------------------------------- the memory-card tests (there are two, on purpose)
#
# card_above() and looks_like_card() above are the OLD test, asked only where it was asked before Dec 23:
# set_backup_place, a drive named for the first backup in choose_defaults, and second_copy.preflight (each through
# card_for_place, which also honours "this drive is mine"). card_above walks up from a folder and calls it a card
# if any folder above it holds a camera folder: right for "may photos be put here?", wrong for anything else (a
# card copied by hand into a folder on a drive, a backup's own day folder before it is sorted and a camera folder
# dragged into Pictures all answer "card").
# is_card() is the test for EVERY NEW PLACE: the top of the drive must look like a card.

def card_folder_at(top):
    """The camera folder that makes this folder look like the top of a memory card ("DCIM"), or None."""
    top = Path(top)
    for rel in CARD_FOLDERS:
        try:
            if top.joinpath(*rel.split("/")).is_dir():
                return rel
        except OSError:
            return rel
    return None


def _drive_top(path):
    """The top of the plugged-in drive a path is on, or None when it is on the computer's own disk (or on no
    drive that is plugged in). With the tests' pretend drives, anything not on one of them is the computer's own
    disk (as on_internal_disk has it)."""
    row, _ = this_computer._volume_at(path)
    if row is not None and not row.get("system"):
        return Path(row["path"])
    if this_computer._pretend_volumes() is not None or on_internal_disk(path):
        return None
    top = this_computer._mount_of(path)      # a drive the computer mounts somewhere volumes() does not list
    if not top or top == os.path.abspath(os.sep):
        return None
    return Path(top)


def _quiet():
    """The Studio File for a quick look (the two marks, the saved drives): no side effect, and state() is left
    as it was."""
    return _read(0.3)[0]


def _marked_id(kind, drive_id, sf=None):
    rows = ((_quiet() if sf is None else sf).get("drives") or {}).get(kind) or []
    return bool(drive_id) and any(isinstance(r, dict) and str(r.get("id")) == str(drive_id) for r in rows)


def _marked(kind, path, sf=None):
    """Is the drive `path` is on carrying this mark ("mine" or "asked")? A drive is known by its own ID, so the
    computer is only asked for one when something is marked at all."""
    sf = _quiet() if sf is None else sf
    if not ((sf.get("drives") or {}).get(kind) or []):
        return False
    return _marked_id(kind, this_computer.drive_id(path), sf)


def mine(path, sf=None):
    """Did they say "this drive is mine even though it has camera folders at its top"? (drives.mine in the Studio
    File, set by mark_mine / `set --mine`.) The only mark is_card, card_for_place, cards_in and drives() honour.
    A card's ID changes when it is formatted, so a yes never outlives a format."""
    return _marked("mine", path, sf)


def asked(path, sf=None):
    """Were they asked about this drive, and said yes (drives.asked, set by mark_asked)? It only stops the same
    question being asked again; it never makes a card a drive (is_card ignores it), and it no longer counts the
    moment that drive shows camera folders at its top."""
    if not _marked("asked", path, sf):
        return False
    top = _drive_top(path)
    return top is not None and not looks_like_card(top)


def _backups_at(top, most=500):
    """How many backups' hidden records sit at the top of this drive (<top>/.studio/<backup>/ with a list of
    files or the put-away mark). A look at names only; nothing is opened."""
    n = 0
    try:
        for i, r in enumerate(sorted(os.listdir(Path(top) / RECORDS_NAME))):
            if i >= most:
                break
            d = Path(top) / RECORDS_NAME / r
            if (d / "settled.json").is_file() or (d / "manifest.json").is_file():
                n += 1
    except OSError:
        return 0
    return n


def _assistant_folder(folder):
    """(True, the content folder's name or None) when this folder is one the Assistant made: it holds a content
    folder under one of its names, or the Assistant's own hidden folder. Exact names, as the drive lists them."""
    inner = this_computer.listing(folder)
    if inner is None:
        return False, None
    content = next((c for c in CONTENT_NAMES if c in inner and (Path(folder) / c).is_dir()), None)
    return bool(content or ".studio" in inner), content


def in_use(top, sf=None):
    """True when this drive is one the Assistant already uses: it is the saved photo drive or second drive in the
    Studio File (and not known by its own ID to be a different drive at that path), or holds an Assistant folder,
    or holds the hidden records of at least one backup at its top. A look at the top of the drive only; nothing
    written."""
    top = Path(top)
    d = ((_quiet() if sf is None else sf).get("drives") or {})
    for key in ("session", "second"):
        if d.get(key) and _inside(d[key], top):
            # The saved path alone is not the saved drive: when that drive's own ID is on file and the drive at
            # this path today has another, it is positively a different drive (a card called Untitled where a
            # photo drive called Untitled was) and does not count.
            sid = d.get(f"{key}_id")
            here = this_computer.drive_id(top) if sid else None
            if sid and here and str(here) != str(sid):
                continue
            return True
    names = this_computer.listing(top) or set()
    for a in ASSISTANT_NAMES:
        if a in names and _assistant_folder(top / a)[0]:
            return True
    return _backups_at(top) > 0


def is_card(path):
    """The top of the memory card a path is on, or None. THE TEST FOR EVERY NEW PLACE that must never be written
    to because it is a card. It is a card only when ALL of these hold:
      the path is on a plugged-in drive that is not the computer's own disk;
      the TOP OF THAT DRIVE looks like a card (a camera folder part way down a drive never counts);
      the drive is not marked mine;
      the drive is not one the Assistant already uses (in_use): that one is card_like_in_use's, a question."""
    top = _drive_top(path)
    if top is None or not looks_like_card(top):
        return None
    sf = _quiet()
    if mine(top, sf) or in_use(top, sf):
        return None
    return top


def card_like_in_use(path):
    """The top of the drive when its top looks like a card, the Assistant already uses it, and it is not marked
    mine; else None. This is the "ask once" case: a photo drive that works today and has a stray camera folder at
    its top. NEVER a dead stop: the chat asks the one yes-or-no question, and a yes marks it mine (mark_mine)."""
    top = _drive_top(path)
    if top is None or not looks_like_card(top):
        return None
    sf = _quiet()
    if mine(top, sf) or not in_use(top, sf):
        return None
    return top


def card_for_place(path):
    """The old test (card_above) for the three places that asked it before Dec 23, and None when that drive is
    marked mine."""
    top = card_above(path)
    if top is not None and mine(top):
        return None
    return top


def card_line(top):
    """Why a drive is treated as a memory card, and the way out, in one plain line (ours, a draft)."""
    name = this_computer.drive_called(top) or Path(top).name or str(top)
    return OUR_WORDS["card_like"].format(name=name, folder=(card_folder_at(top) or "DCIM").split("/")[-1])


def _card_why(path):
    """What to say when card_for_place refuses a place: for a drive the Assistant already uses (their own photo drive
    with a card's folder dragged onto it, T5) the reason and the way out, as set_drive says it; CARD_WORDS for the rest."""
    looks = card_like_in_use(path)
    return CARD_WORDS if looks is None else card_line(looks)


def cards_in():
    """The memory cards that are in right now: this_computer.cards() without any drive marked mine."""
    found = this_computer.cards()
    if not found:
        return found
    sf = _quiet()
    if not ((sf.get("drives") or {}).get("mine") or []):
        return found
    return [c for c in found if not _marked_id("mine", this_computer._drive_id(c), sf)]


def _mark(kind, path, why=None, need_card=False):
    """Put a drive on one of the two lists in the Studio File (drives.mine, drives.asked), by its own ID. True
    when the mark is on file after this (new, or already there). False, with the plain reason appended to `why`
    when it is a list, when the drive can't be marked."""
    def no(words):
        if isinstance(why, list):
            why.append(words)
        return False
    root = this_computer.drive_root(path)
    if not Path(root).is_dir():
        vol = this_computer.volume_by_name(str(path))
        if not vol:
            return no(OUR_WORDS["mine_not_there"])
        root = Path(vol["path"])
    top = _drive_top(root)
    if top is None:
        return no(OUR_WORDS["mine_own_disk"])
    if need_card and not looks_like_card(top):
        return no(OUR_WORDS["mine_not_needed"])
    did = this_computer.drive_id(top)
    if not did:
        return no(OUR_WORDS["mine_no_id"])
    sf = load()
    if cant_read():
        return no(CANT_READ)
    d = sf.setdefault("drives", {})
    if _marked_id(kind, did, sf):
        return True
    _add_mark(d, kind, top, did)
    try:
        save(sf)
    except OSError:
        return no(CANT_READ)
    return True


def _add_mark(d, kind, top, did=None):
    """Add a drive to drives[kind] in a Studio File's drives in hand (nothing saved here). True when added."""
    did = did or this_computer.drive_id(top)
    if not did:
        return False
    rows = [r for r in (d.get(kind) or []) if isinstance(r, dict) and str(r.get("id")) != str(did)]
    called = (this_computer._volume_at(top)[0] or {}).get("name") if this_computer.WINDOWS else this_computer.drive_words(top)
    rows.append({"id": str(did), "name": called or Path(top).name})      # (a PC: the name without its letter, which moves)
    d[kind] = rows
    if kind == "mine":      # a drive that is theirs needs no "we asked" beside it
        left = [r for r in (d.get("asked") or []) if isinstance(r, dict) and str(r.get("id")) != str(did)]
        if left:
            d["asked"] = left
        else:
            d.pop("asked", None)
    return True


def mark_mine(path, why=None):
    """Remember "this drive is mine even though it has camera folders at its top" (drives.mine), after their yes.
    `path` is the drive, a folder on it, or its name. Accepted only when the drive has camera folders at its top
    at that moment (otherwise nothing needs it). True when it is on file; False with the reason in `why`."""
    return _mark("mine", path, why, need_card=True)


def mark_asked(path, why=None):
    """Remember "we asked about this drive and they said yes" (drives.asked): it only stops the same question
    being asked again. True when it is on file; False with the reason in `why`."""
    return _mark("asked", path, why)


def can_write(folder, probe=True):
    """Can a file be made in this folder right now? (A drive a Mac can only read, such as one formatted for
    Windows, or one that came back read-only after a bad eject, says no.) The test file is ours and is removed.
    probe=False WRITES NOTHING: it asks whether the folder may be written to and whether the drive is one the
    computer can only read. For a drive that is only being listed or asked about, never yet chosen."""
    if not probe:
        try:
            return bool(os.access(str(folder), os.W_OK)) and this_computer.read_only(folder) is not True
        except OSError:
            return False
    test = Path(folder) / ".studio-write-test"
    try:
        test.write_text("ok", encoding="utf-8")
    except OSError:
        return False
    try:
        test.unlink()
    except OSError:
        pass
    return True


def room_needed(source):
    """Bytes a backup of this card or folder needs on a drive (its files, 5% and 2 GB to spare, as the backup's
    own check asks), or None when it cannot be told."""
    try:
        import cards
        return sum(s for _, s in cards.files_on(Path(source))) * 1.05 + 2 * 1024 ** 3
    except Exception:  # noqa: BLE001
        return None


def cannot_use(place, need=None, found=None, probe=True):
    """Plain words when photos cannot go here today (it is a memory card, it cannot be written to, or has no
    room for this card); None when they can. Asked BEFORE a drive is ever saved (Nov 19 review: the first backup
    saved its drive first and checked afterwards, so a drive that could not be used stayed on file and stopped
    every backup). probe=False makes no test file (can_write): for a drive that is only being listed."""
    place = Path(place)
    found = drives() if found is None else found
    row = next((x for x in found if _inside(place, x["path"])), None)
    name = row["name"] if row else (this_computer.drive_words(place) or f"this {this_computer.COMPUTER}")
    if not place.is_dir():
        return f"{name} is not there right now."
    card = is_card(place)
    if card is not None:
        return card_line(card)       # before any test file: nothing is ever written onto a memory card
    if probe and card_like_in_use(place) is not None:
        probe = False                # its top looks like a card and nobody has said it is theirs: no test file either
    if not can_write(place, probe):
        return f"I can't save photos to {name}: it can be read but not written to."
    if need:
        free = row["free"] if row and row.get("free") else this_computer.free_bytes(place)
        if free is not None and free < need:
            return (f"{name} does not have room for this card: about {need / 1e9:.0f} GB is needed and "
                    f"{free / 1e9:.0f} GB is free.")
    return None


BLANK_NAMES = re.compile(r"^(untitled|no name)( \d+)?$", re.IGNORECASE)   # what a card formatted on a computer is called


def drives():
    """Volumes they might mean; the computer's own disk, camera cards, Time Machine and tiny helper volumes left out.
    Each carries its likely shoot folders; the one that already has shoots on it is `recommended`. maybe_card:
    the computer says it is removable media (a card in a reader, or a USB stick), so it is never chosen with
    nobody asked. blank_name: it is called Untitled or NO NAME (with or without a number), holds nothing that
    looks like shoots, and they have not answered for it: never chosen with nobody asked either. A drive marked
    mine (mark_mine) is listed like any other, camera folder or not."""
    out = []
    sf = None     # the Studio File's two marks, read only if a drive here could carry one
    for vol in this_computer.volumes():   # /Volumes on a Mac, drive letters on a PC
        v = Path(vol["path"])
        total, free = vol["total"], vol["free"]
        try:
            if total < 8 * 1024 ** 3 or vol["system"]:
                continue  # too small to be a session drive, or the computer itself
            if looks_like_card(v):
                sf = _quiet() if sf is None else sf
                if not ((sf.get("drives") or {}).get("mine") and _marked_id("mine", this_computer._drive_id(vol), sf)):
                    continue  # a camera card (a drive they said is theirs is listed like any other)
            if (v / "Backups.backupdb").is_dir() or (v / ".com.apple.timemachine.supported").exists():
                continue  # Time Machine
        except OSError:
            continue
        folders = shoot_folders(v)
        root_score, _ = _looks_like_shoot(v)
        has_shoots = bool(folders) or root_score >= 3
        blank = bool(BLANK_NAMES.match(str(vol["name"]).strip())) and not has_shoots
        if blank:          # called Untitled or NO NAME with nothing on it that looks like shoots: unless they answered
            sf = _quiet() if sf is None else sf
            marks = sf.get("drives") or {}
            if (marks.get("asked") or marks.get("mine")):
                did = this_computer._drive_id(vol)
                blank = not (_marked_id("asked", did, sf) or _marked_id("mine", did, sf))
        out.append({"path": str(v), "name": vol["shown"], "total_gb": round(total / 1024 ** 3),
                    "free_gb": round(free / 1024 ** 3), "free": free, "shoot_folders": folders,
                    "maybe_card": this_computer.removable(vol) is True, "blank_name": blank,
                    "has_shoots": has_shoots, "recommended": False})
    out.sort(key=lambda d: (-int(d["has_shoots"]), -d["total_gb"]))
    if out:
        out[0]["recommended"] = True
    return out


def on_internal_disk(path):
    """True when a folder sits on the computer's own built-in disk rather than an external drive.
    Mac: same device as the startup disk (and not under /Volumes). Windows: the system drive letter.
    Used for the teachable moment in setup (Dustin, Oct 30): shoots belong on an external drive."""
    p = Path(path).expanduser()
    pretend = this_computer._pretend_volumes()   # the tests' switch: the drives are the pretend ones, and
    if pretend is not None:                      # anything not on one of them is the computer's own disk
        return not any(_inside(p, v["path"]) for v in pretend if not v.get("system"))
    try:
        if os.name == "nt":
            sysdrive = (os.environ.get("SystemDrive") or "C:").upper()
            return p.resolve().drive.upper() == sysdrive
        if str(p).startswith("/Volumes/"):  # pc-ok: the Mac branch; a PC returned above
            return False  # an external drive, plugged in or not
        here = p if p.exists() else next((q for q in p.parents if q.exists()), Path("/"))
        if str(here.resolve()).startswith("/Volumes/"):  # pc-ok: the Mac branch
            return False
        return os.stat(here).st_dev == os.stat("/").st_dev
    except OSError:
        return False


# ---------------------------------------------------------------- a PC's drive letters move

def _letter(path):
    """The drive letter a PC path starts with ("E" for "E:\\Photo Shoots"), or None."""
    m = re.match(r"\s*([A-Za-z]):", str(path or ""))
    return m.group(1).upper() if m else None


def drive_facts(path):
    """(the drive's name, its own number) for the drive a saved folder is on. Only on a PC, where the Studio File
    keeps the drive by its letter and Windows hands letters out as things are plugged in, so another day the
    memory card can get the letter the photo drive had. A Mac's drive name is in the path itself: (None, None)."""
    if not this_computer.WINDOWS:
        return None, None
    letter = _letter(path)
    for v in this_computer.volumes() if letter else []:   # unproven on a real PC
        if _letter(v["path"]) == letter:
            return v.get("name"), v.get("id")
    return None, None


def keep_drive_facts(d, key, was=None):
    """Saved beside drives[key] whenever a drive is saved: which drive that is. A PC: its name and number (the
    letter can belong to another drive tomorrow), exactly as before. A Mac (since Dec 23): its name, its own ID
    and the folder's place on that drive (<key>_label, <key>_id, <key>_rel), so another drive that sits at the
    same path one day is told apart, and the same drive under another name is found. On a Mac nothing is kept
    when the drive has no ID that can be read (the computer's own disk; a drive the Mac will not answer for).
    was: the path that was on file for this key before this save. On a Mac, when the path is that same one and
    today's ID can't be read (the Mac's disk tool silent for a moment, a drive asleep), the facts already on
    file are LEFT AS THEY ARE: an ID once known is only ever replaced by one that was really read, or dropped
    when the path changes."""
    names = (f"{key}_label", f"{key}_id", f"{key}_rel")
    if this_computer.WINDOWS or not d.get(key):
        for k in names:
            d.pop(k, None)
        if not d.get(key):
            return
        label, vid = drive_facts(d[key])
        if label:
            d[f"{key}_label"] = label
        if vid:
            d[f"{key}_id"] = vid
        return
    row, rel = this_computer._volume_at(d[key])
    vid = this_computer._drive_id(row) if (row is not None and not row.get("system")) else None
    if vid:
        d[f"{key}_label"] = row["name"]
        d[f"{key}_id"] = str(vid)
        d[f"{key}_rel"] = rel or ""
        return
    if was and str(was) == str(d[key]) and d.get(f"{key}_id"):
        return                         # the same path, and today the drive will not say which it is: nothing forgotten
    for k in names:
        d.pop(k, None)


def learn_drive_facts(key="session"):
    """Add the drive's facts to a Studio File that has a path and no ID yet (every one saved before Dec 23, on a
    Mac). Only when called, by a backup that has just passed its checks; never on a plain read. True when the
    Studio File was saved with them. A PC is untouched."""
    learn_home_facts()               # and which drive the Assistant folder is on, once (both computers)
    if this_computer.WINDOWS:
        return False
    sf = load()
    if cant_read():
        return False
    d = sf.get("drives") or {}
    if not d.get(key) or d.get(f"{key}_id"):
        return False
    keep_drive_facts(d, key)
    if not d.get(f"{key}_id"):
        return False
    try:
        save(sf)
    except OSError:
        return False
    return True


def _there(path):
    try:
        return Path(this_computer.drive_root(path)).expanduser().is_dir()
    except OSError:
        return False


def drive_today(d, key):
    """Where the saved drive is today (see _drive_today). Never raises: anything unexpected (a Studio File changed
    by hand, a path that is not text) is "can't tell", which is always "same"."""
    try:
        return _drive_today(d, key)
    except Exception:  # noqa: BLE001
        path = d.get(key) if isinstance(d, dict) else None
        return {"state": "same", "path": path, "name": None, "words": None}


def _drive_today(d, key):
    """Where the saved drive is today: {"state", "path", "name", "words"}. d is the Studio File's drives.
      "same"       the saved ID is the drive at the saved path; OR there is no ID on file; OR today's ID can't be
                   read (the Mac's disk tool is slow or silent). "Can't tell" is always "same", as before: it
                   never stops a backup.
      "elsewhere"  that drive is plugged in under another name or letter; `path` is the saved folder where it is
                   today.
      "other"      a different drive is at the saved path and the saved one is not plugged in; `words` says so.
      "away"       nothing there.
    The computer is asked once per drive per run (this_computer remembers for a minute)."""
    path, sid = d.get(key), d.get(f"{key}_id")
    label = d.get(f"{key}_label")
    out = {"state": "same", "path": path, "name": label or (this_computer.drive_words(path) if path else None),
           "words": None}
    if not path:
        out["state"] = "away"
        return out
    there = _there(path)
    if not sid:
        if not there:
            out["state"] = "away"
        return out
    if this_computer.WINDOWS:   # unproven on a real PC
        letter = _letter(path)
        vols = this_computer.volumes()
        here = next((v for v in vols if _letter(v["path"]) == letter), None) if letter else None
        if here and (here.get("id") == sid or not here.get("id")):      # no number to read today: can't tell
            return out
        elsewhere = next((v for v in vols if v.get("id") == sid), None)
        if elsewhere:
            rest = str(path)[2:].lstrip("\\/")
            out.update(state="elsewhere", path=str(Path(elsewhere["path"]) / rest) if rest else elsewhere["path"])
        elif here:
            out.update(state="other", name=here.get("shown") or here.get("name"), words=drive_moved(d, key))
        else:
            out["state"] = "away"
        return out
    row, _ = this_computer._volume_at(path)
    here = None
    if row is not None and not row.get("system"):
        here = this_computer._drive_id(row)
        if here and str(here) == str(sid):
            return out
    root = this_computer.drive_there({"id": sid, "name": label}, strict=True)
    if root and not (row is not None and str(row["path"]) == str(root)):
        rel = d.get(f"{key}_rel") or ""
        out.update(state="elsewhere", path=str(Path(root).joinpath(*rel.split("/"))) if rel else str(root))
        return out
    if row is not None and not row.get("system") and here:
        out.update(state="other", name=row["shown"],
                   words=OUR_WORDS["other_second" if key == "second" else "other_session"].format(name=row["shown"]))
        return out
    if not there:
        out["state"] = "away"
    return out


# ---------------------------------------------------------------- the Assistant folder's own drive (the review of Dec 24)
#
# The Assistant folder's place (posts.home) is only a path, like the photo drive's. Beside it goes a note of which drive
# that is (posts.drive: where.drive_note's), so when the drive comes back under another name or letter every post kit
# comes back with it, as the backups do (follow_drive).

_HOME_LOOKED = {}                   # (the path, its drive's ID) -> when no drive with that ID was found (this run)
HOME_LOOK_AGAIN = 2.0               # seconds before the drives are asked again; a page asks for the folder many times


def _home_note(sf):
    """Which drive the Assistant folder is on: the note beside its path, else (a Studio File from before there was
    one) what the photo drive's own facts say, when the folder is on that same drive. None when it can't be told."""
    p = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
    note = p.get("drive")
    if isinstance(note, dict) and note.get("id"):
        return note
    return _session_note(sf)


def _session_note(sf):
    """The same note made from the photo drive's own facts, when the Assistant folder's path is on that drive; else None."""
    p = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
    d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
    at, home = d.get("session"), p.get("home")
    if not (d.get("session_id") and isinstance(at, str) and at and isinstance(home, str) and home):
        return None
    if this_computer.WINDOWS:   # unproven on a real PC
        root = Path(at).anchor
    else:
        rel = [x for x in str(d.get("session_rel") or "").split("/") if x]
        parts = Path(at).parts
        if rel and list(parts[-len(rel):]) != rel:
            return None
        root = str(Path(*parts[:len(parts) - len(rel)]))
    under = this_computer._under(home, root) if root and root != "/" else None
    if under is None:
        return None
    name = d.get("session_label") or ""
    return {"name": name, "shown": name, "id": str(d["session_id"]), "rel": under}


def _home_apart(sf):
    """Did they pick the Assistant folder on another drive than the photo drive on file (keep_home_facts, chosen)? Then
    the note of its drive is the one to go by, not the photo drive. Only as long as that photo drive is the one on file."""
    p = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
    d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
    return bool(p.get("apart")) and str(p["apart"]) == str(d.get("session_id") or "")


def home_today(sf):
    """Where the Assistant folder on file is today (a Path), or None when none is on file. Only looks.
      A folder is at the path on file: that one; except when the drive there is another one, and the drive the folder
        is on is the photo drive on file and is plugged in under another name (a Mac adds " 1" when the name is
        taken): then the folder on that drive, as the backups follow it (drive_today). The same for a folder they
        picked on another drive than the photo drive (_home_apart).
      None is there, and its drive is plugged in under another name or letter: the same folder there. Not when the
        note names one drive and the photo drive picked for that same path is another (a new drive that took the old
        one's place): the old drive's folder is never taken for the new one's, unless the new drive is plugged in and
        has no such folder.
      Truly away: the path on file, as ever."""
    p = (sf.get("posts") or {}).get("home") if isinstance(sf.get("posts") or {}, dict) else None
    if not p:
        return None
    h = Path(p)
    try:
        there = h.is_dir()
        note = _home_note(sf)
        if not note:
            return h
        d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
        sid = str(d.get("session_id") or "")
        own = sid == str(note["id"]) or _home_apart(sf)       # the note's drive is the one to go by
        if there:
            if not own or not _another_drive_there(h, note):
                return h
        elif sid and not own:
            now_on = _session_note(sf)
            if now_on:
                root = this_computer.drive_there(now_on, strict=True)
                if not root or Path(root).joinpath(*[x for x in now_on["rel"].split("/") if x]).is_dir():
                    return h
        key = (str(p), str(note["id"]), there)
        last = _HOME_LOOKED.get(key)
        if last is not None and time.monotonic() - last < HOME_LOOK_AGAIN:
            return h
        import where
        now = where.today(p, note)
        if now is not None and now.is_dir():
            return now
        _HOME_LOOKED[key] = time.monotonic()
    except Exception:  # noqa: BLE001  (a drive that will not answer: the path on file, as before)
        pass
    return h


def home_on_other_drive(sf):
    """Is the folder at the Assistant folder's path on ANOTHER drive than the one they picked it on, with that drive not
    plugged in? The note of the drive it is really on, else None. A step that writes stops on it (posts.need_home): it
    used the other drive's folder without a word, and the new post kits were gone from the list when the picked drive was
    back. Only for a folder picked on another drive than the photo drive (posts.apart), and only when the drive at that
    path has an ID that can be read and is another one: "can't tell" never stops. Never when that drive is the photo
    drive picked since (a new one: the folder on it is theirs now, keep_home_facts). Only looks; never raises."""
    try:
        p = sf.get("posts")
        note = p.get("drive") if isinstance(p, dict) and p.get("home") and p.get("apart") else None
        if not (isinstance(note, dict) and note.get("id")) or not Path(p["home"]).is_dir():
            return None
        here = this_computer.drive_id(p["home"])
        if not here or str(here) == str(note["id"]):
            return None
        d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
        if str(here) == str(d.get("session_id") or "") and not _home_apart(sf):
            return None
        return None if this_computer.drive_there(note, strict=True) else note
    except Exception:  # noqa: BLE001  (a drive that will not answer: as before)
        return None


def _another_drive_there(h, note):
    """Is the drive at the Assistant folder's path known to be another one than the note's? Asked only when a second
    drive is plugged in (with one drive in there is nowhere else to look), and at most every HOME_LOOK_AGAIN seconds."""
    key = (str(h), str(note["id"]), os.stat(h).st_dev)
    last = _HOME_LOOKED.get(key)
    if last is not None and time.monotonic() - last < HOME_LOOK_AGAIN:
        return False
    if sum(1 for v in this_computer.volumes() if not v.get("system")) > 1:
        here = this_computer.drive_id(h)
        if here and str(here) != str(note["id"]):
            return True
    _HOME_LOOKED[key] = time.monotonic()
    return False


def keep_home_facts(sf, chosen=False):
    """Bring the Assistant folder's place in the settings up to date, before they are saved for a reason of their
    own: its path as it is today, and the note of its drive. While another drive's folder is at the path on file
    (home_today's first case) both are left as they are: which of the two is theirs is the photo drive's to say, each
    time.
    A note once made moves to a drive with ANOTHER ID only when that drive is the photo drive on file (they picked it:
    a new drive that took the old one's place), whoever asks and whether or not the old one is still plugged in: left
    on the old one, the post kits went back to it as soon as the two were plugged in the other way round. Never because
    another drive of the same name happens to be at that path (it did, and the post kits then stayed on that one with
    the photo drive back in).
    chosen=True: the folder on file was picked this moment (posts.py setup, "this is my Assistant folder"). The note is
    that folder's own drive, whatever the photo drive is; when they are two drives that is kept too (_home_apart).
    True when something changed. Saves nothing."""
    p = sf.get("posts")
    if not isinstance(p, dict) or not p.get("home"):
        return False
    d = sf.get("drives") if isinstance(sf.get("drives"), dict) else {}
    sid = str(d.get("session_id") or "")
    if chosen and sid:
        import where
        now = where.drive_note(Path(p["home"]))
        if now and now.get("id") and str(now["id"]) != sid:
            p["drive"], p["apart"] = now, sid
            return True
    note, today = _home_note(sf), home_today(sf)
    changed = False
    if p.get("apart") and note and sid == str(note["id"]):
        p.pop("apart")                              # the drive they picked is the photo drive now: nothing is apart any more
        changed = True
    if note and p.get("drive") != note:
        p["drive"], changed = dict(note), True
    try:
        if str(today) != str(p["home"]):
            if Path(p["home"]).is_dir():
                return changed
            p["home"], changed = str(today), True
        if today.is_dir():
            import where
            now = where.drive_note(today)
            if (not chosen and note and now and str(now.get("id")) != str(note["id"])
                    and (sid != str(now.get("id")) or _home_apart(sf))):
                return changed                      # another drive is at that path, and nobody picked it
            if now and now.get("id") and now != p.get("drive") and (changed or not note or str(now["id"]) != str(note["id"])):
                p["drive"], changed = now, True
                if str(now["id"]) == sid:
                    p.pop("apart", None)            # the folder is on the photo drive now
    except OSError:
        pass
    return changed


def learn_home_facts():
    """Save what keep_home_facts found, when it found something. Never raises; settings that can't be read or saved
    right now stay as they are.
    Asking about the drives can take seconds (one asleep), so the settings are read again just before the save, and only
    the Assistant folder's own two facts are put in them: nothing at all when that folder or a drive was changed
    meanwhile (a drive they picked in those seconds was put back to the one before)."""
    try:
        sf = load()
        if not sf or cant_read():
            return False
        about = lambda s: json.dumps([s.get("posts"), s.get("drives")], sort_keys=True, default=str)  # noqa: E731
        before = about(sf)
        if keep_home_facts(sf):
            now = load()
            if not now or cant_read() or about(now) != before:
                return False
            now["posts"] = sf["posts"]
            save(now)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def follow_drive(key="session"):
    """When the saved drive is plugged in under another name or letter today ("elsewhere"), save the path it has
    today (through set_drive, with a note) and hand that path back; else None. Nothing is moved on any drive."""
    sf = load()
    if cant_read():
        return None
    d = sf.get("drives") or {}
    today = drive_today(d, key)
    if today["state"] != "elsewhere" or not today.get("path"):
        return None
    name = today.get("name") or "Your drive"
    keep_home_facts(sf)          # the Assistant folder on that drive comes along (home_today goes by the photo drive's ID)
    if not set_drive(d, key, today["path"]):
        return None
    sf["drives"] = d
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note": OUR_WORDS["followed"].format(name=name)})
    try:
        save(sf)
    except OSError:
        return None
    return d[key]


def drive_moved(d, key):
    """On a PC, plain words when the drive at the saved letter today is not the drive saved at setup (the card,
    or another drive, took its letter); None when it is the same drive, when nothing was saved to compare with
    (a Studio File from before Nov 6). Never a guess: a drive is the same only when its own number
    matches. A drive that is simply not plugged in is left to the preflight, which says so.
    On a Mac (since Dec 23): plain words when a DIFFERENT drive sits at the saved path today and the saved one
    is not plugged in (drive_today's "other"); None otherwise, also when either drive's ID can't be read."""
    if not this_computer.WINDOWS:
        today = drive_today(d, key)
        return today["words"] if today["state"] == "other" else None
    saved, path = d.get(f"{key}_id"), d.get(key)
    letter = _letter(path)
    if not saved or not letter:
        return None
    vols = this_computer.volumes()   # unproven on a real PC
    here = next((v for v in vols if _letter(v["path"]) == letter), None)
    if here and (here.get("id") == saved or not here.get("id")):      # no number to read today: can't tell
        return None
    elsewhere = next((v for v in vols if v.get("id") == saved), None)
    if here is None and elsewhere is None:
        return None
    name = d.get(f"{key}_label") or ("your photo drive" if key == "session" else "your second-copy drive")
    there = f"{name} is {_letter(elsewhere['path'])}: now" if elsewhere else f"{name} isn't plugged in"
    if here:
        try:
            card = (Path(here["path"]) / "DCIM").is_dir()
        except OSError:
            card = False
        now = f"{letter}: is {'the memory card' if card else here.get('name') or 'another drive'} today"
    else:
        now = f"nothing is at {letter}: today"
    return (f"Windows gave your drives different letters today: {there}, and {now}. I won't start until we're sure "
            "where your photos are going.")


def set_drive(d, key, path, why=None):
    """Save a drive (or a folder on one) as drives[key]: the one way it is ever written, by `set --drive`,
    `set --second` and the first backup's own choice alike, so the drive's facts are always kept beside it.
    False, and nothing changed, when the folder is not there, when it is on a memory card (is_card: the top of
    the drive looks like a card), or when the top of its drive looks like a card and nobody has said the drive is
    theirs (card_like_in_use: the one question, with its way out); when `why` is a list the plain reason is
    appended to it. drive_root: on a PC a
    bare "E:" means the top of drive E (Python alone would read it as wherever it last was on E); on a Mac it is
    the path as given. An explicit save always saves the drive's facts again, also when the path is the one
    already on file (a new drive bought to replace the old one under the same name is taken on the first pick)."""
    root = this_computer.drive_root(path)
    if not root.is_dir():
        return False
    if is_card(root) is not None:
        if isinstance(why, list):
            why.append(CARD_WORDS)
        return False
    looks = card_like_in_use(root)
    if looks is not None:
        # Its top looks like a card, and it only passes is_card because the Assistant already uses it (or it sits
        # at the saved drive's path with nothing on file to tell the two apart). A new save is the moment to ask,
        # never to assume: the reason and the way out (they say it is theirs: mark_mine / `set --mine`).
        if isinstance(why, list):
            why.append(card_line(looks))
        return False
    was = d.get(key)
    d[key] = str(root.expanduser().resolve())
    keep_drive_facts(d, key, was)   # which drive that is: its name and own ID (a PC and, since Dec 23, a Mac)
    return True


# ---------------------------------------------------------------- the first backup chooses by itself

# Dustin, Nov 19: nothing is asked before the copy. The one question that may be asked, once ever, is which
# drive, and only when it cannot be told. These are that question's two shapes, for the assistant to ask.
SHOOTS_ON_COMPUTER = "Shoots"     # the folder made inside Pictures when they choose the computer itself (a draft)


def skipped_lines(skipped):
    out = []
    for x in skipped or ():
        out.append(f"NOT OFFERED: {x['name']}: {x['why']}  (say this in one plain line only if they ask about that drive)")
    return out


def ask_words(state, found=(), skipped=(), left_off=()):
    """What the assistant is told when the drive cannot be chosen: the one question, and the command that
    saves the answer. `state` is "ask-which" (more than one drive), "ask-sure" (one drive that may be a card) or
    "ask-none" (no external drive). left_off: drives that are not offered because they have a camera folder at
    their top; each gets one quiet line at the end, with the way out, to say only if they ask about that drive."""
    lines = _ask_words(state, found, skipped)
    for x in left_off or ():
        lines.append(f"NOT OFFERED: {x['name']}: {x['why']}  (say this in one plain line only if they ask about that "
                     f"drive. If they say it is their photo drive:  studio_file.py set --mine \"{x['path']}\"   and run "
                     "the backup again.)")
    return lines


def _ask_words(state, found=(), skipped=()):
    if state == "ask-which":
        lines = ["ASK which-drive",
                 "More than one drive is plugged in, so this is the one question, asked once ever:",
                 '  "Which drive should your photos go on?"  One button per drive, by its name and free space, '
                 "the recommended one first:"]
        lines += drive_lines(found)
        lines += skipped_lines(skipped)
        lines += ['Then save it:  studio_file.py defaults --drive "<that drive\'s path>"   and run the backup again. '
                  "Ask nothing else."]
        return lines
    if state == "ask-sure":
        d = found[0]
        return ["ASK is-this-the-drive",
                f"One thing is plugged in besides the card, {d['name']}, and it may be a memory card or a USB stick "
                "rather than a photo drive, so it is not chosen by itself. This is the one question, asked once ever:",
                f'  "Should your photos go on {d["name"]}?"  [Yes, on {d["name"]}]  [No, I\'ll plug my drive in]',
                f'Yes:  studio_file.py defaults --drive "{d["path"]}"   and run the backup again.',
                "No: wait for them to say it is in, then run the backup again. Ask nothing else."]
    here = this_computer.COMPUTER
    if skipped:
        x = skipped[0]
        return ["ASK no-drive",
                f"The only drive plugged in cannot be used today. Say this first, as it is: \"{x['why']}\"",
                "Nothing was saved. Then the one question, asked once ever:",
                f'  "Where should your photos go?"  [I\'ll plug another drive in]  [On this {here} for now]',
                "Plug one in: wait for them to say it is in, then run the backup again.",
                f"On this {here} for now:  studio_file.py defaults --computer   and run the backup again."]
    return ["ASK no-drive",
            "No external drive is plugged in, so this is the one question, asked once ever:",
            f'  "I don\'t see an external drive. Where should your photos go?"  [I\'ll plug one in]  [On this {here} for now]',
            "Plug one in: wait for them to say it is in, then run the backup again.",
            f"On this {here} for now:  studio_file.py defaults --computer   and run the backup again. "
            "No speech about external drives now; the report says one quiet line afterwards."]


def drive_lines(found):
    """The drives as `studio_file.py drives` prints them."""
    out = []
    for d in found:
        tag = "   (recommended: already has shoots on it)" if d["recommended"] and d["has_shoots"] else ("   (recommended)" if d["recommended"] else "")
        out.append(f"{d['path']}   {d['name']}   {d['total_gb']:,} GB, {d['free_gb']:,} GB free{tag}")
        for f in d["shoot_folders"]:
            out.append(f"    shoot folder: {f['name']}   {f['shoots']} folders in there")
    return out


def _same(a, b):
    try:
        return Path(a).expanduser().resolve() == Path(b).expanduser().resolve()
    except OSError:
        return False


def _inside(inner, outer):
    """True when `inner` is `outer` or sits somewhere inside it."""
    try:
        i, o = Path(inner).expanduser().resolve(), Path(outer).expanduser().resolve()
    except (OSError, TypeError, ValueError):     # a path that is not text (a Studio File changed by hand) is inside nothing
        return False
    return i == o or o in i.parents


def _where_words(place, found):
    """(the drive's name, where on it in words) for a place: ("Big Kahuna", "in Photo Shoots") or
    ("Big Kahuna", "right on the drive")."""
    for d in found:
        if _same(place, d["path"]):
            return d["name"], "right on the drive"
    for d in found:
        if _inside(place, d["path"]):
            return d["name"], f"in {Path(place).name}"
    drive = this_computer.drive_words(place)
    if drive:
        return drive, ("right on the drive" if len(Path(place).parts) <= 3 else f"in {Path(place).name}")
    return f"this {this_computer.COMPUTER}", f"in {Path(place).name}"


def place_on(drive):
    """Where on a drive shoots go: the drive's one obvious shoot folder when it has one, else right on the
    drive. A folder inside a drive is taken as given. The one place rule, for the first backup's own choice and
    for the report's "Use a different drive next time" alike."""
    root = this_computer.drive_root(drive)
    top = next((x for x in drives() if _same(root, x["path"])), None)
    return sure_place(top) if top else root


def sure_place(row):
    """A drive (a row of drives()) -> the folder on it shoots go in with nobody asked: its one sure shoot folder
    (shoot_folders: named for shoots, with folders in it), else the top of the drive, where they will see it."""
    sure = [f for f in row["shoot_folders"] if f.get("sure")]
    return Path(sure[0]["path"]) if sure else Path(row["path"])


def use_next(drive=None, computer=False):
    """The report's "Use a different drive next time" (Dustin, Nov 19): where the NEXT backup goes. Only the
    Studio File changes; no photo is moved, and the backups already made stay where they are. Returns a dict:
    state "saved" (written), "same" (backups already go on that drive: nothing written), "second" (that drive
    is where second copies go, so it cannot also be the first place: nothing written), or "stop" (`why`).
    With a choice: place, drive (its name), where (in words). Run twice it writes once."""
    sf = load()
    if cant_read():
        return {"state": "stop", "why": CANT_READ}
    d = sf.setdefault("drives", {})
    now = d.get("session")
    if computer:
        place = this_computer.known_folder("Pictures") / SHOOTS_ON_COMPUTER
        name, where = f"this {this_computer.COMPUTER}", f"in {SHOOTS_ON_COMPUTER}, inside Pictures"
        if now and on_internal_disk(now):
            return {"state": "same", "place": now, "drive": name, "where": where}
    else:
        root = this_computer.drive_root(drive or "")
        if not drive or not root.is_dir():
            return {"state": "stop", "why": "That drive is not plugged in right now."}
        # T8: the path on file is this drive's, but the drive there today is known to be ANOTHER one (a new drive under
        # the old one's name): picking it here is their yes to it, so it is saved, and the next backup does not stop.
        # "elsewhere": the same, with the old drive still plugged in beside it under another name.
        replaced = bool(now) and _inside(now, root) and drive_today(d, "session")["state"] in ("other", "elsewhere")
        if now and _inside(now, root) and not replaced:
            n, w = _where_words(now, drives())
            return {"state": "same", "place": now, "drive": n, "where": w}
        place = Path(now) if replaced and Path(now).is_dir() else place_on(root)
        name, where = _where_words(place, drives())
        if d.get("second") and second_remembered() and (_inside(d["second"], root) or _inside(place, d["second"])):
            return {"state": "second", "place": str(place), "drive": name, "where": where}
        why = cannot_use(place)
        if why:
            return {"state": "stop", "why": why, "cannot": True}
    if computer:
        place.mkdir(parents=True, exist_ok=True)
    why = []
    keep_home_facts(sf)          # which drive the Assistant folder is on, while the old photo drive's facts still say
    if not set_drive(d, "session", place, why):
        return {"state": "stop", "why": why[0] if why else "That drive is not plugged in right now."}
    keep_home_facts(sf)          # and again: the drive just picked may be a new one, with the Assistant folder on it
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                       (f"Shoots are kept on this {this_computer.COMPUTER}'s own disk, in {SHOOTS_ON_COMPUTER} inside Pictures; "
                                        "chosen on the report." if computer else
                                        f"Photos go onto {name}, {where}, from now on: chosen on the report.")})
    save(sf)
    return {"state": "saved", "place": d["session"], "drive": name, "where": where}


def set_backup_place(place, source=None, need=None, computer=False, picked=False):
    """The Back up a card popup's own writer (Nicole's v31; built Nov 23): where backups go from now on is EXACTLY
    the folder picked there, a drive AND a folder on it. Nothing is guessed and nothing is swapped in: not the
    top of the drive (use_next cuts a pick down to it), not the drive's likely shoot folder (place_on). Called
    only when Start the backup is pressed, never while they are still picking.

    Returns {"state": "saved" | "same" | "stop", "place", "why"}. "stop", and nothing written, when the folder is
    not there, is on a memory card, would put the copy on or inside what is being backed up (backup.onto_itself),
    cannot be written to, or has no room for this card (cannot_use). "same": backups already go exactly there.
    computer: they chose the computer itself (no external drive): <Pictures>/Shoots, made if missing.
    picked: they chose the drive or folder in THIS opening of the box, or said it in the chat. That is their yes:
    the drive's facts (its name and own ID) are saved again even when the answer is "same", so a new drive that
    replaced the old one under the same name is taken on the first pick.
    It never touches drives.second, and leaves a naming on file alone. Run twice it writes once."""
    if computer:
        folder = this_computer.known_folder("Pictures") / SHOOTS_ON_COMPUTER
    else:
        folder = Path(str(place or "")).expanduser()
        if not place or not folder.is_absolute() or not folder.is_dir():
            return {"state": "stop", "why": "That folder is not there right now."}
    if card_for_place(folder if folder.is_dir() else folder.parent) is not None:
        return {"state": "stop", "why": _card_why(folder if folder.is_dir() else folder.parent)}
    if source:
        if _inside(source, folder) or _inside(folder, source):
            return {"state": "stop", "why": "That is where the photos are coming from. Pick a different place."}
        try:
            import backup
            why = backup.onto_itself(source, folder, "the backup")
        except Exception:  # noqa: BLE001  (the backup itself asks again before it copies a byte)
            why = None
        if why:
            return {"state": "stop", "why": why}
    if computer:
        folder.mkdir(parents=True, exist_ok=True)
    why = cannot_use(folder, need)
    if why:
        return {"state": "stop", "why": why}
    sf = load()
    if cant_read():
        return {"state": "stop", "why": CANT_READ}
    d = sf.setdefault("drives", {})
    try:
        exact = str(folder.resolve())
    except OSError:
        exact = str(folder)
    n = sf.setdefault("naming", {})
    named = bool(n.get("folder_pattern"))
    if d.get("session") == exact and named:
        if picked:      # their pick is their yes: which drive this is, saved again (nothing else changes)
            before = {k: d.get(k) for k in ("session_label", "session_id", "session_rel")}
            keep_drive_facts(d, "session", d["session"])
            posts_ = sf.get("posts") if isinstance(sf.get("posts"), dict) else {}
            moved = bool(posts_.get("drive")) and keep_home_facts(sf)       # a new drive in the old one's place: the Assistant folder on it, too
            if moved or before != {k: d.get(k) for k in ("session_label", "session_id", "session_rel")}:
                save(sf)
        return {"state": "same", "place": exact}
    why = []
    keep_home_facts(sf)          # which drive the Assistant folder is on, while the old photo drive's facts still say
    if not set_drive(d, "session", folder, why):
        return {"state": "stop", "why": why[0] if why else "That folder is not there right now."}
    keep_home_facts(sf)          # and again: the drive just picked may be a new one, with the Assistant folder on it
    if not named:                            # only when no naming is on file (as the first backup's own choice)
        n.update(OFFERED[0])
        n.pop("example", None)
        n.setdefault("file_names", FILE_NAMES_DEFAULT)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                       f"Backups go into {place_words(d['session'])}: picked on the home page."})
    save(sf)
    return {"state": "saved", "place": d["session"]}


def set_offered(n):
    """Save one of the two offered ways of naming shoot folders for every backup from now on (the popup's
    "named Shoot name_Date · Change"; the report's naming option does the same for its own backup). True when
    the Studio File changed; ValueError for anything but 1 or 2. Folders already on a drive are not renamed."""
    if type(n) is not int or not 1 <= n <= len(OFFERED):
        raise ValueError("not one of the offered ways")
    sf = load()
    if cant_read():
        raise Unreadable()       # never a naming saved over settings that could not be read
    now, way = sf.setdefault("naming", {}), OFFERED[n - 1]
    if now.get("folder_pattern") == way["folder_pattern"] and now.get("date_format") == way["date_format"]:
        return False
    now.update(way)
    now.pop("example", None)
    now.setdefault("file_names", FILE_NAMES_DEFAULT)
    save(sf)
    return True


def _left_off(source=None):
    """Drives big enough to be a photo drive that drives() leaves out because they have a camera folder at their
    top (and are not marked mine), other than the card being backed up: [{"name", "path", "why"}]. The reason and
    the way out are said only if they ask about that drive."""
    out = []
    for vol in this_computer.volumes():
        v = Path(vol["path"])
        try:
            if vol["system"] or vol["total"] < 8 * 1024 ** 3 or not looks_like_card(v):
                continue
        except OSError:
            continue
        if source and (_inside(source, v) or _inside(v, source)):
            continue
        if mine(v):
            continue
        out.append({"name": vol["shown"], "path": str(v), "why": card_line(v)})
    return out


def choose_defaults(drive=None, computer=False, write=True, source=None, need=None):
    """The first backup's setup, done by the Assistant itself (Dustin, Nov 19: zero questions before the copy).
    Returns a dict: state "set" (a drive is already on file: nothing is changed, ever), "set-other" (a drive is
    on file and a DIFFERENT one was named here: nothing changed; changing it is `set --drive`), "chose" (chosen
    and written), "would" (chosen, write=False: nothing written, nothing made), "ask-which" (more than one
    drive and none named: `drives` holds them), "ask-sure" (one drive, and it may be a memory card or a stick),
    "ask-none" (no external drive, or the only one cannot be used today: `skipped` says why), or "stop" (`why`:
    a named place that is not there or cannot be used). With a choice: place (the folder shoots go in), drive
    (its name), where (in words). An ask may carry `left_off`: drives not offered because they have a camera
    folder at their top (ask_words says the way out).

    The write test (a small file made and removed) is only ever made on the ONE place about to be used, and only
    when this call may write: never on a drive that is only being listed for a question, never on a drive that
    may be a card (maybe_card) or is called Untitled or NO NAME (blank_name) that nobody has answered for, and
    never with write=False. Those are asked without writing anything (can_write(probe=False)).

    drive: the answer to the one question, a drive's path (its sure shoot folder is used when it has one) or a
    folder inside a drive (taken as given). computer: they chose the computer itself; <Pictures>/Shoots, made
    if missing. source: the card or folder about to be backed up; a drive that holds it is never the choice.
    need: the room the backup needs, in bytes (worked out from source when not given).

    A drive is only ever chosen, and only ever saved, when photos can go on it today: it can be written to and,
    when the card is known, has room for it (cannot_use). Chosen with nobody asked only when it is the one drive
    plugged in. Run twice it writes once. It never touches drives.second, and leaves a naming on file alone."""
    sf = load()
    if cant_read():
        return {"state": "stop", "why": CANT_READ}     # never a first-timer's setup over settings that can't be read
    d = sf.get("drives") or {}
    if d.get("session"):
        name, where = _where_words(d["session"], drives())
        other = False
        if computer:
            other = not on_internal_disk(d["session"])
        elif drive:
            root = this_computer.drive_root(drive)
            other = not (_inside(d["session"], root) or _inside(root, d["session"]))
        return {"state": "set-other" if other else "set", "place": d["session"], "drive": name, "where": where}
    found = drives()
    if source:
        found = [x for x in found if not _inside(source, x["path"])]
        if found and not any(x["recommended"] for x in found):
            found[0]["recommended"] = True
        if need is None and not computer:
            need = room_needed(source)
    note = None
    if computer:
        place = this_computer.known_folder("Pictures") / SHOOTS_ON_COMPUTER
        name, where = f"this {this_computer.COMPUTER}", f"in {SHOOTS_ON_COMPUTER}, inside Pictures"
        note = (f"Shoots are kept on this {this_computer.COMPUTER}'s own disk, in {SHOOTS_ON_COMPUTER} inside Pictures; "
                "said OK on the first backup.")
    elif drive:
        root = this_computer.drive_root(drive)
        if not root.is_dir():
            return {"state": "stop", "why": f"{drive} is not a folder I can see."}
        if card_for_place(root) is not None:
            return {"state": "stop", "why": _card_why(root)}
        if source and (_inside(source, root) or _inside(root, source)):
            return {"state": "stop", "why": "That is where the photos are coming from. Pick a different drive."}
        place = place_on(root)
        name, where = _where_words(place, drives())
        why = cannot_use(place, need, probe=write)
        if why:
            return {"state": "stop", "why": why}
    elif len(found) == 1:
        only = found[0]
        place = sure_place(only)
        name, where = _where_words(place, found)
        unsure = bool(only.get("maybe_card") or only.get("blank_name")) and not asked(only["path"], sf)
        why = cannot_use(place, need, found, probe=write and not unsure)
        if why:
            return {"state": "ask-none", "drives": [], "skipped": [{"name": only["name"], "why": why}],
                    "left_off": _left_off(source)}
        if unsure:
            return {"state": "ask-sure", "drives": found, "left_off": _left_off(source)}
    else:
        skipped = []
        for x in found:
            why = cannot_use(sure_place(x), need, found, probe=False)    # only listed for a question: nothing written
            if why:
                skipped.append({"name": x["name"], "why": why})
        return {"state": "ask-which" if found else "ask-none", "drives": found, "skipped": skipped,
                "left_off": _left_off(source)}
    got = {"state": "chose" if write else "would", "place": str(place), "drive": name, "where": where}
    if not write:
        return got
    if computer:
        place.mkdir(parents=True, exist_ok=True)
    d = sf.setdefault("drives", {})
    why = []
    if not set_drive(d, "session", place, why):
        return {"state": "stop", "why": why[0] if why else f"{place} is not a folder I can see."}
    if drive and not computer:
        # They named this drive: the answer to the one question. For a drive that may be a card, or is called
        # Untitled or NO NAME, that yes is remembered by the drive's own ID, so it is asked once (it never makes a
        # card a drive: see asked()).
        row = next((x for x in drives() if _inside(place, x["path"])), None)
        if row and (row.get("maybe_card") or row.get("blank_name")):
            _add_mark(d, "asked", Path(row["path"]))
    got["place"] = d["session"]
    n = sf.setdefault("naming", {})
    if not n.get("folder_pattern"):          # only when no naming is on file
        n.update(OFFERED[0])
        n.pop("example", None)
        n.setdefault("file_names", FILE_NAMES_DEFAULT)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note": note or
                                       f"Photos go onto {name}, {where}: chosen by itself on the first backup."})
    save(sf)
    return got


# ---------------------------------------------------------------- the Assistant's work, found again (T16)

def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


FIND_FOLDERS = 400      # how many of a drive's own top folders find_existing() looks inside, at the most
FIND_SECONDS = 6.0      # and for how long in all, so a slow drive never holds a press up


def _folders_at(top, most=None):
    """The folders right at the top of a drive that could be the place somebody picked for their photos ("CLIENT
    WORK"): never a hidden one, a link, a package (a photo library) or the Assistant's own folder."""
    out = []
    try:
        with os.scandir(top) as rows:
            for e in rows:
                if e.name.startswith((".", "$")) or e.name in ASSISTANT_NAMES or e.name in ("Backups.backupdb", "System Volume Information") \
                        or e.name.lower().endswith(PACKAGES):
                    continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        out.append(e.path)
                except OSError:
                    continue
    except OSError:
        return []
    return [Path(x) for x in sorted(out)[:FIND_FOLDERS if most is None else most]]


def _found_at(place, row):
    """What the Assistant made right in this folder (the top of a drive, or a folder on it): a row of
    find_existing(), or None. Names only; nothing is opened."""
    top, names = Path(row["path"]), this_computer.listing(place) or set()
    home, kits = None, 0
    for a in ASSISTANT_NAMES:
        if a not in names or not (place / a).is_dir():
            continue
        ours, content = _assistant_folder(place / a)
        if not ours:
            continue
        home = place / a
        if content:
            try:
                kits = sum(1 for k in os.listdir(home / content)[:2000] if (home / content / k / ".kit").is_dir())
            except OSError:
                kits = 0
        break
    backups = _backups_at(place) if RECORDS_NAME in names else 0
    if not home and not backups:
        return None
    said = []
    if home:
        said.append("an Assistant folder" + (f" with {_plural(kits, 'post kit')}" if kits else ""))
    if backups:
        said.append(_plural(backups, "backup"))
    at = f" on {row['name']}" if place == top else f" in {place.name} on {row['name']}"
    return {"drive": row["name"], "path": str(place), "home": str(home) if home else None, "kits": kits,
            "backups": backups, "words": " and ".join(said) + at}


def find_existing():
    """What the Assistant already made on the drives that are plugged in, for someone whose settings are gone.
    A LOOK, nothing written, at the top of each drive drives() lists and inside the folders right there, and nowhere
    deeper (never Time Machine, never a network drive, never a walk): the home page's box lets them pick a folder
    ("CLIENT WORK" on G PAPA), and the Assistant folder and the backups' records then sit in that folder, not at the
    drive's top. One row per place that holds something, a drive's top first:
      {"drive": the drive's name, "path": that place (the top of the drive, or the folder on it), "home": an
       Assistant folder there (or None), "kits": post kits in it, "backups": how many backups' records are there,
       "words": in plain words ("an Assistant folder with 14 post kits and 9 backups on Big Kahuna")}.
    Nothing is adopted unasked: adopt() writes what they say yes to.
    Under a test's own home (STUDIO_HOME) that did not say which drives there are, it finds nothing: the drives
    really plugged in are never looked at for a test."""
    if os.environ.get("STUDIO_HOME") and this_computer._pretend_volumes() is None:
        return []
    out, until = [], time.monotonic() + FIND_SECONDS
    rows = drives()
    for row in rows:
        got = _found_at(Path(row["path"]), row)
        if got:
            out.append(got)
    for row in rows:
        for place in _folders_at(row["path"]):
            if time.monotonic() > until:
                break
            got = _found_at(place, row)
            if got:
                out.append(got)
    return out


def found_words(found=None):
    """One plain line for a page that meets this (a page press never ends in silence), naming the drive; None
    when no Assistant folder is on a plugged-in drive. A page that only wants the constant says FOUND_WORDS."""
    found = find_existing() if found is None else found
    first = next((f for f in found if f.get("home")), None)
    return OUR_WORDS["found_named"].format(drive=first["drive"]) if first else None


def _adopt_drive_there(sf, h):
    """Their yes to the folder at the path already on file, when the drive there today is another one than the note's:
    the note goes to that drive, as `posts.py setup --home` puts it. True when it did. Saves nothing."""
    p = sf["posts"]
    note = p.get("drive")
    here = this_computer.drive_id(h) if isinstance(note, dict) and note.get("id") and h.is_dir() and is_card(h) is None else None
    if not here or str(here) == str(note["id"]):
        return False
    p.pop("drive")
    p.pop("apart", None)
    keep_home_facts(sf, chosen=True)
    sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                       f"Your Assistant folder is the one already in {place_words(h.parent)}."})
    return True


def adopt(place=None, home=None):
    """Write what they said yes to after find_existing(): place, where backups go from now on (a drive or a
    folder on one that already holds backups' records); home, an Assistant folder that is already there. Either
    or both. Returns {"state": "saved" | "same" | "stop", "why", "place", "home"}. It never changes a drive or an
    Assistant folder that is already on file, and makes no folder. A Studio File that is there and can't be read,
    with no version before, has its bytes kept beside it (studio.damaged-..., never deleted) once there is
    something of theirs to save in its place: their yes starts the settings afresh. With nothing to save it is
    left exactly where it is."""
    sf = load()
    how = state()
    if how == "busy":
        return {"state": "stop", "why": CANT_READ}
    afresh = how == "unreadable"      # set aside only if their yes really gives the settings something to hold
    if afresh:
        sf = {}
    d = sf.setdefault("drives", {})
    changed, stops = False, []
    if place:
        root = this_computer.drive_root(place)
        if d.get("session"):
            if not _same(d["session"], root):
                stops.append(OUR_WORDS["adopt_drive_on_file"])
        elif not root.is_dir():
            stops.append(OUR_WORDS["adopt_not_place"])
        else:
            why = []
            if set_drive(d, "session", root, why):
                changed = True
                n = sf.setdefault("naming", {})
                if not n.get("folder_pattern"):          # only when no naming is on file
                    n.update(OFFERED[0])
                    n.pop("example", None)
                    n.setdefault("file_names", FILE_NAMES_DEFAULT)
                sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                                   f"Backups go into {place_words(d['session'])}: found there from before."})
            else:
                stops.append(why[0] if why else OUR_WORDS["adopt_not_place"])
    if home:
        h = Path(home).expanduser()
        on_file = (sf.get("posts") or {}).get("home")
        if on_file:
            if not _same(on_file, h):
                stops.append(OUR_WORDS["adopt_home_on_file"])
            elif _adopt_drive_there(sf, h):          # the same place, on another drive than the note says: theirs is this one
                changed = True
        elif not (h.is_dir() and h.name in ASSISTANT_NAMES and _assistant_folder(h)[0]) or is_card(h) is not None:
            stops.append(OUR_WORDS["adopt_not_home"])
        else:
            try:
                h = h.resolve()
            except OSError:
                pass
            sf["posts"] = {"home": str(h), "made": datetime.now().isoformat(timespec="seconds")}
            keep_home_facts(sf, chosen=True)
            sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note":
                                               f"Your Assistant folder is the one already in {place_words(h.parent)}."})
            changed = True
    got = {"place": d.get("session"), "home": (sf.get("posts") or {}).get("home")}
    if afresh and not changed:
        return dict(got, state="stop", why=" ".join(stops) or CANT_READ)
    if changed:
        try:
            save(sf, afresh=afresh)      # afresh: the damaged file's bytes are kept beside it; it is never moved away first
        except OSError:
            return dict(got, state="stop", why=CANT_READ)
    if stops:
        return dict(got, state="stop", why=" ".join(stops), saved=changed)
    return dict(got, state="saved" if changed else "same")


def learn_pattern(example):
    """From a folder name they pasted: where the date is, how it is written, what sits between."""
    ex = example.strip()
    for rx, fmt in DATE_FORMS:
        m = re.search(rx, ex, re.IGNORECASE)
        if not m:
            continue
        try:  # make sure the spelling really parses as that format
            datetime.strptime(m.group(0).replace("Sept", "Sep"), fmt.replace("%-d", "%d"))
        except ValueError:
            continue
        before, after = ex[:m.start()], ex[m.end():]
        words = lambda s: re.search(r"[A-Za-z0-9]", s) is not None  # noqa: E731
        if words(before):
            # the shoot comes first; whatever punctuation sits between it and the date is the separator
            sep = re.search(r"[^A-Za-z0-9]*$", before).group(0)
            shoot = before[:len(before) - len(sep)]
            pat = "{shoot}" + sep + "{date}" + after
        elif words(after):
            sep = re.match(r"^[^A-Za-z0-9]*", after).group(0)
            shoot = after[len(sep):]
            pat = before + "{date}" + sep + "{shoot}"
        else:
            return None
        got = {"folder_pattern": pat, "date_format": fmt, "example": ex, "example_shoot": shoot.strip()}
        if " " not in shoot.strip() and "_" in shoot:
            got["space"] = "_"  # they write Smith_Family, so the Studio does too
        return got
    return None


def render(naming, shoot, when):
    """The folder name their pattern gives this shoot on this date."""
    pat = naming.get("folder_pattern") or "{shoot}, {date}"
    fmt = naming.get("date_format") or "%b %-d %Y"
    if isinstance(when, str):
        when = datetime.fromisoformat(when[:19] if len(when) > 10 else when)
    out = pat.replace("{date}", this_computer.strftime(when, fmt)).replace("{shoot}", shoot.replace(" ", naming.get("space", " ")))
    out = re.sub(r'[\\/:*?"<>|]+', " ", out).strip(" .")
    return this_computer.unreserved(out)   # "Nul_. Family", not "Nul. Family_" (which Windows still reads as NUL)


def place_words(path):
    """A folder the way a photographer would say it: "Big Kahuna", or "Photo Shoots on Big Kahuna"; a folder on
    the computer itself by its name ("Pictures on this Mac")."""
    if not path:
        return ""
    path = Path(path)
    drive = this_computer.drive_words(path)
    if not drive:
        return f"{path.name or path} on this {this_computer.COMPUTER}"
    here = path.name
    return drive if (not here or here == drive or len(path.parts) <= 3) else f"{here} on {drive}"


SECOND_EACH_TIME = ("A second copy is yours to ask for after each backup, on its report",
                    "a second copy when you ask for one on the report")       # ours, a draft (Nicole, Nov 23: "ask each time")
SECOND_EACH_TIME_MD = "- Second copy: asked for each time, with Make a second copy on a backup's report"


def second_remembered():
    """Is a saved second drive still used by itself after every backup? Not since Nov 23 (Nicole: ask each time).
    The one switch is second_copy.REMEMBER_SECOND; a drive saved before then stays on file, unused."""
    try:
        import second_copy
        return bool(second_copy.REMEMBER_SECOND)
    except Exception:  # noqa: BLE001
        return False


def glance(sf=None):
    """The usual, to glance at before a backup (Dustin, Nov 11: from the second backup on, "a quick little list for
    them to glance at so they can see all of the settings up front", then Looks good or Change something).
    (lines, one line): each setting as a short plain line, and all of them in one line for the question itself.
    ([], "") when there is no setup yet."""
    sf = load() if sf is None else sf
    drives_ = (sf or {}).get("drives", {})
    if not drives_.get("session"):
        return [], ""
    naming = sf.get("naming", {})
    lines = [("Photos go onto " + place_words(drives_["session"]), "photos onto " + place_words(drives_["session"]))]
    second = drives_.get("second") if second_remembered() else None
    lines.append(("A second copy goes onto " + place_words(second), "a second copy onto " + place_words(second)) if second
                 else SECOND_EACH_TIME if not second_remembered() else ("No second copy", "no second copy"))
    label = naming.get("label")
    if not label and naming.get("folder_pattern"):
        try:
            label = render(naming, "Smith Family", "2026-10-18T10:00:00")
        except Exception:  # noqa: BLE001
            label = None
    if label:
        lines.append((f"Folders named like \u201c{label}\u201d", f"folders like \u201c{label}\u201d"))
    if camera_names(naming):
        lines.append(("Photos keep the camera's own names", "photos keep the camera's names"))
    else:
        lines.append(("Photos named after the shoot, with the camera's number kept", "photos named after the shoot"))
    note = sf.get("note") or {}
    if CLIENT_NOTES and note.get("on"):
        how = "the way you write" if note.get("sample") else {"warm": "warm and personal", "plain": "short and plain",
                                                             "playful": "playful"}.get(note.get("tone"), "in your voice")
        sign = " / ".join(x.strip() for x in (note.get("sign_off") or "").splitlines() if x.strip())
        lines.append((f"Client notes written {how}" + (f", signed \u201c{sign}\u201d" if sign else ""), f"client notes {how}"))
    try:   # how often they post, from the posting queue's own record
        import json as _json
        import os as _os
        home = Path(_os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
        per_week = _json.loads((home / "posting.json").read_text(encoding="utf-8")).get("interval")
        if per_week:
            import posting_queue
            words = posting_queue.interval_words(per_week)
            lines.append((f"Posts lined up at {words}", f"posts at {words}"))
    except Exception:  # noqa: BLE001  (no posting record yet, or it cannot be read: the line is simply left out)
        pass
    one = "; ".join(short for _, short in lines)
    return [long for long, _ in lines], one[:1].upper() + one[1:] + "."


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("glance", help="the usual, as short plain lines to glance at before a backup, and as one line for the question")
    sub.add_parser("drives")
    sub.add_parser("cards", help="memory cards in right now: one line each, the path first")
    sub.add_parser("found", help="what the Assistant already made on the drives plugged in (for someone whose settings are gone). A look; writes nothing")
    ad = sub.add_parser("adopt", help="on their yes, after `found`: use the Assistant folder and the backups' place that are already there")
    ad.add_argument("--home", help="the Assistant folder that `found` printed")
    ad.add_argument("--place", help="where backups go from now on: the place `found` printed")
    i = sub.add_parser("internal", help="is this folder on the computer's own disk? prints yes or no")
    i.add_argument("path")
    s = sub.add_parser("set")
    s.add_argument("--drive")
    s.add_argument("--second")
    s.add_argument("--no-second", action="store_true")
    s.add_argument("--mine", metavar="DRIVE", help="after THEY say so: this drive is their own photo drive even though it has a "
                   "camera folder (DCIM) at its top, so it is no longer taken for a memory card. The drive's path or name")
    s.add_argument("--example", help="a folder name from a past shoot to match")
    s.add_argument("--folder-pattern")
    s.add_argument("--date-format")
    s.add_argument("--offered", type=int, help="1 or 2: one of the two offered patterns")
    s.add_argument("--file-names", choices=["original", "shoot"])
    s.add_argument("--note", help="a line to remember about their setup (e.g. shoots kept on the computer's own disk, said OK)")
    s.add_argument("--name", help='what they call their helper ("Sherman"); every page and message uses it. "" to go back to the product\'s name')
    df = sub.add_parser("defaults", help="the first backup's setup, chosen by itself: the drive, where on it, the naming. Asks nothing")  # pc-ok: our own command's name, not the Mac's `defaults` tool
    df.add_argument("--drive", help="the answer to the one question: the drive (or a folder on one) their photos go on")
    df.add_argument("--computer", action="store_true", help="they chose the computer itself: a Shoots folder inside Pictures")
    df.add_argument("--source", help="the card or folder about to be backed up; a drive that holds it is never chosen")
    df.add_argument("--dry-run", action="store_true", help="say what would be chosen; write nothing")
    p = sub.add_parser("pattern")
    p.add_argument("example")
    r = sub.add_parser("render")
    r.add_argument("shoot")
    r.add_argument("date")
    a = ap.parse_args()

    if a.cmd == "show":
        sf = load()
        print(as_markdown(sf) if sf else "No Studio File yet. The first 'backup now' sets it up.")
        return
    if a.cmd == "glance":
        lines, one = glance()
        if not lines:
            print("No setup yet. The first 'backup now' sets it up by itself.")
            return
        print("THE USUAL (say these to them, one short line each, exactly as written):")
        for ln in lines:
            print(ln)
        print("ONE LINE (put this in the question itself):")
        print(one)
        return
    if a.cmd == "defaults":
        if a.source:
            # the card is asked whether it answers before anything looks at it (as night.py does): a card that
            # has gone quiet stops here in half a minute, never a silent wait
            import cards
            if not cards.answers(a.source):
                sys.exit(f"STOP: {cards.QUIET_CARD}")
        got = choose_defaults(drive=a.drive, computer=a.computer, write=not a.dry_run, source=a.source)
        if got["state"] == "set":
            print(f"SET: {got['place']} | {got['drive']}")
            print("A drive is already on file. Nothing changed.")
        elif got["state"] == "set-other":
            print(f"SET-OTHER: {got['place']} | {got['drive']}")
            print(f"A different place is already on file ({got['drive']}, {got['where']}), so NOTHING CHANGED and their photos "
                  "would still go there. This command never changes a drive that is on file.")
            print('If they mean this as where their photos go from now on:  studio_file.py set --drive "<path>"')
            print('If it is for this one backup only:  night.py --source "<card>" --dest "<path>"')
            sys.exit(6)
        elif got["state"] in ("chose", "would"):
            print(f"{'CHOSE' if got['state'] == 'chose' else 'WOULD CHOOSE'}: {got['place']} | {got['drive']} | {got['where']}")
            if got["state"] == "would":
                print("Nothing written (dry run).")
        elif got["state"] == "stop":
            top = card_for_place(this_computer.drive_root(a.drive)) if a.drive else None
            if top is not None and got["why"] in (CARD_WORDS, card_line(top)):      # the reason, and the way out, as `set --drive` says it
                sys.exit(f"STOP: {got['why']}\n  Nothing was saved. Only if THEY say that drive is their own photo drive:  "
                         f"studio_file.py set --mine \"{top}\"   and then this command again.")
            sys.exit(f"STOP: {got['why']}")
        else:
            print("\n".join(ask_words(got["state"], got.get("drives", ()), got.get("skipped", ()), got.get("left_off", ()))))
            sys.exit(4 if got["state"] == "ask-none" else 3)
        return
    if a.cmd == "found":
        sf = peek()
        found = find_existing()
        on_file_home = (sf.get("posts") or {}).get("home")
        lost_home = bool(on_file_home) and not _there(home_today(sf))      # on file, and not there: said, never adopted
        on_file_drive = (sf.get("drives") or {}).get("session")
        new = [f for f in found if (f["home"] and (lost_home or not on_file_home)) or (f["backups"] and not on_file_drive)]
        if state() == "unreadable":
            print("SETTINGS: there, and can't be read. `adopt` on their yes sets that file aside (never deleted) and starts the settings from what is found here.")
        if not new:
            print("NONE: nothing of the Assistant's found on the drives plugged in that is not already on file.")
            return
        for f in new:
            print(f"FOUND: {f['drive']} | {f['words']}")
            line = "  On their yes:  studio_file.py adopt"
            if f["home"] and lost_home:
                print("  " + OUR_WORDS["home_lost"].format(was=on_file_home, home=f["home"]))
                if not (f["backups"] and not on_file_drive):
                    continue
            if f["home"] and not on_file_home:
                print(f"  Assistant folder: {f['home']}")
                line += f' --home "{f["home"]}"'
            if f["backups"] and not on_file_drive:
                print(f"  Backups' records at: {f['path']}")
                line += f' --place "{f["path"]}"'
            print(line)
        print("Say what was found in one plain line and ask whether to use it. Adopt nothing unasked; make no new Assistant folder while one is found.")
        return
    if a.cmd == "adopt":
        if not a.home and not a.place:
            sys.exit("STOP: say what to adopt: --home and/or --place, as `studio_file.py found` printed them.")
        got = adopt(place=a.place, home=a.home)
        if got["state"] == "stop":
            sys.exit(f"STOP: {got['why']}" + (" (The rest was saved.)" if got.get("saved") else ""))
        print(f"{'ADOPTED' if got['state'] == 'saved' else 'SAME'}: photos go to {got.get('place') or '(not set)'} | "
              f"Assistant folder {got.get('home') or '(not set)'}")
        return
    if a.cmd == "cards":
        found = cards_in()
        if not found:
            print("No memory card in right now.")
        for c in found:
            print(f"{c['path']}   {c['shown']}")
        return
    if a.cmd == "drives":
        found = drives()
        if not found:
            print(f"No drives plugged in besides the {this_computer.COMPUTER} itself.")
        for ln in drive_lines(found):
            print(ln)
        return
    if a.cmd == "internal":
        print("yes" if on_internal_disk(a.path) else "no")
        return
    if a.cmd == "pattern":
        got = learn_pattern(a.example)
        if not got:
            sys.exit("Could not find a date in that name. Ask where the date goes, or offer the two patterns.")
        print(json.dumps(got, indent=1))
        print("Smith Family on Oct 18, 2026 would be:", render(got, "Smith Family", date(2026, 10, 18)))
        return
    if a.cmd == "render":
        print(render(load().get("naming", {}), a.shoot, a.date))
        return

    sf = load()
    if cant_read():
        sys.exit(f"STOP: {CANT_READ}")     # never a setting saved over a Studio File that could not be read
    if a.mine:
        why = []
        if not mark_mine(a.mine, why):
            sys.exit(f"STOP: {why[0] if why else CANT_READ}")
        sf = load()                        # the mark was saved; anything else on this command goes on top of it
    d = sf.setdefault("drives", {})
    n = sf.setdefault("naming", {})
    if a.note:
        sf.setdefault("notes", []).append({"on": date.today().isoformat(), "note": a.note})
    if a.name is not None:
        sf["name"] = " ".join(a.name.split())[:40]
    if a.drive:
        keep_home_facts(sf)      # which drive the Assistant folder is on, while the old photo drive's facts still say
    # drive_root: on a PC a bare "E:" means the top of drive E (Python alone would read it as wherever it last
    # was on E). On a Mac it is the path as given, exactly as before.
    for key, named in (("session", a.drive), ("second", a.second)):
        why = []
        if named and not set_drive(d, key, named, why):
            if why:      # a memory card: the reason, and (for the Assistant, not to be read out) the way out
                sys.exit(f"STOP: {why[0]}\n  Nothing was saved. Only if THEY say that drive is their own photo drive:  "
                         f"studio_file.py set --mine \"{named}\"   and then this command again.")
            sys.exit(f"STOP: {named} is not a folder I can see.")
    if a.drive:
        keep_home_facts(sf)      # and again: the drive just picked may be a new one, with the Assistant folder on it
    if a.no_second:
        d["second"] = None
        keep_drive_facts(d, "second")
    if a.example:
        got = learn_pattern(a.example)
        if not got:
            sys.exit("Could not find a date in that example.")
        n.update(got)
    if a.offered:
        n.update(OFFERED[a.offered - 1])
        n.pop("example", None)
    if a.folder_pattern:
        n["folder_pattern"] = a.folder_pattern
        n.pop("example", None)
    if a.date_format:
        n["date_format"] = a.date_format
    if a.file_names:
        n["file_names"] = a.file_names
        n["file_names_chosen"] = True      # said by the photographer (in the chat): never switched by a later version
        n["files_since"] = FILES_SINCE
    save(sf)
    print(as_markdown(sf))


def _main():
    """main(), with a save that could not be made said in a plain line (the settings stay as they were: a save is
    whole or not at all), never as a Python error. Only a refused SAVE says "as they were": any other trouble
    gets a line that claims nothing about the settings, and an output that was cut off (the Assistant piped the
    command into `head`) ends quietly, since whatever the command did, it did."""
    ending = None
    try:
        try:
            main()
        except SystemExit as e:
            ending = e                   # the command's own ending, kept until its output is out
        sys.stdout.flush()               # a closed output is met here, not as the program ends
    except Unreadable as e:
        raise SystemExit("STOP: " + e.words)
    except record_file.Unreadable as e:
        raise SystemExit("STOP: " + CANT_READ)
    except NotSaved as e:                # the save itself was refused: the one case that may say "as they were"
        full = own_disk_full()
        raise SystemExit("STOP: " + (full or OUR_WORDS["not_saved"]) + f"\n(for the Assistant, not to be read out: {_cause(e)})")
    except BrokenPipeError:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError, AttributeError):
            pass
        if ending is None:
            ending = SystemExit(0)
    except OSError as e:                 # any other trouble: a line that does not say whether settings changed
        full = own_disk_full()
        raise SystemExit("STOP: " + (full or OUR_WORDS["trouble"]) + f"\n(for the Assistant, not to be read out: {type(e).__name__}: {e})")
    if ending is not None:
        raise ending


def _cause(e):
    c = e.__cause__ or e
    return f"{type(c).__name__}: {c}"


if __name__ == "__main__":
    _main()
