#!/usr/bin/env python3
"""Eject a memory card once its photos are safe (Dustin, Nov 11: with more than one card, "there should be like
an eject my card button so that they click that and then it ejects the card and then it's like, okay, now go ahead
and pop in your new one").

    python3 eject_card.py "<the card's path>"

Ejecting does not change the card: nothing on it is written, renamed or deleted (rule 1). It only tells the
computer to let go of it, so it is safe to pull out. Three things are checked first, and any one refuses:

  - it is a memory card (a drive of its own with a DCIM folder at the top), never the photo drive or a folder
  - this card's backup is finished: every file copied and checked (the card ledger knows it), and its photos are still on
    the drive. A few that are not where the backup put them (a test shot deleted, a folder renamed in Finder) don't hold
    the card: it is ejected, and one line says how many. When that can't be told right now, the card is ejected too
    (ejecting changes nothing on it), and one line says to keep it as it is
  - no second copy is being read from it right now (second_copy.py): then one plain line, and nothing else
  - no backup is running from it right now (night.py's own lock, or a backup started from the home page that is
    between two of its steps): then one plain line, and nothing else. Asked FIRST, before anything else looks at
    the card, so a card that is mid-copy is never even asked whether it answers.

Every touch of the card has a time limit, so a card that has gone quiet gets plain words, not a silent wait.
Exit codes: 0 the card is out, 1 the computer would not let go of it, 2 refused (says why), 3 not on this computer yet.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cards  # noqa: E402
import this_computer  # noqa: E402
this_computer.utf8_output()

OUT = "Your card is out. Pull it from the reader, and put the next one in."
IN_USE = ("Something on this {computer} is still using the card (a {files} window, or a photo app looking at it). "
          "Close it and try again.")
QUIET = ("The card isn't answering, so I can't eject it. Nothing of mine is using it. "
         "Eject it yourself in {files}; if that won't work either, it is safe to pull it out once nothing is copying.")
NOT_A_CARD = "That isn't a memory card, so I won't eject it."
NOT_SAFE = ("This card isn't backed up yet, so I won't eject it on my own. Say \"backup now\" first, "
            "or eject it yourself in {files}.")
GONE = ("Some of this card's photos are no longer where the backup put them (moved, renamed or deleted since), so I won't "
        "eject it on my own. If you did that yourself, eject the card in {files}. If not, say \"backup now\" and I'll copy it "
        "again.")   # ours, a draft (B3, D2)
A_FEW = ("{n} of this card's {total} files {are} no longer where the backup put {them} (moved, renamed or deleted since). If that wasn't "
         "you, keep the card as it is and tell the Assistant.")   # ours, a draft (D2)
CANT_TELL = ("I can't tell right now whether every photo from this card is still safe on your drive. Keep the card as it is, and tell the "
             "Assistant before you format it.")   # ours, a draft (BR2)
COPYING = "A second copy is still being made from this card. It won't be long."   # ours, a draft (Nov 19)
ON_A_PC = ("I can't eject a card on a PC yet. Click the small USB icon by the clock at the bottom right, "
           "then pick the card. When it says it is safe, pull it out and put the next one in.")


def words(text):
    return text.format(computer=this_computer.COMPUTER, files=this_computer.FILES_APP)


def is_card(path):
    """A drive of its own with a DCIM folder at the top (what a camera makes). Never a folder on another drive,
    and never a drive they have said is theirs (T5, v26 drive safety: drives.mine in the Studio File)."""
    path = Path(path)
    try:
        if not (os.path.ismount(str(path)) and (path / "DCIM").is_dir()):
            return False
    except OSError:
        return False
    try:
        import studio_file
        return not studio_file.mine(path)
    except Exception:  # noqa: BLE001  (settings that can't be read: a card, as before)
        return True


def standing(path):
    """What this card's backup is today: ("no", 0, 0) not known to be safe; ("gone", n, total) its photos are not on the drive any
    more, all or most of them, or one of the Assistant's own steps lost sight of one (settle.keep_card); ("yes", n, total) it is
    safe to let go of, with n of its files not where the backup put them (0 on an ordinary day); ("unsure", n, total) the backup
    was finished and checked, and whether its photos are all still there can't be told right now (one of the backup's records
    can't be read, or a rename or a join is half done and some are at neither end of it).
    Safe: the card ledger holds a finished backup of this very card (same files, same sizes): every file copied and checked,
    and no problems on record. Never for a card that can't be listed whole right now, or one whose backup could not read a
    folder on it (D6, v26 drive safety), or one whose copies on the drive are known to be damaged by now (D8, B3:
    night.held_backup, a look at names, sizes and times)."""
    no = ("no", 0, 0)
    try:
        fp, held = cards.check(path)
        if not held or (fp or {}).get("partial"):
            return no
        root, studio = held["root"], held["studio"]
        m = json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8"))
        files = m.get("files", {})
        if not (bool(files) and not m.get("problems") and not m.get("unlisted") and all(v.get("dest", {}).get("ok") for v in files.values())):
            return no
        import night
        import settle
        what, more = night.held_backup(root, studio, card=path) if hasattr(night, "held_backup") else ("safe", None)
        if what == "damaged":
            return no
        n, total = more if what == "gone" else (0, len(files))
        unsure = what == "cant-tell"
        if what == "join":                      # half done: a file on its way is looked for at both ends, so an ordinary one says nothing
            left = night.photos_gone(root, studio)
            unsure = left is None or left[0] > 0
        kept = settle.keep_card(studio)
        unsure = unsure or bool(kept.get("unread"))
        if kept["line"] and not kept.get("unread"):     # T24, D1: found by one of the Assistant's own steps, and it still stands
            return ("gone", n, total) if what == "gone" else no
        if what == "gone":
            # D2: a photo they deleted or a folder they renamed is theirs to do. (held_backup stops at the first thing it
            # finds, so whether the ones that ARE there are damaged is asked here.)
            import second_copy
            if (second_copy.changed_in_place(root, studio, card=path) or {}).get("damaged"):
                return no
            if (n - in_a_renamed_folder(Path(root), Path(studio), files)) * 2 > total:
                return "gone", n, total
        return "unsure" if unsure else "yes", n, total
    except (Exception, SystemExit):  # noqa: BLE001  (anything unreadable means "not known to be safe")
        return no


def in_a_renamed_folder(root, studio, files):
    """How many of the files that are not where the backup put them are in a folder right beside it, under their own names and at
    their own sizes: a shoot folder that was given another name by hand. A look only."""
    import second_copy
    lost = {}
    for key, rels in second_copy.main_view(root, studio, list(files))["places"].items():
        rels = [Path(r) for r in rels if len(Path(r).parts) > 1]
        if key in files and rels and not any((root / r).is_file() for r in rels):
            lost.setdefault(rels[0].parts[0], []).append((Path(*rels[0].parts[1:]), files[key].get("size")))
    beside = [d for d in root.iterdir() if lost and not d.name.startswith(".") and d.is_dir()]

    def named(d, rows):
        """Those of the files whose name is in that folder: each folder is listed once, so any of them tells, not just the first."""
        listed, out = {}, []
        for inside, size in rows:
            if inside.parent not in listed:
                try:
                    listed[inside.parent] = {this_computer.name_key(n).casefold() for n in os.listdir(d / inside.parent)}
                except OSError:
                    listed[inside.parent] = set()
            if this_computer.name_key(inside.name).casefold() in listed[inside.parent]:
                out.append((inside, size))
        return out

    def there(d, inside, size):
        try:
            return (d / inside).is_file() and os.stat(d / inside).st_size == size
        except OSError:
            return False

    return sum(max([0] + [sum(there(d, *x) for x in named(d, rows)) for d in beside])
               for rows in lost.values())


LOOKED = {}       # the card's path -> what backed_up found, so eject() says it without looking twice


def backed_up(path):
    """True when this card may be let go of (standing above)."""
    LOOKED[str(path)] = got = standing(path)
    return got[0] in ("yes", "unsure")


def copying_from(path):
    """True while a second copy is being made that reads this card (second_copy.py, started from the report).
    Anything that cannot be asked means no: ejecting is then the computer's own to allow or refuse."""
    try:
        import second_copy
        return bool(second_copy.reading_card(path))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def backing_up(path):
    """True while a backup is running that was started on this card (backup_lock.py: night.py holds the one
    backup lock for as long as it runs; a page-started job counts between its steps too)."""
    try:
        import backup_lock
        return bool(backup_lock.reading_card(path))
    except (Exception, SystemExit):  # noqa: BLE001  (cannot be asked: ejecting is then the computer's own to allow or refuse)
        return False


