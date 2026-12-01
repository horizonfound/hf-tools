#!/usr/bin/env python3
"""The next card of a shoot (Nicole, v35 section 7 item 4: "Got another card from this shoot?" on the report).

Back up the next card on a backup's report leaves one small note, ~/.studio/next-card.json: which backup the next
card belongs with. It opens the Back up a card box, which says so in one line ("This card goes on the same report
as ..."), with a way to say it is not. The backup that box starts takes the note (backup_job.start) and is linked
to that backup, so one report shows both cards (night.py --with, shoot_report.py link: records and pages only; each
card's photos stay in the folders that card's backup made). Back up a new shoot clears the note.

The note is a few plain facts, never a photo and never anything on a drive. It is good for NEXT_CARD_MINUTES and
only while the backup it names can still be found; it is taken (emptied, never removed) by the one backup that
uses it, so no later backup is ever linked by an old press.

    python3 next_card.py show                  the note as it stands
    python3 next_card.py note "<backup>"       the next card backed up from the home page goes with this backup
    python3 next_card.py clear
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
NOTE = HOME / "next-card.json"
NEXT_CARD_MINUTES = 120      # how long after the press the next backup still counts as "the next card"
OUR_WORDS = {   # ours, drafts for Dustin and Nicole
    "box_line": "This card goes on the same report as {name}.",
    "box_off": "Not the same shoot",
    "box_off_done": "OK. This card gets a report of its own.",
}


def _now():
    return datetime.now()


def _write(obj):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = NOTE.with_name(f".{NOTE.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, NOTE)
    except OSError:
        try:
            tmp.unlink()        # our own scratch copy
        except OSError:
            pass
        raise


def shown_name(studio):
    """What a page calls that backup: its shoots by name ("Beach" or "Beach and Palms" or "Beach and 2 more"),
    else the backup's own name. Text only; never a path."""
    studio = Path(studio)
    try:
        sh = json.loads((studio / "shoots.json").read_text(encoding="utf-8")).get("shoots") or []
        names = [" ".join(str(s.get("name") or s.get("suggested") or "").split()) for s in sh if isinstance(s, dict)]
        names = [n for n in names if n]
    except (OSError, ValueError, AttributeError):
        names = []
    if len(names) == 1:
        return names[0][:80]
    if len(names) == 2:
        return f"{names[0][:60]} and {names[1][:60]}"
    if names:
        return f"{names[0][:60]} and {len(names) - 1} more"
    try:
        session = str(json.loads((studio / "manifest.json").read_text(encoding="utf-8")).get("session") or "")
    except (OSError, ValueError, AttributeError):
        session = ""
    session = session.split(" ", 1)[1] if session[:10].count("-") == 2 and " " in session else session
    return (session or "your last backup")[:80]


def note(studio):
    """The next card backed up from the home page goes on this backup's report. Returns the name a page shows."""
    studio = Path(studio)
    name = shown_name(studio)
    _write({"with": str(studio), "name": name, "when": _now().isoformat(timespec="seconds")})
    return name


def clear():
    """No card is waiting to be linked. The note is emptied, never removed; nothing when it is empty already."""
    try:
        if json.loads(NOTE.read_text(encoding="utf-8")).get("with"):
            _write({"with": None, "cleared": _now().isoformat(timespec="seconds")})
    except (OSError, ValueError, AttributeError):
        pass


def pending():
    """{"with": <records>, "name"} when a press of Back up the next card is still good: made in the last
    NEXT_CARD_MINUTES, for a backup whose records are there right now. Else None. Changes nothing."""
    try:
        d = json.loads(NOTE.read_text(encoding="utf-8"))
        records, when = d.get("with"), datetime.fromisoformat(str(d.get("when")))
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    if not records or not isinstance(records, str):
        return None
    age = (_now() - when).total_seconds()
    if age < -60 or age > NEXT_CARD_MINUTES * 60:
        return None
    try:
        if not (Path(records) / "manifest.json").is_file():
            return None
    except OSError:
        return None
    return {"with": records, "name": " ".join(str(d.get("name") or "").split())[:200] or shown_name(records)}


def take():
    """The note, for the one backup that is starting now; then it is emptied, so no later backup uses it."""
    got = pending()
    if got:
        try:
            _write({"with": None, "taken": _now().isoformat(timespec="seconds"), "was": got["with"]})
        except OSError:
            return None         # a note that cannot be emptied is not used: never a link made twice
    return got


def main():
    this_computer.utf8_output()
    if len(sys.argv) >= 2 and sys.argv[1] == "show":
        got = pending()
        print(f"The next card goes on the same report as {got['name']}." if got else "No card is waiting to go on another backup's report.")
    elif len(sys.argv) == 3 and sys.argv[1] == "note":
        from where import locate
        _, studio = locate(sys.argv[2])
        print(f"The next card backed up from the home page goes on the same report as {note(studio)}.")
    elif len(sys.argv) >= 2 and sys.argv[1] == "clear":
        clear()
        print("Cleared. The next card gets a report of its own.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
