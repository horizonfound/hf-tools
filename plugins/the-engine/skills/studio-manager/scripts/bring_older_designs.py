#!/usr/bin/env python3
"""Bring carousel designs, sets of stories and templates made on the older pages into today's designers (Nov 30).

Before the Assistant's own designer, a prototype page server kept each shoot's designs at
    <the Assistant folder>/.studio/designs/<shoot folder name>/<id>.json            (carousel designs)
    <the Assistant folder>/.studio/story-designs/<shoot folder name>/<id>.json      (stories; "stories.json" is the
                                                                                     one from before there were sets)
    <the Assistant folder>/.studio/templates/<id>.json, .studio/story-templates/<id>.json
(the photos' numbers in <...>/.studio/cache/photos/<mark of the shoot's name>/photos.json). Our designers read
<kit>/.kit/designs/, <kit>/.kit/story-designs/ and ~/.studio/design-templates/ (design.py), so that work shows
nowhere on today's pages. bring_older.py brought the reels (Nov 18); this brings the designs (Nicole's v32, section 2).

    bring_older_designs.py look  [--from "<the old .studio folder>"] [--shoot "<words>"] [--photos-unchanged]
    bring_older_designs.py bring [--from ...] [--shoot ...] [--photos-unchanged --names-confirmed]

`look` changes NOTHING: it says, shoot by shoot, which post kit it matched, each design and set of stories it found,
what is on it, every photo number with the photo it means in the older record and the number it carries here, under
which name it would land, and whatever it cannot bring, with why. `bring` does it. Default --from: the ".studio"
folder beside Your Content. With --shoot, only that shoot's designs (the templates belong to no shoot and wait).

The older shape (read from the handoffs in reference-private: her server's save code and nine sample records; her
real drive was never seen). A design is {id, name, updated: seconds, state: {slides, bg, blocks, ask?}}. A block is
ours almost key for key (a photo: n, x, y, w, h, ox, oy, zoom, slot; a text box: type, text, font, size, weight,
italic, upper, al, ls, lh, color, x, y, w, h, and on a story look and boxColor), with one difference that matters:
each block carries "z", which decides what lies on top, where ours go by their ORDER in the list. A template is
{id, name, from, updated, template: {slides, bg, frames: [{x, y, w, h, z}], texts: [...]}}; ours is one list of
blocks with empty frames numbered by "slot".

The rules (each has a check in tests/bring_older_designs_check.py):
  * The older records are only ever READ. Nothing there is moved, renamed or changed.
  * Each older design is turned into OUR shape (blocks in the order of their z, ids 1 to N, only the keys the
    designer knows) and must pass the designer's own check (design.validate_state) before anything is written. One
    that cannot be turned faithfully is not brought, and the line says which and why: a key the designer has no
    place for (HARMLESS lists the ones that change nothing), or a number the check would have to bend (a crop past
    what the page keeps).
  * Photo numbers are never copied across. Each older number is turned into a FILE NAME by the older page's own
    numbered list, then into our number by that name (bring_older.Numbers, the reels' own rule). When that list is
    not there, name order is not proof: the same two steps as the reels (`look --photos-unchanged` to read the
    names back, `bring --photos-unchanged --names-confirmed` on their yes). A number the older list does not have
    stops that design. A photo the older list NAMES that is no longer among the shoot's photos leaves its frame
    empty, said in a "Not brought:" line, exactly as the designer itself does when a photo leaves a shoot
    (EMPTY_FRAME_WHEN_GONE; theirs to turn round).
  * Added BESIDE whatever is there: every brought design is a new file under a new id of ours, under its own name
    (a name that is taken gets " (older)" after it). No design, set, template or saved slide of ours is changed. A
    shoot that has designs of theirs opens on the same one as before; a shoot with none (or only the example the
    Assistant made by itself) opens on the newest one brought (THEIRS_STAY_OPEN). A design file of ours that is
    there and can't be read stops that shoot: it is never taken for "no design".
  * Under the designer's own lock (design.design_lock; the templates' own lock for a template).
  * Saved slides and stories in the Carousel and Stories folders, and kit.json, are never touched. A brought design
    is editable and "not saved yet": nothing here guesses which saved set it made.
  * Safe to run twice: each record brought says where it came from ("brought_from": the older file's NAME and its
    id there, never a path), and <kit>/.kit/brought-older-designs.json notes the id each one was given BEFORE the
    first file is written, so a run cut off part way is finished by the next under the same ids.
    (Templates: ~/.studio/brought-older-templates.json.)
  * "Already brought" is never decided by the older file's NAME alone: the mark and the note also keep a hash of
    what the older record held ("sha": its name and layout, not its time). The same file name holding something
    else (changed on the older pages since, or another older folder's) comes over as one more (CHANGED_COMES_AGAIN).
  * A list that is there and can't be read is never "no list": OUR numbered list cut short stops the whole shoot
    (nothing is numbered again); HER list cut short stops the designs with photos, and name order is not offered.
  * One odd older design (a hole in its blocks, a shape nobody foresaw) is that design's own "can't be brought".
  * Nothing our own reader would refuse is written (_reads_here, before the file exists); a record with no usable
    name lands under a name the designer keeps.
  * `look` writes nothing at all: not the Studio File, not a content folder's name (see the top of the imports).
  * --names-confirmed is a yes to ONE shoot's photo names: with more than one shoot leaning on it, bring stops.

Exit 0: done, or nothing to do. 1: something could not be brought. 2: stop (no older folder, no such shoot).

Python 3.9, standard library only. Nothing here is Mac-only.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import unicodedata
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer  # noqa: E402
this_computer.utf8_output()
import studio_file        # noqa: E402
import posts              # noqa: E402
if __name__ == "__main__" and sys.argv[1:2] == ["look"]:
    # `look` changes NOTHING, the Studio File included. Reading the Studio File can bring an older one up to date
    # (studio_file.load: the folder naming) and finding the Assistant folder can rename a content folder still
    # called by an earlier name (posts.home). Both are right for a command that does something; neither may happen
    # in a look. So, in this process only, the two writers do nothing (what is read is still read the new way).
    studio_file.save = lambda sf: None
    posts.rename_exact = lambda h, old, new: None
import arrange            # noqa: E402
import bring_older as BO  # noqa: E402  (the reels' own: the older folder, the photo numbers, plain reading)
import design             # noqa: E402
import kit as kit_mod     # noqa: E402

CAROUSEL, STORIES = design.CAROUSEL, design.STORIES
KINDS = (CAROUSEL, STORIES)
OLD_DESIGNS = {CAROUSEL: "designs", STORIES: "story-designs"}       # <old>/<this>/<shoot folder name>/<id>.json
OLD_TEMPLATES = {CAROUSEL: "templates", STORIES: "story-templates"}  # <old>/<this>/<id>.json
JOURNAL = "brought-older-designs.json"          # <kit>/.kit/: the id each older design was given, and whether it is here
TPL_JOURNAL = "brought-older-templates.json"    # ~/.studio/: the same for templates
MARK = BO.MARK                                  # "brought_from" in our records: {"file", "id", "when"}; never a path
MADE_BY = "brought"                             # a design's "made_by" (never "assistant": it is theirs, and counts as theirs)
TAKEN_WORD = BO.TAKEN_WORD                      # a name that is taken: "<name> (older)", then "(older 2)"...
EMPTY_FRAME_WHEN_GONE = True                    # a photo the older list names that has left the shoot: the frame comes over
#                                                 empty (as the designer does itself). False: that design is not brought.
THEIRS_STAY_OPEN = True                         # a shoot with designs of theirs opens on the same one after a bring
HARMLESS = {"z", "role", "id"}                  # block keys of hers ours has no place for that change nothing drawn: z is
#                                                 kept as the order, role marked the editing-queue list while it was filled
TEST_STOP = "ASSISTANT_TEST_BRING_DESIGNS_STOP"  # tests only: stop dead at a named point, as a run cut off would
OLDER_FILE = 200                                # letters of an older file's name that are kept in a note
NO_NAME = {CAROUSEL: "Older carousel design", STORIES: "Older set of stories"}    # an older record with no usable name
#                                                 and a file name that is not one either (a draft line of ours)
ONE_YES_ONE_SHOOT = True                        # --names-confirmed is a yes to ONE shoot's photo names: with more than
#                                                 one shoot leaning on name order, bring stops and asks for --shoot
CHANGED_COMES_AGAIN = True                      # an older record brought before that is not the same now (changed on the
#                                                 older pages since, or another older folder's under the same file name)
#                                                 comes over as one more, beside the one brought. False: it is said, and left.

WORD = {CAROUSEL: "Carousel design", STORIES: "Set of stories"}
ONE = {CAROUSEL: ("slide", "slides"), STORIES: ("story", "stories")}
SAVE = {CAROUSEL: "Save slides", STORIES: "Save stories"}
FOLDER = {CAROUSEL: "Carousel", STORIES: "Stories"}

ASK_UNCHANGED = ("The older page's own list of this shoot's photos isn't there, so the photo numbers can't be checked "
                 "against it. Ask: \"After you first opened this shoot on the older pages, did you ever add photos to it "
                 "or take any out?\" Only if they say no, never: run `look` again with --photos-unchanged, which lists "
                 "each design's photos by file name for you to read back. If they did, or aren't sure, the designs with "
                 "photos stay where they are.")
NAME_ORDER_NOT_PROOF = ("its photos are matched by name order only, which is not proof (it is wrong if a photo was ever "
                        "added on the older pages). Read the photo names `look --photos-unchanged` lists for it back to "
                        "them, and only on their yes that those are its photos run bring with --photos-unchanged "
                        "--names-confirmed")
RECORD_TROUBLE = ("one of {what} here is there but can't be read right now (the drive, or a file cut short). It is "
                  "never taken for nothing and never written over, so none was brought")
SHEET_TROUBLE = ("this shoot's own numbered list of photos here is there but can't be read right now (the drive, or a "
                 "file cut short). It is never taken for \"no numbers yet\" and never written over (numbering the photos "
                 "again could give them other numbers), so nothing was brought for this shoot")
HER_LIST_TROUBLE = "the older page's list of this shoot's photos is there but can't be read as a list of photos"
NOT_A_DESIGN = "the older record is not laid out as a design"
WHY = {     # design.validate_state's short reasons, in plain words
    "shape": "the older record is not laid out as a design",
    "slides": "it has {n} {many}, and a {word} here holds {lo} to {hi}",
    "bg": "its background color can't be read",
    "many": "it holds more photos and text boxes than a design here can ({most})",
    "block": "something on it is neither a photo frame nor a text box",
    "id": "it holds more photos and text boxes than a design here can",
    "photo": "a photo number on it can't be read",
    "frame": "a photo or a text box sits off the {many}, or is smaller or larger than this page keeps",
    "crop": "a photo's place inside its frame can't be read",
    "border": "a frame's border can't be read",
    "slot": "a frame's number can't be read",
    "text": "a text box's words can't be read",
    "long": "a text box holds more words than this page keeps",
    "font": "a text box's font has a name this page can't use",
    "style": "a text box's size, color or style is outside what this page keeps",
}
PHOTO_KEYS = ("n", "x", "y", "w", "h", "ox", "oy", "zoom", "border", "slot")
TEXT_KEYS = ("text", "font", "size", "weight", "italic", "upper", "al", "ls", "lh", "color", "x", "y", "w", "h")
STORY_TEXT_KEYS = ("look", "boxColor")
NEAR = 0.006                                    # the designer rounds to two places; more than that is a bent number


def say(msg=""):
    kit_mod.say(msg)


nfc = BO.nfc
read_json = BO.read_json


def _stop_here(point):
    if os.environ.get(TEST_STOP) == point:
        os._exit(9)


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _when(secs):
    """Her "updated" (seconds) as the designer writes a time, or None when it is not a sane time."""
    try:
        if type(secs) in (int, float) and 946684800 < secs < time.time() + 86400:
            return datetime.fromtimestamp(secs).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        pass
    return None


def _file_note(p):
    """An older file's NAME (never where it is), as it is kept in a note."""
    return nfc(Path(p).name)[:OLDER_FILE]


