#!/usr/bin/env python3
"""The next card of a shoot.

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
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
NOTE = HOME / "next-card.json"
NEXT_CARD_MINUTES = 120
OUR_WORDS = {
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
            tmp.unlink()
        except OSError:
            pass
        raise


def shown_name(studio):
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
    studio = Path(studio)
    name = shown_name(studio)
    _write({"with": str(studio), "name": name, "when": _now().isoformat(timespec="seconds")})
    return name


def clear():
    try:
        if json.loads(NOTE.read_text(encoding="utf-8")).get("with"):
            _write({"with": None, "cleared": _now().isoformat(timespec="seconds")})
    except (OSError, ValueError, AttributeError):
        pass


def pending():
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
    got = pending()
    if got:
        try:
            _write({"with": None, "taken": _now().isoformat(timespec="seconds"), "was": got["with"]})
        except OSError:
            return None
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
