#!/usr/bin/env python3
"""Style notes (round 26, Nicole's mock-up feedback-boxes.html): what the photographer said they'd change about a
pick, kept word for word, with the date, the shoot and the format, and read before every pick.

    python3 style_notes.py show                         every note, newest first (read before any pick)
    python3 style_notes.py add "<kit>" --format reel [--reel "<name>"]
    python3 style_notes.py add "<kit>" --format carousel|stories
                         keeps the words from the page's box: the reel's "Do you like the photos I picked?" (that
                         reel), or the designer's "Do you like the photos (and layouts) I picked?" (the set or design
                         whose note changed last)
    python3 style_notes.py add "<kit>" --format reel|carousel|stories|single --words "<their words>"
                         words they said in the chat instead

The file is <STUDIO_HOME>/style-notes.json: {"notes": [{"date", "shoot", "kit", "format", "words"[, "reel"|"design"]}]}.
Nothing is reworded, merged or dropped; the same words for the same shoot and format are kept once.
Exit codes: 0 done, 1 a problem, 2 nothing there.
"""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arrange  # noqa: E402

FORMATS = ("reel", "carousel", "stories", "single")
NEXT = {"reel": "Pick my reel photos", "carousel": "Pick my carousel photos", "stories": "Pick my story photos", "single": "Pick from my library"}


def then(fmt, reel, kit=None):
    """What the Assistant does next, said after the words are kept (round 26)."""
    if kit is not None:
        import single_posts
        if single_posts.is_standing_name(kit.name):      # ours (v39 fix): a single post is picked from the library
            fmt = "single"
    layout = "" if fmt not in ("carousel", "stories") else (      # ours (v39 fix): the page asks about the layouts too
        f"If their words are about the layouts, lay it out again: design.py {'story-fill' if fmt == 'stories' else 'fill'} \"<shoot>\" "
        "--layouts <file> --design <id> --replace (the words on it and their logo stay). ")
    return (f"Now pick this one {('reel' + (' (' + reel + ')' if reel else '')) if fmt == 'reel' else 'single post' if fmt == 'single' else fmt} again, "
            f"the way \"{NEXT[fmt]}\" is picked, with their words in mind; save it the same way, and tell them in one line what changed. "
            + layout + "From now on their words are weighed in every pick, never applied as a rule.")
NOTES = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio")) / "style-notes.json"


def load():
    """The notes, oldest first. ours (v39 fix): read as ideas.py reads a record: there but not readable right now is
    ideas.Unreadable, never an empty list; a damaged file is kept aside and the version before used."""
    import ideas
    return [n for n in ideas._read(NOTES, {"notes": []}).get("notes") or [] if isinstance(n, dict) and isinstance(n.get("words"), str)]


def _from_page(kit, fmt, reel):
    """(words, extra) from the page's box, or (None, why)."""
    if fmt == "reel":
        import reel_page
        vid = None
        if reel:
            vid, why = reel_page.which_reel(kit, reel)
            if vid is None:
                return None, why
        try:
            st = reel_page.state(kit, vid)
        except reel_page.RecordUnreadable as e:          # v26 drive safety (D14, review)
            return None, reel_page.chat_words(kit, e)
        if st is None:
            return None, "couldn't read this shoot's reel."
        v = (st["saved"] or {}).get("likes_ask")
        name = reel_page.reels.name_of({"versions": st["versions"]}, st["current"], reel_page.REEL_FIRST)
        return (v.strip(), {"reel": name}) if isinstance(v, str) and v.strip() else (None, f"the reel \"{name}\" has no note in its box.")
    if fmt in ("carousel", "stories"):
        import design
        got = [d for d in design.list_designs(kit, fmt) if (d.get("likes") or "").strip()]
        if not got:
            return None, f"no {fmt} design of this shoot has a note in its box."
        d = max(got, key=lambda d: float(d.get("likes_t") or d.get("t") or 0))
        return d["likes"].strip(), {"design": d["name"]}
    return None, "a single post has no box: give their words with --words."


def cmd_add(a):
    import ideas
    kit = ideas.kit_by_words(a.kit)          # ours (v39 fix): the shown name in the line they paste, or a few words
    if kit is None:
        print("Nothing was saved.")
        return 1
    import look
    shoot = look.kit_shown(kit.name)
    if a.words is not None:
        words, extra = a.words.strip(), ({"reel": a.reel} if a.reel else {})
    else:
        words, extra = _from_page(kit, a.format, a.reel)
        if words is None:
            print(f"STOP: {extra} Ask them what they'd change, then add it with --words. Nothing was saved.")
            return 2
    if not words:
        print("STOP: there are no words to keep. Nothing was saved.")
        return 1
    try:
        with arrange.locked(NOTES.with_name("style-notes.lock")):     # ours (v39 fix): read and saved in one go, the version before kept
            notes = load()
            if any(n.get("words") == words and n.get("kit") == kit.name and n.get("format") == a.format for n in notes):
                print(f"Already in their style notes ({shoot}, {a.format}), word for word:\n  {words}")
                print(then(a.format, extra.get("reel"), kit))
                return 0
            notes.append(dict({"date": time.strftime("%Y-%m-%d"), "shoot": shoot, "kit": kit.name, "format": a.format, "words": words}, **extra))
            ideas._write(NOTES, {"notes": notes})
    except (ideas.Unreadable, arrange.Busy, OSError):
        print("STOP: their style notes couldn't be read or saved just now. Nothing was changed; try again in a moment.")
        return 1
    print(f"Kept in their style notes ({shoot}, {a.format}{', ' + next(iter(extra.values())) if extra else ''}), word for word:\n  {words}")
    print(then(a.format, extra.get("reel"), kit))
    return 0


def cmd_show(_a):
    import ideas
    try:
        notes = load()
    except (ideas.Unreadable, OSError):
        print("Their style notes can't be read right now. Try again in a moment.")
        return 1
    if not notes:
        print("No style notes yet.")
        return 2
    print(f"Their style notes ({len(notes)}), newest first. Their own words: weigh them with the shoot in front of you; they are not rules.")
    for n in reversed(notes):
        where = n.get("reel") or n.get("design")
        print(f"- {n.get('date')} · {n.get('shoot')} · {n.get('format')}{' (' + where + ')' if where else ''}: {n['words']}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="The photographer's style notes, word for word.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    ad = sub.add_parser("add")
    ad.add_argument("kit")
    ad.add_argument("--format", required=True, choices=FORMATS)
    ad.add_argument("--reel")
    ad.add_argument("--words")
    a = p.parse_args(argv)
    return cmd_add(a) if a.cmd == "add" else cmd_show(a)


if __name__ == "__main__":
    sys.exit(main())