# ---------- the older folder ----------

def _json_files(folder):
    """The records in one older folder: plain files named <something>.json; never a hidden one, a link, or the
    version-before the older pages kept beside each (<id>.prev.json). In name order."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    out = []
    for f in names:
        low = f.lower()
        if f.startswith(".") or not low.endswith(".json") or low.endswith(".prev.json"):
            continue
        p = Path(folder) / f
        if p.is_file() and not p.is_symlink():
            out.append(p)
    return out


def old_shoots(old):
    """{shoot folder name as the older folder is called: {"carousel": [files], "stories": [files]}}."""
    out = {}
    for kind in KINDS:
        d = old / OLD_DESIGNS[kind]
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for name in names:
            p = d / name
            if name.startswith(".") or p.is_symlink() or not p.is_dir():
                continue
            files = _json_files(p)
            if files:
                out.setdefault(name, {CAROUSEL: [], STORIES: []})[kind] = files
    return out


def old_templates(old):
    return {kind: _json_files(old / OLD_TEMPLATES[kind]) for kind in KINDS}


# ---------- one older layout, turned into ours and checked ----------

def _z_order(blocks):
    """Her blocks in the order they are stacked: by "z" (her page draws them so), the ones without one last, each
    group in the order it was kept."""
    def key(item):
        i, b = item
        z = b.get("z") if isinstance(b, dict) else None      # a hole in her list (null) is weighed by _to_blocks
        return (0, z, i) if type(z) in (int, float) and z == z else (1, 0, i)
    return [b for _i, b in sorted(enumerate(blocks), key=key)]


def _extra(b, known):
    """The keys of hers this block carries that ours has no place for and that might change what is drawn (anything
    that holds a value; an empty or switched-off one changes nothing)."""
    return sorted(k for k, v in b.items() if isinstance(k, str) and k not in known and k not in HARMLESS and k != "type"
                  and v not in (None, False, "", 0))


def _same(ours, hers):
    """Did the designer's check keep this value as it was (rounding aside)?"""
    if isinstance(ours, bool) or isinstance(hers, bool):
        return ours is hers
    if isinstance(ours, (int, float)) and isinstance(hers, (int, float)):
        return abs(ours - hers) <= NEAR
    if isinstance(ours, str) and isinstance(hers, str):
        return ours == hers.replace("\r\n", "\n").replace("\r", "\n") or ours == hers.lower()
    if isinstance(ours, dict) and isinstance(hers, dict):
        return all(_same(v, hers.get(k)) for k, v in ours.items())
    return ours == hers


