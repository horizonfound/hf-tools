#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cards
import this_computer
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
        "again.")
A_FEW = ("{n} of this card's {total} files {are} no longer where the backup put {them} (moved, renamed or deleted since). If that wasn't "
         "you, keep the card as it is and tell the Assistant.")
CANT_TELL = ("I can't tell right now whether every photo from this card is still safe on your drive. Keep the card as it is, and tell the "
             "Assistant before you format it.")
COPYING = "A second copy is still being made from this card. It won't be long."
ON_A_PC = ("I can't eject a card on a PC yet. Click the small USB icon by the clock at the bottom right, "
           "then pick the card. When it says it is safe, pull it out and put the next one in.")


def words(text):
    return text.format(computer=this_computer.COMPUTER, files=this_computer.FILES_APP)


def is_card(path):
    path = Path(path)
    try:
        if not (os.path.ismount(str(path)) and (path / "DCIM").is_dir()):
            return False
    except OSError:
        return False
    try:
        import studio_file
        return not studio_file.mine(path)
    except Exception:
        return True


def standing(path):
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
        if what == "join":
            left = night.photos_gone(root, studio)
            unsure = left is None or left[0] > 0
        kept = settle.keep_card(studio)
        unsure = unsure or bool(kept.get("unread"))
        if kept["line"] and not kept.get("unread"):
            return ("gone", n, total) if what == "gone" else no
        if what == "gone":
            import second_copy
            if (second_copy.changed_in_place(root, studio, card=path) or {}).get("damaged"):
                return no
            if (n - in_a_renamed_folder(Path(root), Path(studio), files)) * 2 > total:
                return "gone", n, total
        return "unsure" if unsure else "yes", n, total
    except (Exception, SystemExit):
        return no


def in_a_renamed_folder(root, studio, files):
    import second_copy
    lost = {}
    for key, rels in second_copy.main_view(root, studio, list(files))["places"].items():
        rels = [Path(r) for r in rels if len(Path(r).parts) > 1]
        if key in files and rels and not any((root / r).is_file() for r in rels):
            lost.setdefault(rels[0].parts[0], []).append((Path(*rels[0].parts[1:]), files[key].get("size")))
    beside = [d for d in root.iterdir() if lost and not d.name.startswith(".") and d.is_dir()]

    def named(d, rows):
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


LOOKED = {}


def backed_up(path):
    LOOKED[str(path)] = got = standing(path)
    return got[0] in ("yes", "unsure")


def copying_from(path):
    try:
        import second_copy
        return bool(second_copy.reading_card(path))
    except (Exception, SystemExit):
        return False


def backing_up(path):
    try:
        import backup_lock
        return bool(backup_lock.reading_card(path))
    except (Exception, SystemExit):
        return False


def let_go(path):
    try:
        r = subprocess.run(["diskutil", "eject", str(path)], capture_output=True, encoding="utf-8", errors="replace", timeout=45)
        return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        return False, "quiet"
    except OSError as e:
        return False, str(e)


def eject(path):
    if this_computer.WINDOWS:
        return 3, words(ON_A_PC)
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