def let_go(path):
    """Ask the Mac to eject it. (ok, what it said)."""
    try:
        r = subprocess.run(["diskutil", "eject", str(path)], capture_output=True, encoding="utf-8", errors="replace", timeout=45)  # pc-ok: a Mac only (main returns before this on a PC)
        return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        return False, "quiet"
    except OSError as e:
        return False, str(e)


def eject(path):
    """(exit code, the words to say)."""
    if this_computer.WINDOWS:
        return 3, words(ON_A_PC)   # unproven on a real PC
    if backing_up(path):
        import backup_lock
        return 2, backup_lock.BUSY_CARD
    if not cards.answers(path):
        return 1, words(QUIET)
    if not is_card(path):
        return 2, NOT_A_CARD
    LOOKED.pop(str(path), None)
    safe = backed_up(path)
    what, n, total = LOOKED.get(str(path), ("", 0, 0))
    if not safe:
        return 2, words(GONE if what == "gone" else NOT_SAFE)
    if copying_from(path):
        return 2, COPYING
    ok, said = let_go(path)
    if ok and what == "unsure":
        return 0, OUT + " " + CANT_TELL
    if ok:
        return 0, OUT + (" " + A_FEW.format(n=f"{n:,}", total=f"{total:,}", are="is" if n == 1 else "are",
                                            them="it" if n == 1 else "them") if n else "")
    return 1, words(QUIET if said == "quiet" else IN_USE)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('usage: eject_card.py "<the card\'s path>"')
    code, say = eject(sys.argv[1])
    print(say, flush=True)
    sys.exit(code)