def _to_blocks(blocks, kind, turn):
    """Her blocks (already in stacking order) as ours would be sent to the designer's check. `turn(n)` gives our
    number for her photo number (None: the frame is left empty). Returns (blocks, None) or (None, plain words)."""
    out = []
    text_keys = TEXT_KEYS + (STORY_TEXT_KEYS if kind == STORIES else ())
    for b in blocks:
        if not isinstance(b, dict):
            return None, WHY["block"]
        t = b.get("type")
        if t == "text":
            odd = _extra(b, text_keys)
            one = {"id": len(out) + 1, "type": "text"}
            for k in text_keys:
                if k in b:
                    one[k] = b[k]
        elif t is None or t == "photo":
            odd = _extra(b, PHOTO_KEYS)
            one = {"id": len(out) + 1}
            for k in PHOTO_KEYS:
                if k in b:
                    one[k] = b[k]
            n = b.get("n")
            if n is not None:
                one["n"] = turn(n)
                if one["n"] is None:
                    one.update(ox=0.5, oy=0.5, zoom=1)      # as the designer leaves a frame whose photo has gone
            else:
                one["n"] = None
        else:
            return None, WHY["block"]
        if odd:
            return None, ("it holds something this page has no place for (" + ", ".join(f"\"{k}\"" for k in odd)
                          + "), so it would not look the same here")
        out.append(one)
    return out, None


def _checked(cand, kind, on_sheet, template=False):
    """The designer's own check, then ours that it bent nothing. (clean, None) or (None, plain words)."""
    clean, why = design.validate_state(cand, on_sheet, template=template, kind=kind)
    k = design.K(kind)
    one, many = ONE[kind]
    if clean is None:
        words = WHY.get(why, WHY["shape"]).format(n=cand.get("slides"), many=many, word=k["word"] if kind == CAROUSEL else "set of stories",
                                                  lo=k["slides"][0], hi=k["slides"][1], most=design.MAX_BLOCKS)
        return None, words
    for ours, hers in zip(clean["blocks"], cand["blocks"]):
        for key, v in ours.items():
            if key in hers and not _same(v, hers[key]):
                what = "a photo's place or zoom inside its frame" if key in ("ox", "oy", "zoom") else "something on it"
                return None, f"{what} is outside what this page keeps, so it would not look the same here"
    return clean, None


def _sha(hers, body):
    """A mark of what an older record HOLDS (its name and its layout; not its time, which the older page moved on
    every open): two records under one file name are the same one only when this is the same. None when the
    record is not one."""
    if not isinstance(hers, dict):
        return None
    try:
        return hashlib.sha1(json.dumps({"name": hers.get("name"), body: hers.get(body)}, sort_keys=True,
                                       ensure_ascii=True).encode("utf-8")).hexdigest()
    except (TypeError, ValueError, RecursionError):
        return None


def _reads_here(d, kind, template=False):
    """Would OUR reader (design.load_design, design._load_template) take this record exactly as it is? Asked before
    anything is written: a file of ours that our own page can't open is never left on the drive."""
    body = d.get("template" if template else "state")
    clean, _why = design.validate_state(body, template=template, kind=kind)
    return (clean is not None and clean == body and isinstance(d.get("name"), str) and design.clean_name(d["name"]) == d["name"]
            and isinstance(d.get("id"), str) and bool(design.ID.fullmatch(d["id"]))
            and (template or (type(d.get("rev")) is int and d["rev"] >= 0)))


class Gone(Exception):
    """A design that can't come, in plain words."""


def plan_design(path, kind, numbers, doing, confirmed):
    """One older design as our record would hold it. Reads only. {"ok", "why", "file", "her_id", "name", "state",
    "ask", "left": [plain lines], "rows": {her number: (file name, our number or None)}, "facts", "updated", "empty"}."""
    one, many = ONE[kind]
    p = {"ok": False, "why": "", "kind": kind, "file": _file_note(path), "her_id": nfc(Path(path).stem)[:OLDER_FILE],
         "name": "", "state": None, "ask": "", "left": [], "rows": {}, "facts": [], "updated": None, "empty": 0, "here": None,
         "sha": None}
    p["shown"] = p["her_id"]
    try:
        return _plan_design(p, path, kind, numbers, doing, confirmed)
    except Exception:  # noqa: BLE001  (one older design in a shape nobody foresaw: that ONE is not brought, by name)
        p.update(ok=False, why=NOT_A_DESIGN, state=None)
        return p


