#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arrange

FORMATS = ("reel", "carousel", "stories", "single")
NEXT = {"reel": "Pick my reel photos", "carousel": "Pick my carousel photos", "stories": "Pick my story photos", "single": "Pick from my library"}


def then(fmt, reel, kit=None):
    if kit is not None:
        import single_posts
        if single_posts.is_standing_name(kit.name):
            fmt = "single"
    if fmt == "reel" and kit is not None:
        import reel_page
        vid, _why = reel_page.which_reel(kit, reel)
        kind = reel_page.kinds_of(reel_page.load(kit)).get(vid) if vid else None
        name = f" --reel \"{reel}\"" if reel else ""
        end = ", and tell them in one line what changed. From now on their words are weighed in every pick, never applied as a rule."
        if kind == reel_page.BROLL_STYLE:
            return (f"This is a B-roll reel: clips only, no photos to pick. Choose its clips again with their words in mind (the reel skill's "
                    f"edit-my-reel.md, \"The whole edit\", steps 1 to 3), set them with reel_page.py direct \"{kit.name}\"{name} --clips <ids, in play order>" + end)
        if kind == "bts":
            return (f"Now change this one reel{' (' + reel + ')' if reel else ''} with their words in mind. About the photos only: pick them again, the way \"{NEXT[fmt]}\" "
                    f"is picked. About the clips, or what comes when: reel_page.py direct \"{kit.name}\"{name} --plays <clip ids and photo numbers, in play order> "
                    "(the reel skill's edit-my-reel.md, \"The whole edit\")" + end)
    layout = "" if fmt not in ("carousel", "stories") else (
        f"If their words are about the layouts, lay it out again: design.py {'story-fill' if fmt == 'stories' else 'fill'} \"<shoot>\" "
        "--layouts <file> --design <id> --replace (the words on it and their logo stay). ")
    return (f"Now pick this one {('reel' + (' (' + reel + ')' if reel else '')) if fmt == 'reel' else 'single post' if fmt == 'single' else fmt} again, "
            f"the way \"{NEXT[fmt]}\" is picked, with their words in mind; save it the same way, and tell them in one line what changed. "
            + layout + "From now on their words are weighed in every pick, never applied as a rule.")
NOTES = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio")) / "style-notes.json"


NEWEST = 20


def load():
    import ideas
    return [n for n in ideas._read(NOTES, {"notes": []}).get("notes") or [] if isinstance(n, dict) and isinstance(n.get("words"), str)]


def _from_page(kit, fmt, reel):
    if fmt == "reel":
        import reel_page
        vid = None
        if reel:
            vid, why = reel_page.which_reel(kit, reel)
            if vid is None:
                return None, why
        try:
            st = reel_page.state(kit, vid)
        except reel_page.RecordUnreadable as e:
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
    kit = ideas.kit_by_words(a.kit)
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
        with arrange.locked(NOTES.with_name("style-notes.lock")):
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
    if len(notes) > NEWEST:
        print(f"(The newest {NEWEST}; the older ones are kept, and newer words win.)")
    for n in list(reversed(notes))[:NEWEST]:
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