def _plan_design(p, path, kind, numbers, doing, confirmed):
    one, many = ONE[kind]
    hers = read_json(path)
    p["sha"] = _sha(hers, "state")
    if isinstance(hers, dict) and isinstance(hers.get("name"), str):
        p["name"] = design.clean_name(hers["name"]) or ""
    shown = p["name"] or p["her_id"]
    p["shown"] = shown
    if not isinstance(hers, dict) or not isinstance(hers.get("state"), dict) or not isinstance(hers["state"].get("blocks"), list):
        p["why"] = "the older record can't be read"
        return p
    s = hers["state"]
    p["updated"] = hers.get("updated") if _when(hers.get("updated")) else None
    if not s["blocks"]:
        p["why"] = "there is nothing on it (no photo and no words)"
        return p
    odd = sorted(k for k, v in s.items() if isinstance(k, str) and k not in ("slides", "bg", "blocks", "ask") and v not in (None, False, "", 0, [], {}))
    if odd:
        p["why"] = ("it holds something this page has no place for (" + ", ".join(f"\"{k}\"" for k in odd)
                    + "), so it would not look the same here")
        return p

    def turn(n):
        if type(n) is not int:
            raise Gone(f"\"{n}\" is not a photo number")
        if not numbers.old_name:
            raise Gone(numbers.why_not or "the photo numbers can't be checked")
        name = numbers.old_name.get(n)
        if name is None:
            raise Gone(f"photo {n}: the older list has no photo with that number (it has {len(numbers.old_name)}), so "
                       "nothing shows which photo it meant")
        ours = numbers.ours.get(name)
        if ours is None:
            if not EMPTY_FRAME_WHEN_GONE:
                raise Gone(f"photo {n} (\"{name}\") is not among this shoot's photos now")
            p["empty"] += 1
            if n not in p["rows"]:
                p["left"].append(f"the photo in one frame (photo {n} there, \"{name}\"): it is not among this shoot's "
                                 "photos now, so that frame comes over empty")
        p["rows"][n] = (name, ours)
        return ours

    try:
        blocks, why = _to_blocks(_z_order(s["blocks"]), kind, turn)
    except Gone as e:
        p["why"] = str(e)
        return p
    if blocks is None:
        p["why"] = why
        return p
    # Name order is not proof: without their own yes to the photo names, nothing that leans on a number comes.
    if numbers.by_name_order and doing and not confirmed and p["rows"]:
        p["why"] = NAME_ORDER_NOT_PROOF
        return p
    clean, why = _checked({"slides": s.get("slides"), "bg": s.get("bg"), "blocks": blocks}, kind, set(numbers.ours.values()))
    if clean is None:
        p["why"] = why
        return p
    if isinstance(s.get("ask"), str) and s["ask"].strip():
        ask = design.clean_ask(s["ask"])
        if ask:
            p["ask"] = ask
        else:
            p["left"].append("the note for the Assistant: it is longer than this page keeps")
    photos = sum(1 for b in clean["blocks"] if b.get("type") != "text" and b.get("n") is not None)
    holes = sum(1 for b in clean["blocks"] if b.get("type") != "text" and b.get("n") is None)
    texts = sum(1 for b in clean["blocks"] if b.get("type") == "text")
    p["facts"] = [_plural(clean["slides"], one, many)]
    if photos:
        p["facts"].append(_plural(photos, "photo", "photos"))
    if holes:
        p["facts"].append(_plural(holes, "empty frame", "empty frames"))
    if texts:
        p["facts"].append(_plural(texts, "text box", "text boxes"))
    p.update(ok=True, state=clean)
    return p


def plan_template(path, kind):
    """One older template as ours would hold it. Reads only."""
    one, many = ONE[kind]
    p = {"ok": False, "why": "", "kind": kind, "file": _file_note(path), "her_id": nfc(Path(path).stem)[:OLDER_FILE], "name": "",
         "template": None, "from": "", "left": [], "facts": [], "updated": None, "here": None, "sha": None}
    p["shown"] = p["her_id"]
    try:
        return _plan_template(p, path, kind)
    except Exception:  # noqa: BLE001
        p.update(ok=False, why="the older record is not laid out as a template", template=None)
        return p


def _plan_template(p, path, kind):
    one, many = ONE[kind]
    hers = read_json(path)
    p["sha"] = _sha(hers, "template")
    if isinstance(hers, dict) and isinstance(hers.get("name"), str):
        p["name"] = design.clean_name(hers["name"]) or ""
    p["shown"] = p["name"] or p["her_id"]
    t = hers.get("template") if isinstance(hers, dict) else None
    if not isinstance(t, dict) or not isinstance(t.get("frames"), list) or not isinstance(t.get("texts", []), list):
        p["why"] = "the older record can't be read"
        return p
    p["updated"] = hers.get("updated") if _when(hers.get("updated")) else None
    p["from"] = design.clean_name(hers.get("from")) or ""
    odd = sorted(k for k, v in t.items() if isinstance(k, str) and k not in ("slides", "bg", "frames", "texts") and v not in (None, False, "", 0, [], {}))
    if odd:
        p["why"] = ("it holds something this page has no place for (" + ", ".join(f"\"{k}\"" for k in odd) + "), so it "
                    "would not work the same here")
        return p
    # her page's own way (fromTemplate): the frames in their order are slots 1, 2, 3; a frame or a text box with no z
    # takes the next one counting from 1; then everything is stacked by z
    hers_blocks, z = [], 1
    for i, f in enumerate(t["frames"], 1):
        if not isinstance(f, dict):
            p["why"] = WHY["block"]
            return p
        b = {k: f[k] for k in ("x", "y", "w", "h") if k in f}
        b.update({k: v for k, v in f.items() if k not in b and k != "z"})      # anything else of hers is weighed below
        b.update(n=None, slot=i, ox=0.5, oy=0.5, zoom=1)
        b["z"] = f["z"] if type(f.get("z")) in (int, float) else z
        z += 0 if type(f.get("z")) in (int, float) else 1
        hers_blocks.append(b)
    for x in t.get("texts", []):
        if not isinstance(x, dict):
            p["why"] = WHY["block"]
            return p
        b = dict(x, type="text")
        if type(b.get("z")) not in (int, float):
            b["z"], z = z, z + 1
        hers_blocks.append(b)
    if not hers_blocks:
        p["why"] = "there is nothing on it (no frame and no words)"
        return p
    blocks, why = _to_blocks(_z_order(hers_blocks), kind, lambda n: None)
    if blocks is None:
        p["why"] = why
        return p
    clean, why = _checked({"slides": t.get("slides"), "bg": t.get("bg"), "blocks": blocks}, kind, None, template=True)
    if clean is None:
        p["why"] = why
        return p
    frames = sum(1 for b in clean["blocks"] if b.get("type") != "text")
    texts = sum(1 for b in clean["blocks"] if b.get("type") == "text")
    p["facts"] = [_plural(clean["slides"], one, many), _plural(frames, "empty frame", "empty frames")]
    if texts:
        p["facts"].append(_plural(texts, "text box", "text boxes"))
    p.update(ok=True, template=clean)
    return p


# ---------- what is here already, and where each one lands ----------

def free_name(name, taken):
    """`name`, or with " (older)" after it when something here already has it. Never longer than a name may be."""
    taken = {kit_mod._fold(x) for x in taken}
    name = design.clean_name(str(name or "")[:design.NAME_MAX]) or ""
    if not name:
        return ""
    if kit_mod._fold(name) not in taken:
        return name
    for k in range(1, 200):
        tail = f" ({TAKEN_WORD})" if k == 1 else f" ({TAKEN_WORD} {k})"
        one = design.clean_name(name[:design.NAME_MAX - len(tail)].rstrip() + tail)
        if one and kit_mod._fold(one) not in taken:
            return one
    return ""


def _journal(path):
    j = read_json(path)
    if not (isinstance(j, dict) and isinstance(j.get("items"), dict)):
        return {"v": 1, "items": {}}
    j["items"] = {k: v for k, v in j["items"].items() if isinstance(k, str) and isinstance(v, dict)
                  and isinstance(v.get("id"), str) and design.ID.fullmatch(v["id"])}
    return j


def _ours_here(folder):
    """(the ids of the record files in one of OUR folders, exactly as the drive lists them, every name there)."""
    names = kit_mod._listing(folder)
    return {f[:-5] for f in names if f.endswith(".json") and design.ID.fullmatch(f[:-5])}, names


def _new_id(prefix, names, given):
    """An id of ours that no file in the folder starts with (a design's version-before and small picture carry its
    id too) and that this run has not given out."""
    while True:
        i = design.new_id(prefix)
        if i not in given and not any(f.startswith(i) for f in names):
            return i


def place(plans, folder, load, journal, key_of, here_names, most, what, prefix):
    """Decide, for every checked plan of one kind, whether it is here already, and if not under which id and name
    it lands. Reads only (the journal is changed in memory; the caller writes it, and only when bringing).
    Returns (trouble: one of ours can't be read, changed: a note turned out to be behind, the records of ours read)."""
    ids, names = _ours_here(folder)
    loaded, marks, readable = [], {}, set()
    trouble = False
    for i in sorted(ids):
        d = load(i)
        if d is None:
            trouble = True
            continue
        loaded.append(d)
        readable.add(i)
        m = d.get(MARK)
        if BO._is_ours(m):      # {older file name: [(the mark of what it held, our id)]}; a mark with none is from before
            marks.setdefault(m["file"], []).append((m["sha"] if isinstance(m.get("sha"), str) else None, i))
    changed = False
    taken = [d["name"] for d in loaded] + list(here_names)
    given = set()
    count = len(ids)
    for p in plans:
        p["here"], p["as"], p["as_id"], p["again"] = None, "", "", False
        # "Already brought" is never decided by the older FILE NAME alone (every shoot's first stories are
        # "stories.json", in every older folder): the record must also HOLD what the one brought held.
        sha, base = p.get("sha"), key_of(p)
        mine = marks.get(p["file"], [])
        same = [i for s, i in mine if s is None or (sha and s == sha)]
        key, note = base, journal["items"].get(base)
        if note and sha and isinstance(note.get("sha"), str) and note["sha"] != sha:
            key = f"{base}#{sha[:12]}"          # the same file name, holding something else: its own line in the note
            note = journal["items"].get(key)
        p["key"] = key
        if same:
            p["here"] = same[0]
        elif note and note["id"] in readable:
            p["here"] = note["id"]              # written by a run that was cut off, or its mark was lost: here all the same
        p["again"] = not p["here"] and (bool(mine) or key != base)
        if p["here"]:
            if note is None or note.get("state") != "brought":
                journal["items"][key] = dict(note or {}, id=p["here"], state="brought",
                                             when=(note or {}).get("when") or design.now_iso())
                if sha:
                    journal["items"][key].setdefault("sha", sha)
                changed = True
            continue
        if not p["ok"]:
            continue
        if p["again"] and not CHANGED_COMES_AGAIN:
            p.update(ok=False, why="an older record by this file name was brought before, and this one is not the same "
                                   "(changed on the older pages since, or from another older folder)")
            continue
        if trouble:
            p.update(ok=False, why=RECORD_TROUBLE.format(what=what))
            continue
        if count >= most:
            p.update(ok=False, why=f"there are already {most} here, which is as many as fit")
            continue
        # the name it lands under is always one the designer keeps (clean_name): her own, else the older file's own
        # name when that is a name, else a plain one
        p["as"] = free_name(p["name"] or design.clean_name(str(p.get("fallback") or "")[:design.NAME_MAX])
                            or NO_NAME[p["kind"]], taken)
        if not p["as"]:
            p.update(ok=False, why="no free name could be found for it here")
            continue
        p["as_id"] = note["id"] if note and note["id"] not in given and not any(f.startswith(note["id"]) for f in names) \
            else _new_id(prefix, names, given)
        given.add(p["as_id"])
        taken.append(p["as"])
        count += 1
    return trouble, changed, loaded


# ---------- one shoot ----------

def _her_list_cut_short(old, shoot):
    """Is the older page's own list of this shoot's photos THERE (in its folder's exact listing) and yet not
    readable under any spelling of the shoot's name? (bring_older.Numbers reads a list it can't parse as no list.)"""
    there = False
    for form in dict.fromkeys((shoot, nfc(shoot), unicodedata.normalize("NFD", shoot))):
        folder = old.joinpath(*BO.OLD_LISTS, hashlib.sha1(form.encode("utf-8")).hexdigest()[:12])
        if "photos.json" in kit_mod._listing(folder):
            if read_json(folder / "photos.json") is not None:
                return False
            there = True
    return there


def _our_list_cut_short(kit):
    """Is this kit's numbered list (.kit/sheet.json) in the folder's listing and yet not a list we can read?"""
    if "sheet.json" not in kit_mod._listing(kit / ".kit"):
        return False
    d = read_json(kit / ".kit" / "sheet.json")
    if not isinstance(d, dict) or not isinstance(d.get("photos"), list):
        return True
    return bool(d["photos"]) and not arrange.sheet_rows(kit)


class Shoot:
    def __init__(self, old, name, files, a, doing=False):
        self.old, self.name, self.files, self.a, self.doing = old, name, files, a, doing
        self.kit = arrange.kit_by_name(name)
        self.short = BO.reel_page.short_name(name)
        self.problems = self.todo = self.brought = 0
        self.plans = {CAROUSEL: [], STORIES: []}
        self.journal_changed = False

    def plan(self):
        """Read everything; write nothing."""
        kit = self.kit
        every = [f for kind in KINDS for f in self.files[kind]]
        try:
            oldest = min(every, key=lambda f: f.stat().st_mtime)     # name order must hold for the EARLIEST design saved
        except (OSError, ValueError):
            oldest = every[0] if every else None
        n = self.numbers = BO.Numbers(self.old, self.name, kit, oldest, self.a.photos_unchanged)
        if _her_list_cut_short(self.old, self.name):
            # HER list is there and can't be read: that is not "there is no list", and name order is not offered
            n.old_name, n.how, n.why_not, n.ask, n.by_name_order = {}, "", HER_LIST_TROUBLE, False, False
        n.why_not = n.why_not.replace("the older reel was", "its oldest design here was")
        n.how = n.how.replace("each reel's photo names", "each design's photo names")
        self.rec_kit = n.rec_kit
        # OUR numbered list, there and not readable: never "no numbers yet" (numbering again from 1 would change what
        # every pick and design of this shoot means). The whole shoot waits.
        self.sheet_trouble = _our_list_cut_short(kit)
        self.journal = _journal(kit / ".kit" / JOURNAL)
        self.deep = None
        self.trouble = {}
        self.journal_changed = False
        for kind in KINDS:
            plans = [plan_design(f, kind, n, self.doing, getattr(self.a, "names_confirmed", False)) for f in self.files[kind]]
            # her newest first, as her page listed them (the order only matters for which one opens, and for " (older 2)")
            plans.sort(key=lambda p: (-(p["updated"] or 0), p["file"]))
            for p in plans:
                p["fallback"] = p["her_id"]
            self.deep = self.deep or design.too_deep(kit, kind)
            trouble, changed, loaded = place(plans, design.designs_dir(kit, kind), lambda i, kind=kind: design.load_design(kit, i, kind),
                                             self.journal, lambda p: f"{p['kind']}/{p['file']}", [], design.DESIGNS_MAX,
                                             "this shoot's own " + ("carousel designs" if kind == CAROUSEL else "sets of stories"), "d")
            self.trouble[kind] = trouble
            self.journal_changed = self.journal_changed or changed
            saved = design._designs_with_sets(kit, kind) if loaded else set()
            theirs = [d for d in loaded if not design.untouched(kit, d, kind, saved)]
            for p in plans:
                p["beside"] = len(theirs)
                if self.deep and p["ok"] and not p["here"]:
                    p.update(ok=False, why=self.deep)
                if self.sheet_trouble and p["ok"] and not p["here"]:
                    p.update(ok=False, why=SHEET_TROUBLE)
            self.plans[kind] = plans
            self._times(kind, loaded, theirs)

    def _times(self, kind, loaded, theirs):
        """The time each brought design sorts by (the designer opens the newest). With designs of theirs here: under
        every design here, so the page opens what it opened before. With none: the newest of hers first, above the
        example the Assistant made by itself."""
        todo = [p for p in self.plans[kind] if p["ok"] and not p["here"]]
        now = time.time()
        if theirs and THEIRS_STAY_OPEN:
            top = min(float(d.get("t") or 0) for d in loaded) - 1.0
        else:
            top = now
        for k, p in enumerate(todo):
            p["t"] = round(top - k * 0.001, 3)
            p["opens"] = k == 0 and not (theirs and THEIRS_STAY_OPEN)

    def tell(self, doing):
        say(f"\n{self.short}  (the older records are named \"{self.name}\")")
        if self.kit is None:
            say("  No post kit by that name is in Your Content, so there is nowhere to bring this one. Nothing was changed.")
            self.problems += 1
            return
        say(f"  Post kit: \"{self.kit.name}\".")
        n = self.numbers
        uses = any(p["rows"] or (not p["ok"] and not p["here"]) for kind in KINDS for p in self.plans[kind])
        if self.sheet_trouble:
            pass                                    # each line below says why; nothing is said about numbering
        elif n.how:
            say(f"  How the photo numbers were checked: {n.how}."
                + (" Some photos in this shoot's Photos folder have no number here yet; bringing numbers them first "
                   "(shown below as they will be)." if n.some_new else
                   " This shoot's photos have no numbers here yet; bringing gives them their numbers first (shown "
                   "below as they will be)." if n.predicted else ""))
        elif uses:
            say(f"  The photo numbers can't be checked: {n.why_not}.")
            if n.ask:
                say("  " + ASK_UNCHANGED)
        for kind in KINDS:
            one, many = ONE[kind]
            for p in self.plans[kind]:
                head = f"  {WORD[kind]} \"{p['shown']}\": "
                if p["here"]:
                    say(head + "already brought. Nothing to do.")
                    continue
                if not p["ok"]:
                    say(head + f"can't be brought: {p['why']}.")
                    self.problems += 1
                    continue
                self.todo += 1
                where = "added to this shoot's " + ("carousel designs" if kind == CAROUSEL else "sets of stories")
                if p["as"] != p["name"]:
                    where += (f", called \"{p['as']}\" because \"{p['name']}\" is taken" if p["name"] else
                              f", called \"{p['as']}\" (the older record had no name)")
                if p["beside"]:
                    where += (f", beside the {p['beside']} already here, which stay{'s' if p['beside'] == 1 else ''} as "
                              f"{'it is' if p['beside'] == 1 else 'they are'}; the page opens on the same one as before, "
                              f"and this one is under {'My designs' if kind == CAROUSEL else 'My story sets'}")
                elif p.get("opens"):
                    where += "; the page opens on this one"
                if p.get("again"):
                    where += ("; an older record by this file name was brought before and this one is not the same "
                              "(changed on the older pages since, or from another older folder), so it comes over as "
                              "one more, beside the one brought before")
                say(head + ("can be brought: " if not doing else "") + where + ". " + ", ".join(p["facts"]) + ". "
                    f"Not saved yet here: it can be changed, and {SAVE[kind]} makes a new set (nothing already in the "
                    f"{FOLDER[kind]} folder is touched).")
                for num, (name, ours) in sorted(p["rows"].items()):
                    say(f"      photo {num} there is \"{name}\", " + (f"number {ours} here" if ours is not None else "not in this shoot now"))
                for line in p["left"]:
                    say("      Not brought: " + line + ".")

    # ----- bring -----

    def bring(self):
        kit = self.kit
        want = any(p["ok"] and not p["here"] for kind in KINDS for p in self.plans[kind])
        if want and self.numbers.predicted:
            with contextlib.redirect_stdout(io.StringIO()):      # kit.py's own lines name a file; not for this reader
                made = kit_mod.sheet(kit, quick=True)
            if made != 0 or not arrange.sheet_rows(kit):
                say(f"\n{self.short}: I couldn't number this shoot's photos, so nothing was brought for it.")
                self.problems += 1
                return
            self.plan()
            if self.numbers.predicted:
                say(f"\n{self.short}: some of this shoot's photos still have no number here, so nothing was brought for it. Run it again.")
                self.problems += 1
                return
        try:
            with arrange.locked(design.design_lock(kit)):
                self.plan()                                 # again, with the designer's lock held: what is written is what is true now
                self.tell(True)
                todo = [p for kind in KINDS for p in self.plans[kind] if p["ok"] and not p["here"]]
                if not todo:
                    if self.journal_changed:                # a run that was cut off after its last file: only the note is behind
                        arrange.write_whole(kit / ".kit" / JOURNAL, self.journal)
                    return
                rows, stamp = arrange.sheet_rows(kit), arrange.sheet_stamp(kit)
                if not rows or not stamp:
                    say("  This shoot's numbered list of photos can't be read right now, so nothing was brought for it.")
                    self.problems += len(todo)
                    return
                kit_mod.hidden(kit)
                for p in todo:                              # the note first: which id each one gets (names and ids only)
                    self.journal["items"][p["key"]] = {"id": p["as_id"], "name": p["as"], "kind": p["kind"], "sha": p["sha"],
                                                       "state": "planned", "when": design.now_iso()}
                arrange.write_whole(kit / ".kit" / JOURNAL, self.journal)
                _stop_here("after-journal")
                for k, p in enumerate(todo):
                    if self._write(p, rows, stamp):
                        self.journal["items"][p["key"]]["state"] = "brought"
                        self.brought += 1
                    else:
                        self.problems += 1
                    if k == 0:
                        _stop_here("after-first")
                _stop_here("after-designs")
                arrange.write_whole(kit / ".kit" / JOURNAL, self.journal)
        except arrange.Busy:
            say(f"\n{self.short}: something else is saving this shoot's designs right now, so none was brought. Try again in a moment.")
            self.problems += 1

    def _write(self, p, rows, stamp):
        """One brought design, as a NEW file of ours. Never over anything: the id is new, and the folder's exact
        listing is asked once more with the lock held."""
        kit, kind = self.kit, p["kind"]
        path = design.design_path(kit, p["as_id"], kind)
        if any(f.startswith(p["as_id"]) for f in kit_mod._listing(path.parent)):
            say(f"  {WORD[kind]} \"{p['shown']}\" was not brought: its place here was taken meanwhile. Run it again.")
            return False
        clean, _why = design.validate_state(p["state"], {x["n"] for x in rows}, kind=kind)
        if clean is None or clean != p["state"]:
            say(f"  {WORD[kind]} \"{p['shown']}\" was not brought: this shoot's photos changed while I was looking. Run it again.")
            return False
        now = design.now_iso()
        d = {"v": 1, "id": p["as_id"], "name": p["as"], "rev": 0, "stamp": stamp, "names": design._names_for(clean, rows),
             "state": clean, "made": now, "made_by": MADE_BY, "updated": _when(p["updated"]) or now, "t": p["t"],
             MARK: {"file": p["file"], "id": p["her_id"], "when": now, "sha": p["sha"]}}
        if p["ask"]:
            d["ask"] = p["ask"]
        if p["empty"]:
            d["dropped"] = p["empty"]
        if not _reads_here(d, kind):                # before the file exists: our own page must be able to open it
            say(f"  {WORD[kind]} \"{p['shown']}\" was not brought: its name or layout is not one this page keeps, so it "
                "would not open here. Nothing was written for it.")
            return False
        arrange.write_whole(path, d)
        back = design.load_design(kit, p["as_id"], kind)
        if back is None or back["state"] != clean:
            say(f"  {WORD[kind]} \"{p['shown']}\" could not be read back after it was written. Tell Horizon Found; nothing else was changed.")
            return False
        return True


# ---------- the templates ----------

class Templates:
    def __init__(self, old, files, doing):
        self.old, self.files, self.doing = old, files, doing
        self.problems = self.todo = self.brought = 0
        self.plans = {CAROUSEL: [], STORIES: []}
        self.path = design.HOME / TPL_JOURNAL

    def _raw(self, kind):
        folder = design.K(kind)["templates"]

        def load(i):
            if design._load_template(i, kind) is None:
                return None
            return design._read_json(folder / f"{i}.json")
        return folder, load

    def plan(self):
        self.journal = _journal(self.path)
        self.journal_changed = False
        for kind in KINDS:
            plans = [plan_template(f, kind) for f in self.files[kind]]
            plans.sort(key=lambda p: (-(p["updated"] or 0), p["file"]))
            for p in plans:
                p["fallback"] = "My template"
            folder, load = self._raw(kind)
            _trouble, changed, _loaded = place(plans, folder, load, self.journal, lambda p: f"{p['kind']}/{p['file']}", [],
                                               design.TEMPLATES_MAX, "their own templates", "t")
            self.journal_changed = self.journal_changed or changed
            self.plans[kind] = plans

    def tell(self, doing):
        if not any(self.plans[k] for k in KINDS):
            return
        say("\nTemplates  (they belong to no shoot)")
        for kind in KINDS:
            for p in self.plans[kind]:
                head = f"  {'Story template' if kind == STORIES else 'Template'} \"{p['shown']}\": "
                if p["here"]:
                    say(head + "already brought. Nothing to do.")
                    continue
                if not p["ok"]:
                    say(head + f"can't be brought: {p['why']}.")
                    self.problems += 1
                    continue
                self.todo += 1
                where = ("comes over as a template of theirs, under Your templates in "
                         + ("+ Add stories" if kind == STORIES else "+ New design") + ", for any shoot")
                if p["as"] != p["name"]:
                    where += (f", called \"{p['as']}\" because \"{p['name']}\" is taken" if p["name"] else f", called \"{p['as']}\"")
                if p.get("again"):
                    where += ("; an older template by this file name was brought before and this one is not the same, "
                              "so it comes over as one more")
                say(head + ("can be brought: " if not doing else "") + where + ". " + ", ".join(p["facts"]) + ".")
                for line in p["left"]:
                    say("      Not brought: " + line + ".")

    def bring(self):
        for kind in KINDS:
            if not self.files[kind]:
                continue
            try:
                with arrange.locked(design.HOME / design.K(kind)["templates_lock"]):
                    self._bring(kind)
            except arrange.Busy:
                say("\nTemplates: something else is saving a template right now, so none was brought. Try again in a moment.")
                self.problems += 1

    def _bring(self, kind):
        self.plan()                                         # again, with the templates' lock held
        todo = [p for p in self.plans[kind] if p["ok"] and not p["here"]]
        if not todo:
            if self.journal_changed:
                arrange.write_whole(self.path, self.journal)
            return
        folder = design.K(kind)["templates"]
        for p in todo:
            self.journal["items"][p["key"]] = {"id": p["as_id"], "name": p["as"], "kind": kind, "sha": p["sha"],
                                               "state": "planned", "when": design.now_iso()}
        arrange.write_whole(self.path, self.journal)
        _stop_here("after-template-journal")
        for p in todo:
            path = folder / f"{p['as_id']}.json"
            if any(f.startswith(p["as_id"]) for f in kit_mod._listing(folder)):
                self.problems += 1
                continue
            now = design.now_iso()
            t = {"v": 1, "id": p["as_id"], "name": p["as"], "from": p["from"], "made": _when(p["updated"]) or now,
                 "made_by": MADE_BY, "template": p["template"],
                 MARK: {"file": p["file"], "id": p["her_id"], "when": now, "sha": p["sha"]}}
            if not _reads_here(t, kind, template=True):
                say(f"  Template \"{p['shown']}\" was not brought: its name or layout is not one this page keeps, so it "
                    "would not open here. Nothing was written for it.")
                self.problems += 1
                continue
            arrange.write_whole(path, t)
            if design._load_template(p["as_id"], kind) is None:
                say(f"  Template \"{p['shown']}\" could not be read back after it was written. Tell Horizon Found; nothing else was changed.")
                self.problems += 1
                continue
            self.journal["items"][p["key"]]["state"] = "brought"
            self.brought += 1
        arrange.write_whole(self.path, self.journal)


# ---------- the commands ----------

def _lean_on_name_order(old, found, a):
    """The shoots (their folder names) with a design still to bring whose photos would be matched by name order
    only. Reads only."""
    out = []
    for name in sorted(found, key=lambda s: nfc(s).casefold()):
        s = Shoot(old, name, found[name], a, False)
        if s.kit is None:
            continue
        try:
            s.plan()
        except Exception:  # noqa: BLE001  (said, shoot by shoot, by the run itself)
            continue
        if s.numbers.by_name_order and any(p["rows"] and not p["here"] for kind in KINDS for p in s.plans[kind]):
            out.append(name)
    return out


def run(a, doing):
    old, why = BO.old_folder(a.old)
    if old is None:
        say("STOP: " + why.replace("older reels", "older designs").replace("kept their reels", "kept their designs") + " Nothing was changed.")
        return 2
    found = old_shoots(old)
    tfiles = old_templates(old)
    if a.shoot:
        want = [w for w in nfc(a.shoot).casefold().split() if w]
        found = {k: v for k, v in found.items() if all(w in nfc(k).casefold() for w in want)}
        tfiles = {CAROUSEL: [], STORIES: []}                # templates belong to no shoot: they wait for a run without --shoot
        if not found:
            say(f"STOP: no older carousel design or set of stories is kept there for a shoot called \"{a.shoot}\". Nothing was changed.")
            return 2
    if not found and not any(tfiles.values()):
        say("There are no older carousel designs, sets of stories or templates in that folder. Nothing to bring.")
        return 0
    if doing and ONE_YES_ONE_SHOOT and getattr(a, "names_confirmed", False):
        lean = _lean_on_name_order(old, found, a)
        if len(lean) > 1:
            say(f"STOP: --names-confirmed is their yes to ONE shoot's photo names, and {len(lean)} shoots here would lean on "
                "it (" + ", ".join(f"\"{x}\"" for x in lean) + "). For each one: read its names back from `look --shoot "
                "\"<its name>\" --photos-unchanged`, and bring it by itself with --shoot on their yes to those names. "
                "Nothing was changed.")
            return 2
    say(("Bringing the older carousel designs and sets of stories into their post kits." if doing else
         "Looking only: nothing is changed. This is what bringing the older carousel designs and sets of stories over would do.")
        + f" The older records, in \"{old.name}\" in \"{old.parent.name}\", are only read.")
    problems = todo = brought = 0
    for name in sorted(found, key=lambda s: nfc(s).casefold()):
        s = Shoot(old, name, found[name], a, doing)
        try:
            if s.kit is None:
                s.tell(doing)
            else:
                s.plan()
                if doing:
                    s.bring()
                else:
                    s.tell(False)
        except (OSError, arrange.Busy) as e:
            say(f"  I couldn't finish this shoot just now ({e.__class__.__name__}). Nothing else of it was changed; run it again.")
            s.problems += 1
        except Exception as e:  # noqa: BLE001  (one odd older record must not stop the shoots after it)
            say(f"\n{s.short}: I couldn't make sense of this shoot's older records ({e.__class__.__name__}), "
                "so it was left as it is. The other shoots carry on.")
            if doing:                       # `look` writes nothing at all, not even a log line
                arrange.log(f"bring_older_designs: {name}: {e.__class__.__name__}: {str(e)[:200]}")
            s.problems += 1
        problems += s.problems
        todo += s.todo
        brought += s.brought
    if any(tfiles.values()):
        t = Templates(old, tfiles, doing)
        try:
            t.plan()
            t.tell(doing)
            if doing:
                t.bring()
        except (OSError, arrange.Busy) as e:
            say(f"  I couldn't finish the templates just now ({e.__class__.__name__}). Run it again.")
            t.problems += 1
        except Exception as e:  # noqa: BLE001
            say(f"\nTemplates: I couldn't make sense of the older templates ({e.__class__.__name__}), so they were left as they are.")
            if doing:
                arrange.log(f"bring_older_designs: templates: {e.__class__.__name__}: {str(e)[:200]}")
            t.problems += 1
        problems += t.problems
        todo += t.todo
        brought += t.brought
    say("")
    if doing:
        say(f"Done: {brought} brought." if not problems else f"Done: {brought} brought; {problems} could not be (see above).")
    elif todo:
        say(f"{todo} can be brought" + (f"; {problems} can't (see above)" if problems else "")
            + ". Nothing was changed. Read this back in plain words, and run `bring` only when they say yes.")
    else:
        say("Nothing to bring" + (f"; {problems} can't be brought (see above)." if problems else ": everything there is here already."))
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description="Bring carousel designs, sets of stories and templates made on the older pages into today's designers.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("look", "bring"):
        p = sub.add_parser(name)
        p.add_argument("--from", dest="old", help="the older pages' folder (default: the .studio folder beside Your Content)")
        p.add_argument("--shoot", help="only the shoot whose name holds these words (the templates then wait)")
        p.add_argument("--photos-unchanged", action="store_true",
                       help="they said no photo was EVER added to or taken out of the shoot on the older pages: when the "
                            "older list of photos isn't there, show each number's photo by name order (not proof)")
        p.add_argument("--names-confirmed", action="store_true",
                       help="bring only: they heard each design's photo names from `look --photos-unchanged` and said yes, "
                            "those are its photos")
    a = ap.parse_args()
    try:
        return run(a, a.cmd == "bring")
    except KeyboardInterrupt:
        say("Stopped. Run it again to finish; what was already brought stays.")
        return 1
    except Exception as e:  # noqa: BLE001  (plain words, never a Python error, for whoever reads this)
        say(f"STOP: something went wrong that I didn't expect ({e.__class__.__name__}). Run it again; what was already "
            "brought stays, and the older records are untouched.")
        arrange.log(f"bring_older_designs: {e.__class__.__name__}: {str(e)[:200]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
