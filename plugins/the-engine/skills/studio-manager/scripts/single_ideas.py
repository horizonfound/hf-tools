#!/usr/bin/env python3
"""Ideas for a single post (Nicole, Dec 3, round 5 of the flow fixes; her approved mock-ups single-ask.html and
single-ideas.html). The New single post box has a card at the top, "Not sure what to post?", that opens this page:

    /single-ideas      "Ideas for a single post": what kind (chips), anything specific, the line to copy into the chat
                       ("Give me ideas for a single post" / "Give me single post ideas: carousels and stories, about
                       Christmas"), then the ideas Claude saved: the newest batch, "Want more ideas?", and two closed
                       drop-downs, "Ideas you haven't made yet" and "Ideas you've made".

Claude answers the line in the chat (parts/ideas.md, "Ideas for a single post"): it looks across the whole library
(every shoot), grounds every idea in real photos, and saves the batch here:

    python3 single_ideas.py save --file batch.json     {"asked": "Anything", "ideas": [{"kind", "title", "why",
                                                        "photos": ["p12", "p40", ...]}]} (library numbers, as
                                                        library_page.py find prints them; "<shoot folder>#<n>" works too)
    python3 single_ideas.py show                       every batch, what was asked, each idea and whether it's made

Round 9 (Nicole, Dec 3: "there's nothing exciting about any of these carousels... You just did a really bad job at
placing it all together"): an idea carries its finished work. A Photo reel's or behind the scenes reel's photos may
carry the reel skill's marks ("p12+" Longer, "p14-" Quicker), kept as "marks" {"p12": "+"}; a Carousel or Stories
idea has a "design", [{"layout": id or name, "photos": [ids]}, ...] in slide order, the same layouts and checks as
ideas.py draft --design (ideas.py layouts --kind carousel|stories), made of the idea's photos, every one once.
Make this opens the post already laid out as its design says (a carousel or stories idea with no design: the
designer's sets by rule, never one flat photo a slide), a reel with its marks, the photos in the idea's order.

The record is the standing Single posts kit's own (<Single posts>/.kit/single-ideas.json, the version before kept
as single-ideas.prev.json, written whole by ideas._write), so the ideas live with the single posts they become.
Photos are referenced by their library numbers ("p<n>", the vault's numbers, which never move) or a library clip id
("c:<shoot>:<moment>"), never a path.

Make this makes a single post of that kind with those photos already in it, through the library's own Make
(library_page.make: the box's detached job, links not copies), and the page follows it to the post's own page, as
the library does. The idea then moves to "Ideas you've made" ("Made · <date>", Open it). A Talking to camera idea
needs their own video first, so Make this opens Your library for it (as the New single post box does) and the idea
stays unmade until they say. Remove hides an idea (it stays in the record, "removed").

Routes (posting_queue.py hands them over; the POST behind arrange.guard):
    GET  /single-ideas          the page
    GET  /single-ideas-state    {ok, stamp, newest, older, made}: names, words and picture addresses, never a path
    POST /single-ideas {action: "make" | "remove", id}; {action: "set", id: "s12" | "k:<kit>/<idea id>", to: "removed" | "archived" | "back"}
"""
import argparse
import hashlib
import html
import json
import re
import sys
import threading
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arrange  # noqa: E402
import this_computer  # noqa: E402

RECORD = "single-ideas.json"
LOCK = "single-ideas.lock"
KINDS = ("photos", "bts", "broll", "talking", "carousel", "stories")      # single_posts.KINDS
KIND_NAMES = {"photos": "Photo reel", "bts": "Behind the scenes reel", "broll": "B-roll reel", "talking": "Talking to camera reel",
              "carousel": "Carousel", "stories": "Stories"}
KIND_IN = {"photo reel": "photos", "photos": "photos", "reel": "photos", "behind the scenes reel": "bts", "bts": "bts",
           "b-roll reel": "broll", "b-roll": "broll", "broll": "broll", "talking to camera reel": "talking", "talking": "talking",
           "talk": "talking", "talking reel": "talking", "carousel": "carousel", "stories": "stories", "story": "stories"}
IDEAS_MOST = 12          # in one batch
PHOTOS_MOST = 40         # in one idea (a reel's most, reel_page.MAX_PICKS)
NO_WORDS = {"caption", "captions", "hook", "hooks", "hashtag", "hashtags", "cta", "words_on_post"}   # Nicole, Dec 1: no captions

# her mock-up's words, word for word (round 5); the few marked "ours" are what it didn't picture
W = {
    "title_a": "Your single post", "title_b": "ideas",          # v42 (Nicole, Dec 15, her approved mock-up)
    "v42_lede": "Stuck on what to post? Every idea I give you is saved here, newest first. Tap the ones you love, and I'll put them on your posting calendar.",
    "v42_new": "+ Get new ideas", "v42_ask_h": "Get new ideas", "v42_close": "Close",
    # v42 (Nicole, Dec 15, her approved mock-up): the first-time how-to (first_time.py's look), her words
    "v42_ft_lead": ["Not sure what to post? I’ll come up with ideas made from the photos and videos in your library, plus what’s trending on Instagram right now.",
                    "Your library has everything from your post kits and anything else you’ve added, so your ideas can come from any shoot. Every idea is saved here, so you can come back to it anytime."],
    "v42_ft_steps": [["Press + Get new ideas at the top.", "If you want a certain kind of post, like a reel or a carousel, choose it. If not, I’ll give you ideas from everything in your library."],
                     ["Copy the line into the chat.", "Your ideas show up right here on this page."],
                     ["Tap the ones you love.", "I’ll put them on your posting calendar, and you can make them whenever you’re ready."]],
    "v42_ft_note": "These steps go away once you have your first ideas.",
    "v42_ph": "Your ideas show up here.",
    "v42_ask_p": "Pick what kind of post, add anything you have in mind, then copy the line into the chat. Your new ideas show up at the top of this page.",
    "lede": "I'll look through your whole library, every shoot, and come up with posts made from your own photos.",
    "home": "← Home",
    "q_kind": "What kind of post?", "anything": "Anything",
    "q_spec": "Anything specific?", "optional": "(optional)",
    "spec_ph": "Christmas, something for new moms, a slow week, more of the beach shoots…",
    "q_copy": "Then copy this into the chat:", "copy": "Copy", "copied": "Copied",
    "line": "Give me ideas for a single post", "line_kinds": "Give me single post ideas: {kinds}", "about": "about {what}",
    "note": "Your ideas show up below and stay saved here, so you can come back to them anytime.",
    "newest_h": "Your newest ideas",
    "from": "From {src}", "shoots": "{n} shoots",
    "make": "Make this", "remove": "Remove", "open": "Open it", "made": "Made · {day}",
    "more_b": "Want more ideas?", "more": " Copy this into the chat, or change what you picked above for something different.",
    "more_line": "Give me more ideas for a single post",
    "unmade_h": "Ideas you haven't made yet", "made_h": "Ideas you've made",
    "none": "No ideas yet. Copy the line above into the chat and they'll show up here.",      # ours
    "making": "Making it…",                                                                   # ours
    "didnt": "That didn't work. Try again in a moment.",                                      # ours
    "copy_by_hand": "Press Command-C (Ctrl-C on a PC) to copy it.",                           # ours (the calendar's)
    # v40 (her approved mock-up, version 10, Dec 8)
    "v40_lede": "Here are some ideas from what's trending, your post kits and your behind the scenes. They're only suggestions: change any words, swap any photo, or take anything out, so it feels like you. Tap a reel to watch it, and swipe a carousel. Tap the circle or the words to pick the ones you love, and I'll put them on your posting calendar.",
    "cnote": "(Photos are shown in order. Your carousel designer lays them out when it's made.)",
    "dcnote": "(Laid out the way it'll be made. You can change anything in your carousel designer.)",
    "dsnote": "(Laid out the way it'll be made. You can change anything in your stories designer.)",
    "snote": "(Photos are shown in order. Your stories designer lays them out when it's made.)",   # v41 (Nicole, Dec 14)
    "rnote": "(Photos are shown in order. They're cut to the beat when you add your song.)",   # v41 (Nicole, Dec 14)
    "on_screen": "On screen, something like", "trend": "Trend: {t}",
    "picked": "{n} picked", "put_one": "Put it on my calendar", "put_many": "Put them on my calendar",
    "on_cal": "On your calendar · {day}", "open_cal": "Open",
    "kit_ideas": "From your post kits", "kit_from": "From your {shoot} post kit", "see": "See it",
    "play": "Play", "pause": "Pause",
    # v40 (Nicole, Dec 11, her approved mock-up): the three dots on an idea not made yet
    "dots": "More", "like": "More like this", "like_sub": "A line to copy for ideas like it",
    "arch": "Archive", "arch_sub": "Out of the way, kept in Archived ideas",
    "rem_sub": "Gone from your ideas", "back": "Bring it back", "back_sub": "Back under Ideas you haven't made yet",
    "arch_h": "Archived ideas", "undo": "Undo",
    "did_rem": "Removed “{t}”", "did_arch": "Archived “{t}”", "did_back": "“{t}” is back under Ideas you haven't made yet",
    "like_b": "More like this.", "like_how": " Copy this into the chat.", "like_line": "Give me more ideas like “{t}”",
    "plural": {"photos": "photo reels", "bts": "behind the scenes reels", "broll": "B-roll reels", "talking": "talking to camera reels",
               "carousel": "carousels", "stories": "stories"},
}


def say(msg):
    print(msg, flush=True)


def now():
    return datetime.now().isoformat(timespec="seconds")


def _kit(make=False):
    import single_posts
    try:
        return single_posts.standing_kit(make=make)
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def _path(kit):
    return kit / ".kit" / RECORD


def load(kit=None):
    """The record: {"v": 1, "batches": [{"id", "at", "asked", "ideas": [...]}]}. Empty when there is none."""
    import ideas
    kit = kit or _kit()
    if kit is None:
        return {"v": 1, "batches": []}
    d = ideas._read(_path(kit), {"v": 1, "batches": []})
    d["batches"] = [b for b in d.get("batches") or [] if isinstance(b, dict) and isinstance(b.get("ideas"), list)]
    return d


def save(kit, d):
    import ideas
    d["v"] = 1
    ideas._write(_path(kit), d)


def _lock(kit):
    return arrange.locked(kit / ".kit" / LOCK)


# ---------- the library's photos ----------

def _vault():
    import vault
    v = vault.find()
    if v is None:
        return None, {}, {}
    try:
        rows = {x["n"]: x for x in vault._rows(v / ".kit" / "sheet.json")}
        nums = json.loads((v / ".kit" / "vault.json").read_text(encoding="utf-8")).get("numbers") or {}
    except (OSError, ValueError):
        rows, nums = {}, {}
    return v, rows, nums


def _norm_id(i, nums):
    """A photo as Claude names it, as a library id: "p12" as it is; "<shoot folder>#<n>" (that shoot's own photo
    number) as its library number; a clip id ("c:...") as it is. None when it names nothing of that shape."""
    if not isinstance(i, str):
        return None
    i = i.strip()
    if re.fullmatch(r"p[0-9]{1,6}", i) or (i.startswith("c:") and len(i) < 300):
        return i
    if re.fullmatch(r"[0-9]{1,6}", i):
        return "p" + i
    m = re.fullmatch(r"(.+)#([0-9]{1,6})", i)
    if m and f"{m.group(1)}#{int(m.group(2))}" in nums:
        return "p" + str(nums[f"{m.group(1)}#{int(m.group(2))}"])
    return None


def _shown(folder):
    import ideas
    k = arrange.kit_by_name(folder)
    return ideas.shown(k) if k is not None else re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", folder)


def check_batch(data):
    """{"asked", "ideas": [{"kind", "title", "why", "photos"}]} as Claude wrote it. Returns (batch, None) or (None, why)."""
    import library_page
    if not isinstance(data, dict) or not isinstance(data.get("ideas"), list) or not data["ideas"]:
        return None, 'the file is {"asked": "...", "ideas": [...]}'
    if len(data["ideas"]) > IDEAS_MOST:
        return None, f"{IDEAS_MOST} ideas at most in one batch ({len(data['ideas'])} given)"
    asked = data.get("asked") if isinstance(data.get("asked"), str) and data["asked"].strip() else W["anything"]
    if len(asked) > 90:
        return None, "asked: a few words (90 letters at most), as the page shows it (\"Anything\", \"Carousels, about Christmas\")"
    _, rows, nums = _vault()
    have = {x["title"].casefold() for b in load()["batches"] for x in b["ideas"] if isinstance(x.get("title"), str)}
    out, seen = [], set()
    for k, x in enumerate(data["ideas"], 1):
        if not isinstance(x, dict):
            return None, f"idea {k} isn't {{kind, title, why, photos}}"
        bad = sorted(set(x) & NO_WORDS)
        if bad:
            return None, f"idea {k}: no {', '.join(bad)} (the Assistant writes no captions or hooks)"
        kind = KIND_IN.get(str(x.get("kind") or "").strip().casefold())
        if kind not in KINDS:
            return None, f"idea {k}: kind is one of Photo reel, Behind the scenes reel, B-roll reel, Talking to camera reel, Carousel, Stories"
        t, why = x.get("title"), x.get("why")
        if not isinstance(t, str) or not t.strip() or len(t) > 80:
            return None, f"idea {k}: a short title (80 letters at most)"
        if t.strip().casefold() in have or t.strip().casefold() in seen:
            return None, f"idea {k}: \"{t.strip()}\" was given already; give a new one"
        if not isinstance(why, str) or not why.strip() or len(why) > 500:
            return None, f"idea {k}: why it'll land (500 letters at most)"
        ph = x.get("photos")
        if not isinstance(ph, list) or not ph or len(ph) > PHOTOS_MOST:
            return None, f"idea {k}: photos is a list of 1 to {PHOTOS_MOST} library numbers (p12) or clip ids"
        ids, marks = [], {}
        for i in ph:
            mk = ""
            if isinstance(i, str) and not i.strip().startswith("c:") and i.strip()[-1:] in ("+", "-"):
                mk, i = i.strip()[-1], i.strip()[:-1]           # round 9: "p12+" Longer, "p14-" Quicker
            n = _norm_id(i, nums)
            if n is None:
                return None, f"idea {k}: \"{i}\" isn't a library number (p12), a shoot's photo (<folder>#<n>) or a clip id"
            if n in ids:
                return None, f"idea {k}: {n} is in photos twice"
            ids.append(n)
            if mk:
                marks[n] = mk
        if marks and kind not in MARK_KINDS:
            return None, f"idea {k}: + and - (Longer, Quicker) are for a Photo reel's or behind the scenes reel's photos"
        ml = [marks.get(i, "") for i in ids]
        for j in range(len(ml) - 2):
            if ml[j] and ml[j] == ml[j + 1] == ml[j + 2]:
                return None, (f"idea {k}: three {'Longers' if ml[j] == '+' else 'Quickers'} in a row ({ids[j]}, {ids[j + 1]}, {ids[j + 2]}); "
                              "the reel skill's way is never three in a row")
        design = None
        if x.get("design") is not None:
            if kind not in ("carousel", "stories"):
                return None, f"idea {k}: design (the layouts) is for a Carousel or Stories"
            design, dwhy = _check_design(kind, x["design"], ids, nums)
            if design is None:
                return None, f"idea {k}: design: {dwhy}"
        items, left = library_page.resolve(ids)
        if left:
            items, left = _with_pointed(ids, items, rows)       # ours (kit points): an idea is saved wherever a drive is
        if left:
            return None, f"idea {k}: {left} of its photos can't be found in the library right now"
        kept, _ = library_page.fit("talking" if kind == "talking" else kind, items)
        if kind != "talking" and library_page.need_line(kind, kept):
            return None, f"idea {k}: a {KIND_NAMES[kind]} needs {'clips' if kind == 'broll' else 'photos'} (library_page.py find --{'clips' if kind == 'broll' else 'photos'})"
        extra, ewhy = _check_extra(kind, x, ids, nums)
        if extra is None:
            return None, f"idea {k}: {ewhy}"
        seen.add(t.strip().casefold())
        y = {"kind": kind, "title": t.strip(), "why": why.strip(), "photos": ids}
        if marks:
            y["marks"] = marks
        if design:
            y["design"] = design
        y.update(extra)
        out.append(y)
    return {"asked": asked.strip(), "ideas": out}, None


def _member_pointing(member):
    """ours (kit points): the post kit of this folder name when it points at its photos and videos, else None."""
    import kit_points
    k = arrange.kit_by_name(member) if isinstance(member, str) and member else None
    return k if k is not None and kit_points.is_pointing(k) else None


def _pointed_clip(i):
    """ours (kit points): a library clip ("c:<shoot folder>:<clip>") of a shoot whose post kit points at its videos:
    (that kit, the video's name in it, the clip as the shoot's reel keeps it), wherever its drive is, and while that
    kit's record can't be read (then nothing says it is gone); else None."""
    import kit_points
    if not isinstance(i, str) or not i.startswith("c:"):
        return None
    member, _, cid = i[2:].rpartition(":")
    kit = _member_pointing(member)
    if kit is None:
        return None
    try:
        import reel_page
        import vault
        m, _name = reel_page.source_clip(vault.find(), member, cid)
        v = kit_points.video_by_vname(kit, m["video"])
        if v is None and not kit_points.why_unreadable(kit):
            return None
        return kit, v["name"] if v is not None else m["video"], m
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def _pointed_photo(i, rows):
    """ours (kit points): a library photo ("p12") of a shoot whose post kit points at its photos: (that kit, its number
    there) while that kit's record holds it or can't be read, wherever its drive is; else None."""
    import kit_points
    m = re.fullmatch(r"p([0-9]+)", str(i))
    r = rows.get(int(m.group(1))) if m else None
    kit = _member_pointing(r.get("kit")) if r else None
    if kit is None or type(r.get("src")) is not int:
        return None
    held = any(p["what"] == "photo" and p["n"] == r["src"] for p in kit_points.load(kit).values())
    return (kit, r["src"]) if held or kit_points.why_unreadable(kit) else None


def _with_pointed(ids, items, rows):
    """ours (kit points): the items library_page.resolve found, and those it could not reach only because a pointing
    post kit's file is out of reach right now (nothing is read for an idea; making it is what needs the files).
    (items in the idea's order, how many still name nothing)."""
    by = {x["id"]: x for x in items}
    for i in ids:
        if i not in by:
            if _pointed_photo(i, rows):
                by[i] = {"id": i, "kind": "photo", "src": i, "name": "", "clip": None}
            elif _pointed_clip(i):
                got = _pointed_clip(i)
                by[i] = {"id": i, "kind": "video", "src": f"{got[0].name}/{got[1]}", "name": "", "clip": None}
    return [by[i] for i in ids if i in by], sum(1 for i in ids if i not in by)


def _gate(x):
    """ours (kit points): the plain words when a full-size file this idea's post is made from can't be used right now
    (it is in a post kit that points at it, on a drive that is unplugged, say), else "". Checks only."""
    import kit_points
    _, rows, _ = _vault()
    need = {}
    for i in x.get("photos") or []:
        photo, clip = _pointed_photo(i, rows), _pointed_clip(i)
        if photo or clip:
            k = (photo or clip)[0]
            need.setdefault(str(k), (k, set(), set()))[1 if photo else 2].add((photo or clip)[1])
    said = []
    for k, ns, vs in need.values():
        g = kit_points.check(k, numbers=sorted(ns), vnames=sorted(vs))
        if not g["ok"] and g["words"] not in said:
            said.append(g["words"])
    return " ".join(said)


MARK_KINDS = ("photos", "bts")
# v40 (Nicole, Dec 8): text on screen only where an idea has a real angle: behind the scenes, B-roll (a voiceover),
# talking to camera, stories, and a photo reel only when it is a trend. Never on a carousel; never a caption or a hashtag.
WORD_KINDS = ("bts", "broll", "talking", "stories")


def _check_extra(kind, x, ids, nums=None):
    """v40: an idea's feel (Editorial, Slow and dreamy...), the trend it is made on, a song tip, and its text on screen
    [{"text", "on": a photo or clip of the idea, "to": the last one it stays on (optional)}]. ({...}, None) or (None, why)."""
    out = {}
    for key, most in (("feel", 30), ("trend", 60), ("sound", 200)):
        v = x.get(key)
        if v is None:
            continue
        if not isinstance(v, str) or not v.strip() or len(v) > most:
            return None, f"{key}: a few words ({most} letters at most)"
        out[key] = " ".join(v.split())
    ws = x.get("words")
    if ws is None:
        return out, None
    if kind == "carousel":
        return None, "no text on screen for a carousel (words go on reels, never on carousels)"   # ours (v40 fix): a refusal names nobody
    if kind not in WORD_KINDS and not out.get("trend"):
        return None, "text on screen on a Photo reel only when it is made on a trend (give its \"trend\")"
    if not isinstance(ws, list) or not ws or len(ws) > 12:
        return None, "words: a list of 1 to 12 lines, each {\"text\", \"on\", \"to\"}"
    bare = [i for i in ids]
    lines = []
    for j, w in enumerate(ws, 1):
        if not isinstance(w, dict) or not isinstance(w.get("text"), str) or not w["text"].strip() or len(w["text"]) > 80:
            return None, f"words line {j}: {{\"text\": a short line (80 letters at most), \"on\": one of its photos}}"
        def at(v):
            v = str(v or "").strip()
            v = v[:-1] if v[-1:] in ("+", "-") and not v.startswith("c:") else v
            # ours (v40 fix): "on" and "to" name a photo the ways "photos" may ("p12", "12", "<shoot folder>#<n>"):
            # a line on a shoot's own photo was refused as "not a photo of this idea" though it was one
            v = v if v in bare else (_norm_id(v, nums or {}) or v)
            return bare.index(v) if v in bare else None
        a = at(w.get("on"))
        b = at(w.get("to")) if w.get("to") is not None else a
        if a is None or b is None or b < a:
            return None, f"words line {j}: \"on\" (and \"to\") are photos of this idea, in its order"
        lines.append({"text": " ".join(w["text"].split()), "a": a, "b": b})
    out["words"] = lines
    return out, None


def _check_design(kind, parts, ids, nums):
    """Round 9: a single post idea's design, checked exactly as ideas.py draft --design checks a post kit's
    (ideas.design_state: a known layout, as many photos as it has frames, none twice, not too many slides), its photos
    named the same ways as the idea's (p12, "<folder>#<n>") and made of the idea's photos, every one once.
    -> (the design kept, layouts by id, photos as library ids, None) or (None, why)."""
    import ideas
    if not isinstance(parts, list) or not parts:
        return None, "a list of layouts: [{\"layout\": \"full\", \"photos\": [\"p12\"]}, {\"layout\": \"cs-4\", \"photos\": [\"p30\", \"p41\", \"p7\", \"p9\"]}, ...]"
    why = ideas.our_carousel_layouts(kind, parts)
    if why:
        return None, why
    photo_ids = [i for i in ids if i.startswith("p")]
    stand = {i: n + 1 for n, i in enumerate(photo_ids)}           # each photo a stand-in number for the check
    kept, mapped = [], []
    for j, p_ in enumerate(parts, 1):
        if not isinstance(p_, dict) or set(p_) - {"layout", "photos"} or not isinstance(p_.get("photos"), list):
            return None, f"part {j}: each part is {{\"layout\": ..., \"photos\": [...]}}"
        got = []
        for i in p_["photos"]:
            n = _norm_id(i, nums) if not isinstance(i, int) else "p" + str(i)
            if n is None or n.startswith("c:"):
                return None, f"part {j}: \"{i}\" isn't one of the library's photos (p12 or <folder>#<n>); clips don't go on slides"
            if n not in stand:
                return None, f"part {j}: {n} is in the design but not in photos (the design is made of the idea's photos, every one once)"
            got.append(n)
        kept.append({"layout": p_.get("layout"), "photos": got})
        mapped.append({"layout": p_.get("layout"), "photos": [stand[n] for n in got]})
    try:
        ideas.design_state(kind, mapped, {n: True for n in stand.values()})
    except ValueError as e:
        return None, re.sub(r"photo (\d+)", lambda m: next((i for i, v in stand.items() if v == int(m.group(1))), m.group(0)), str(e))
    used = [n for p_ in kept for n in p_["photos"]]
    missing = [i for i in photo_ids if i not in used]
    if missing:
        return None, f"{missing[0]} is in photos but not in the design (the design is made of the idea's photos, every one once)"
    lays, _ = ideas._layouts_of(kind)
    by = {}
    for t in lays:
        by[t["id"].casefold()] = t["id"]
        by.setdefault(t["name"].casefold(), t["id"])
    return [{"layout": by[str(p_["layout"]).casefold()], "photos": p_["photos"]} for p_ in kept], None


def save_batch(batch):
    import single_posts
    try:
        kit = single_posts.standing_kit(make=True)
    except single_posts.Trouble as t:       # its own words (its record can't be read, a full drive), never "is the drive plugged in?"
        return None, str(t)
    except (Exception, SystemExit):  # noqa: BLE001
        kit = None
    if kit is None:
        return None, "The Single posts kit couldn't be made (is the photo drive plugged in?)."
    with _lock(kit):
        d = load(kit)
        top = max([int(x["id"][1:]) for b in d["batches"] for x in b["ideas"] if re.fullmatch(r"s\d+", str(x.get("id")))] or [0])
        btop = max([int(b["id"][1:]) for b in d["batches"] if re.fullmatch(r"b\d+", str(b.get("id")))] or [0])
        ideas_ = []
        for x in batch["ideas"]:
            top += 1
            ideas_.append(dict(x, id=f"s{top}"))
        b = {"id": f"b{btop + 1}", "at": now(), "asked": batch["asked"], "ideas": ideas_}
        d["batches"].append(b)
        save(kit, d)
    return b, None


# ---------- what the page draws ----------

def _thumbs(ids, rows, most=4):
    out = []
    for i in ids:
        m = re.fullmatch(r"p([0-9]+)", i)
        if not m:
            continue
        r = rows.get(int(m.group(1)))
        if r and r.get("kit") and isinstance(r.get("src"), int):
            out.append(f"/kit-photo?kit={quote(r['kit'])}&n={r['src']}&size=s")
        if len(out) >= most:
            break
    return out


def _from(ids, rows):
    kits = []
    for i in ids:
        m = re.fullmatch(r"p([0-9]+)", i)
        k = (rows.get(int(m.group(1))) or {}).get("kit") if m else (i.split(":")[1] if i.startswith("c:") and i.count(":") >= 2 else None)
        if k and k not in kits:
            kits.append(k)
    if len(kits) > 2:
        return W["shoots"].format(n=len(kits))
    return " · ".join(_shown(k) for k in kits)


def _day(at):
    try:
        return this_computer.strftime(datetime.fromisoformat(str(at)).date(), "%b %-d")
    except ValueError:
        return ""


def _post_ids():
    """ours (v39 fix): the id of every single post there is, or None when a list of them can't be read right now."""
    import single_posts
    out = set()
    try:
        for k in single_posts.standing_kits():
            out.update(p["id"] for p in single_posts.load_posts(k)["posts"])
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    return out


def _made(x, posts_):
    """ours (v39 fix): an idea is made when its single post is really there (one whose copy stopped isn't), so it stays
    under Make this until then. A list that can't be read right now: what the record says."""
    m = x.get("made") if isinstance(x.get("made"), dict) else None
    return m if m and (posts_ is None or m.get("post") in posts_) else None


def state():
    """{ok, stamp, newest: {label, ideas} | None, older: [{label, ideas}], made: [idea]} (removed ideas left out)."""
    _, rows, _ = _vault()
    d = load()
    there = _post_ids()

    v, _, _ = _vault()
    vname = v.name if v is not None else ""
    oncal = _on_calendar()

    def pub(x):
        made = _made(x, there)
        return {"id": x["id"], "kind": x["kind"], "kindname": KIND_NAMES.get(x["kind"], ""), "title": x["title"], "why": x["why"],
                "thumbs": _thumbs(x["photos"], rows), "from": W["from"].format(src=_from(x["photos"], rows)) if x["photos"] else "",
                "made": {"day": _day(made.get("at")), "post": made.get("post")} if made else None,
                # v40: the preview (reels play, carousels swipe), the feel, the trend, the song tip, the text on screen
                "items": _items(x, rows, vname), "slides": _slides(x, rows) if x["kind"] in ("carousel", "stories") else None,
                "dcard": _dcard(x, v),            # v41: its design as it will be made, drawn slide by slide
                "feel": x.get("feel") or "", "trend": x.get("trend") or "", "sound": x.get("sound") or "",
                "words": x.get("words") or [], "cal": oncal.get(x["id"])}
    bs = [b for b in d["batches"] if any(not x.get("removed") for x in b["ideas"])]
    newest = None
    if d["batches"]:
        b = d["batches"][-1]
        newest = {"label": f"{_day(b['at'])} · {b['asked']}", "ideas": [pub(x) for x in b["ideas"] if not x.get("removed") and not x.get("archived") and not _made(x, there)]}
    older = []
    for b in reversed(d["batches"][:-1]):
        ls = [pub(x) for x in b["ideas"] if not x.get("removed") and not x.get("archived") and not _made(x, there)]
        if ls:
            older.append({"label": f"{_day(b['at'])} · {b['asked']}", "ideas": ls})
    made = sorted((pub(x) | {"_at": x["made"].get("at", "")} for b in d["batches"] for x in b["ideas"] if _made(x, there) and not x.get("removed")),
                  key=lambda y: y["_at"], reverse=True)
    for m in made:
        m.pop("_at", None)
    # Dec 11: Archived ideas, newest first (single ideas, then post kit ideas archived here)
    arch = sorted((x for b in d["batches"] for x in b["ideas"] if x.get("archived") and not x.get("removed") and not _made(x, there)),
                  key=lambda x: str(x.get("archived")), reverse=True)
    archived = [pub(x) for x in arch]
    hidden = d.get("kit_hidden") if isinstance(d.get("kit_hidden"), dict) else {}
    # v42 (Nicole, Dec 15: "The ideas you haven't made yet should only be the single post ideas, not from all the post
    # kits"): a post kit's ideas stay on its own post kit page, so this page lists only ideas for a single post
    # (this takes back her Dec 8 ask to list them here). _kit_unmade stays for the calendar's own use.
    kitideas, kitarch = [], []
    st = {"ok": True, "newest": newest, "older": older, "made": made, "kitideas": kitideas, "archived": archived,
          "kitarchived": kitarch, "vault": vname}
    st["stamp"] = hashlib.sha1(json.dumps([newest, older, made, len(bs), archived, kitideas, kitarch], sort_keys=True).encode("utf-8")).hexdigest()[:12]
    return st


_VNAME = {}


def _pic(i, rows):
    """The picture address of one photo id of an idea (a library number or a standing kit's photo), or None. A library
    photo with no shoot of its own (one added to the library by itself) is shown from the vault, by its own number."""
    m = re.fullmatch(r"p([0-9]+)", i)
    if m:
        r = rows.get(int(m.group(1)))
        if r and r.get("kit") and isinstance(r.get("src"), int):
            return f"/kit-photo?kit={quote(r['kit'])}&n={r['src']}&size=s"
        if "v" not in _VNAME:
            v, _, _ = _vault()
            _VNAME["v"] = v.name if v is not None else ""
        return f"/kit-photo?kit={quote(_VNAME['v'])}&n={int(m.group(1))}&size=s" if _VNAME["v"] else None
    if i.startswith("s:"):
        folder, _, n = i[2:].rpartition(":")
        if folder and n.isdigit():
            return f"/kit-photo?kit={quote(folder)}&n={int(n)}&size=s"
    return None


def _items(x, rows, vname):
    """v40: the idea's preview, in its order: a photo {u, m (its mark)}; a clip {clip, st (its still), vc (what /vault-clip
    plays), s, e (its seconds)}. Only addresses and numbers reach the page, never a path."""
    out = []
    clips = {}
    if any(i.startswith("c:") for i in x["photos"]):
        try:
            import library_page
            items, _ = library_page.resolve([i for i in x["photos"] if i.startswith("c:")])
            clips = {it["id"]: it.get("clip") or {} for it in items}
        except (Exception, SystemExit):  # noqa: BLE001
            clips = {}
    marks = x.get("marks") or {}
    for i in x["photos"]:
        if i.startswith("c:"):
            member, _, cid = i[2:].rpartition(":")
            c = clips.get(i) or (_pointed_clip(i) or (None, None, {}))[2]      # ours (kit points): its seconds are the shoot's record's, with its drive out too
            out.append({"clip": 1, "vc": f"{member}:{cid}", "s": c.get("start", 0), "e": c.get("end", 0),
                        "st": f"/reel-vault-still?kit={quote(vname)}&from={quote(member)}&id={quote(cid)}" if vname else None})
        else:
            u = _pic(i, rows)
            if u:
                out.append({"u": u, "m": marks.get(i, "")})
    return out


def _slides(x, rows):
    """v40: a carousel's photos as its slides (its design's grouping when it has one), each a list of addresses.
    v41: stories, one photo to a slide, in order (they swipe like a carousel)."""
    if x.get("kind") not in ("stories", "carousel") and isinstance(x.get("design"), list) and x["design"]:   # v41: photos in order on the card
        out = []
        for p in x["design"]:
            us = [u for u in (_pic(i, rows) for i in p.get("photos") or []) if u]
            if us:
                out.append(us)
        if out:
            return out
    return [[u] for u in (_pic(i, rows) for i in x["photos"]) if u]


def _dcard(x, v):
    """v41 (Nicole, Dec 14): a carousel's or stories' design, drawn slide by slide for its card, as a post kit idea's
    is (ideas.card_slides_design, from the library's own photos). None while it is being drawn, or when its photos
    aren't all the library's (the card shows the photos in order then)."""
    if v is None or x.get("kind") not in ("carousel", "stories") or not isinstance(x.get("design"), list) or not x["design"]:
        return None
    try:
        parts = []
        for p_ in x["design"]:
            ns = []
            for i in p_.get("photos") or []:
                m = re.fullmatch(r"p([0-9]+)", str(i))
                if not m:
                    return None
                ns.append(int(m.group(1)))
            parts.append({"layout": p_.get("layout"), "photos": ns})
        import ideas
        return ideas.card_slides_design(v, x["id"], x["kind"], parts)
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def _on_calendar():
    """v40: {single idea id: {"day"}} for the single ideas put on the posting calendar."""
    try:
        import ideas
        out = {}
        for c in ideas.load_cal()["posts"]:
            if isinstance(c.get("sidea"), str) and isinstance(c.get("date"), str):
                out[c["sidea"]] = {"day": this_computer.strftime(date.fromisoformat(c["date"]), "%a %b %-d"), "cal": c["id"]}
        return out
    except (Exception, SystemExit):  # noqa: BLE001
        return {}


def _kit_unmade(hidden=None, want=None):
    """v40 (Nicole, Dec 8: the shoot ideas "should be in the ideas that you haven't made yet"): every post kit idea
    that isn't made and isn't on the calendar, for Ideas you haven't made yet: title, kind, shoot, a picture, its page,
    and its key ("k:<kit folder>/<idea id>"). Dec 11: `hidden` is the record's kit_hidden ({key: {"state", "at"}});
    `want` None leaves the hidden ones out, "archived" gives only the archived ones, "all" gives every one with its state."""
    out = []
    hidden = hidden if isinstance(hidden, dict) else {}
    try:
        import home_base
        import ideas
        cal = ideas.load_cal()["posts"]
        on = {(ideas.kit_dir_of(c).name if ideas.kit_dir_of(c) else "", c.get("idea")) for c in cal if c.get("idea")}
        for k in home_base.kits():
            kit = arrange.kit_by_name(k["folder"])
            if kit is None or not ideas.rec_path(kit).is_file():
                continue
            for x in ideas.load_ideas(kit)["ideas"]:
                if x.get("removed") or (isinstance(x.get("draft"), dict) and x["draft"]) or (kit.name, x.get("id")) in on:
                    continue
                key = f"k:{kit.name}/{x.get('id')}"
                hs = (hidden.get(key) or {}).get("state") if isinstance(hidden.get(key), dict) else None
                if (want is None and hs) or (want == "archived" and hs != "archived"):
                    continue
                n = x.get("cover") or (x.get("photos") or [None])[0]
                out.append({"key": key, "state": hs or "", "title": x.get("title") or "", "kind": ideas.KINDS.get(x.get("kind"), {}).get("tag", ""),
                            "shoot": k["name"], "pic": ideas._thumb(kit, n) if isinstance(n, int) and not x.get("film") else None,
                            "go": f"/shoot-ideas?kit={quote(kit.name)}"})
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    return out


def place(ids):
    """v40: put these single ideas on the posting calendar, one a free day from tomorrow, at their rhythm (every other
    day when none is set), around what is planned. Returns (calendar ids, [(idea, day)])."""
    import ideas
    from datetime import timedelta
    kit = _kit()
    if kit is None:
        return [], []
    with arrange.locked(ideas.home_lock()):
        # ours (v41 fix): the ideas are read inside the calendar's lock, under their own, so an idea Remove has just
        # marked is never placed; and a Remove after this read finds the new post when its calendar follow comes
        # (that waits for this lock) and takes it off. Order: the calendar's lock, then the ideas' own.
        with _lock(kit):
            d = load(kit)
        want = [x for x in (_find(d, i) for i in ids) if x is not None and not x.get("removed")]
        cal = ideas.load_cal()
        on = {c.get("sidea") for c in cal["posts"]}
        taken = ideas.taken_days()
        gap = ideas.gap_days()
        day = ideas.today() + timedelta(days=1)
        new, placed = [], []
        st = None
        for x in want:
            if x["id"] in on:
                continue
            on.add(x["id"])        # ours (v40 fix): an id given twice in one ask is placed once, never on two days
            # ours (v40 fix): an idea that is made IS its single post: when that post's reel, carousel, stories or
            # talking reel is on the calendar already (the "Put it on your calendar?" pop-up), a page a step behind
            # never puts it on a second day
            if isinstance(x.get("made"), dict):
                home, piece = ideas._single_piece({"sidea": x["id"]}, kit)
                if piece:
                    st = st or ideas.calendar_state()
                    if ideas.piece_on_calendar(home, reel=piece.get("reel"), design=piece.get("design"),
                                               stories=piece.get("piece") == "stories", talk=piece.get("talk"), st=st) is not None:
                        continue
            while day.isoformat() in taken or day.strftime("%m-%d") == "12-25":      # never on Christmas, as the shoot ideas
                day += timedelta(days=1)
            c = {"id": ideas._new_id(cal), "kit": str(kit), "sidea": x["id"], "date": day.isoformat(), "added": now(), "by": "page"}
            cal["posts"].append(c)
            taken.add(day.isoformat())
            new.append(c["id"])
            placed.append((x, day))
            day += timedelta(days=gap)
        if new:
            ideas.save_cal(cal)
    return new, placed


def _find(d, iid):
    for b in d["batches"]:
        for x in b["ideas"]:
            if x.get("id") == iid:
                return x
    return None


_MAKING = threading.Lock()      # ours (v39 fix): one Make this at a time: a second press finds what the first began


def clips_left_line(x):
    """ours (v42): the library's own line when this idea's kind holds photos only and the idea has clips (a stories
    idea with clips plays them on its card), else ""."""
    import library_page
    if not isinstance(x, dict) or x.get("kind") not in library_page.PHOTO_ONLY:
        return ""
    if not any(isinstance(i, str) and i.startswith("c:") for i in x.get("photos") or []):
        return ""
    return library_page.WORDS["fit_photos" if x["kind"] == "photos" else "fit_photo_kinds"]


def make(iid):
    with _MAKING:
        return _make(iid)


def _again(x):
    """ours (v39 fix): Make this pressed on an idea that has been made, is being made, or whose copy stopped: its own
    single post, the same copy followed, or that copy carried on. None: it has never been started."""
    import new_kit_box as B
    import single_posts
    made = x.get("made") if isinstance(x.get("made"), dict) else None
    tid = made.get("post") if made else None
    if not isinstance(tid, str):
        return None
    there = _post_ids()
    if there is None:
        return 409, {"ok": False, "words": W["didnt"]}
    if tid in there:
        ok, got = single_posts.open_post(tid)
        return 200, ({"ok": True, "go": got} if ok else {"ok": False, "words": got})
    if not B.tray_ok(tid):
        return None
    if B.job(tid)["state"] == "working":
        return 200, {"ok": True, "tray": tid}
    words = _gate(x)
    if words:
        return 200, {"ok": False, "words": words}       # ours (kit points): its copy is carried on once the files are there
    with B._TRAY:
        tray = B.tray_load(tid)
        if tray is None or not isinstance(tray.get("ask"), dict):
            return None
        B.job_write(tid, state="working", words=B.OUR_WORDS["starting"], done=0, of=0, name="")
        try:
            B._start_job(tid)
        except OSError:
            B.job_write(tid, state="stopped", words=B.OUR_WORDS["didnt"])
            return 200, {"ok": False, "words": W["didnt"]}
    return 200, {"ok": True, "tray": tid}


def _make(iid):
    """Make this: a single post of the idea's kind with its photos already in it (library_page.make), and the idea
    marked made with the post that job is making (its id is the job's tray id: single_posts.finish). A Talking to
    camera idea opens Your library for its video first and stays unmade. (status, answer)."""
    import library_page
    kit = _kit()
    if kit is None:
        return 404, {"ok": False, "words": W["didnt"]}
    x = _find(load(kit), iid)
    if x is None or x.get("removed"):
        return 404, {"ok": False, "words": W["didnt"]}
    if x["kind"] == "talking":
        return 200, {"ok": True, "go": "/library?for=talking"}
    begun = _again(x)
    if begun is not None:
        return begun
    words = _gate(x)
    if words:
        return 200, {"ok": False, "words": words}       # ours (kit points): nothing made, nothing written
    # round 9: the idea's own order, marks and layouts go with it (a carousel or stories idea with no design: laid out
    # by rule, never one flat photo a slide)
    plan = {"order": list(x["photos"])}
    if isinstance(x.get("marks"), dict) and x["marks"]:
        plan["marks"] = dict(x["marks"])
    if isinstance(x.get("words"), list) and x["words"]:
        # v40: the idea's text on screen goes with it into the reel (each line by the library ids it sits on)
        ph = x["photos"]
        plan["words"] = [{"text": w["text"], "on": ph[w["a"]], "to": ph[w["b"]], "a": w["a"], "b": w["b"]} for w in x["words"]      # ours (v40 fix): a, b: its places in the idea's order, so lines that overlap get rows of their own
                         if isinstance(w, dict) and 0 <= w.get("a", -1) <= w.get("b", -1) < len(ph)]
    if x["kind"] in ("carousel", "stories"):
        if isinstance(x.get("design"), list) and x["design"]:
            plan["design"] = [dict(p_) for p_ in x["design"]]
        else:
            plan["auto"] = True
    code, out = library_page.make(x["kind"], x["photos"], plan)
    if code != 200 or not out.get("ok"):
        return code, out
    left_line = clips_left_line(x)
    if left_line:
        # ours (v42): a stories (or carousel, or photo reel) idea's clips play on its card, but those posts hold photos
        # only, so its post is made with the photos and the page says the clips wait in the library (her own line)
        out = dict(out, words=" ".join(t for t in (out.get("words") or "", left_line) if t), left=True)
    with _lock(kit):
        d = load(kit)
        y = _find(d, iid)
        if y is not None:
            y["made"] = {"at": now(), "post": out["tray"]}
            save(kit, d)
    return 200, out


KEY_RE = re.compile(r"(s\d{1,6}|k:[^/\x00]{1,200}/[A-Za-z0-9_.-]{1,40})")


def set_state(key, to):
    """Dec 11 (the three dots): "removed", "archived" or "back" (not removed, not archived) for a single idea ("s12")
    or a post kit idea listed here ("k:<kit folder>/<idea id>"). A post kit idea is only hidden from this page's list:
    its own post kit page is not changed. Nothing is ever deleted, so a removed idea is still never given again."""
    if to not in ("removed", "archived", "back"):
        return 404, {"ok": False, "words": W["didnt"]}
    # ours (v40 fix): a key that names no post kit idea is refused before anything is made for it
    if key.startswith("k:") and not any(k["key"] == key for k in _kit_unmade(want="all")):
        return 404, {"ok": False, "words": W["didnt"]}
    kit = _kit(make=key.startswith("k:"))
    if kit is None:
        import posts
        other = posts.home_other() if key.startswith("k:") else None        # why nothing could be kept, when it is known
        return (200, {"ok": False, "words": other}) if other else (404, {"ok": False, "words": W["didnt"]})
    with _lock(kit):
        d = load(kit)
        # ours (v40 fix): a press that changes nothing writes nothing (the same state again keeps its first time, and
        # the version before stays the version before)
        if key.startswith("k:"):
            hid = d.get("kit_hidden") if isinstance(d.get("kit_hidden"), dict) else {}
            was = (hid.get(key) or {}).get("state") if isinstance(hid.get(key), dict) else None
            if (to == "back" and key not in hid) or (to != "back" and was == to):
                return 200, {"ok": True}
            if to == "back":
                hid.pop(key, None)
            else:
                hid[key] = {"state": to, "at": now()}
            d["kit_hidden"] = hid
        else:
            y = _find(d, key)
            if y is None:
                return 404, {"ok": False, "words": W["didnt"]}
            was = "removed" if y.get("removed") else "archived" if y.get("archived") else "back"
            if was == to and not (to == "removed" and y.get("archived")):
                return 200, {"ok": True}
            y.pop("removed", None)
            y.pop("archived", None)
            if to != "back":
                y[to] = now()
        save(kit, d)
    if not key.startswith("k:") and (to == "removed") != (was == "removed"):
        _cal_follow(key, to == "removed")
    return 200, {"ok": True}


OFF_BY = "idea removed"


def _cal_follow(iid, gone=None):
    """ours (v40 fix): the calendar follows Remove and its Undo. A removed idea's calendar post is not drawn
    (ideas._single_idea_post), but it stayed in calendar.json: its day still counted as taken and its reminder still
    went off on a day the calendar showed as empty. Now Remove takes that post off the calendar the way `ideas.py off`
    does (kept in the "off" list, so the reminders round takes its event away; one marked posted is left alone), and
    bringing the idea back (Undo) puts the very same post back on its day, reminder and all. Never raises.

    ours (v41 fix): it settles the calendar to the idea's state at the moment it runs, read inside the calendar's lock,
    not to the press that started it (`gone` is no longer used). Remove and its Undo pressed at once, or a Remove beside
    Put them on my calendar, used to leave the idea back with its post off, or removed with its post still on."""
    try:
        import ideas
        kit = _kit()
        if kit is None:
            return
        with arrange.locked(ideas.home_lock()):       # the calendar's lock, then the ideas' own (as place)
            with _lock(kit):
                y = _find(load(kit), iid)
            if y is None:
                return
            if y.get("removed"):
                for c in [c for c in ideas.load_cal()["posts"] if c.get("sidea") == iid]:
                    title, _why = ideas.take_off(c["id"])
                    if title is None:
                        continue
                    cal = ideas.load_cal()
                    for o in cal.get("off") or []:
                        if isinstance(o, dict) and o.get("id") == c["id"] and o.get("sidea") == iid:
                            o["off_by"] = OFF_BY
                    ideas._write(ideas.HOME / ideas.CALENDAR, dict(cal, v=1))
                return
            cal = ideas.load_cal()
            off = [o for o in cal.get("off") or [] if isinstance(o, dict)]
            mine = [o for o in off if o.get("sidea") == iid and o.get("off_by") == OFF_BY]
            if not mine or any(c.get("sidea") == iid for c in cal["posts"]):
                return
            # ours (v41 fix): put back the way the calendar's own Undo puts a post back (ideas.put_back): since v41
            # take_off notes what else it changed on the post (its reel taken out of line), and this copy of the Undo
            # left those notes on the post and the reel out of line
            ideas.put_back(mine[-1]["id"], off_by=OFF_BY)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"single ideas: the calendar didn't follow {iid} ({e.__class__.__name__}: {str(e)[:120]})")


def remove(iid):
    kit = _kit()
    if kit is None:
        return 404, {"ok": False, "words": W["didnt"]}
    with _lock(kit):
        d = load(kit)
        y = _find(d, iid)
        if y is None:
            return 404, {"ok": False, "words": W["didnt"]}
        y["removed"] = now()
        save(kit, d)
    _cal_follow(iid, True)      # ours (v40 fix): its calendar post comes off with it (see _cal_follow)
    return 200, {"ok": True}


# ---------- the page ----------

CSS = r"""
.ask2{background:#F5F3EF;padding:20px 22px;margin:18px 0 26px;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;max-width:760px}
.ask2 .q{font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;margin:14px 0 8px}.ask2 .q:first-child{margin-top:0}.ask2 .q small{font-weight:400;color:#55545A}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{background:#fff;border:1.5px solid #D8D3CA;padding:8px 12px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;cursor:pointer}
.chip.on{border-color:#16161A;background:#16161A;color:#fff}
#spec{width:100%;box-sizing:border-box;border:1.5px solid #D8D3CA;background:#fff;padding:11px 12px;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif}
.cl{display:flex;gap:8px;max-width:620px}.cl code{flex:1;background:#fff;border:1.5px solid #16161A;padding:11px 12px;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif}
.cl button{background:#D9603A;color:#fff;border:0;padding:11px 18px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.note2{margin:10px 0 0;font-size:13px;color:#55545A}
.saved{font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;max-width:760px}
.saved h2{margin:0 0 4px;font:700 24px/1.1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}
.batch{margin:16px 0 6px;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#55545A}
.sl{list-style:none;margin:0;padding:0;background:#fff}
.sl li{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:14px;align-items:center;padding:12px;border-bottom:1px solid #EFEAE3}
.sl .acts2{display:flex;flex-direction:column;gap:6px;align-items:stretch}
.sl button{background:#16161A;color:#fff;border:0;padding:9px 14px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;white-space:nowrap}
.sl button[disabled]{opacity:.6;cursor:default}
.sl button.rm{background:none;color:#55545A;padding:2px 0;font-weight:400;text-decoration:underline}
.sl li.done{opacity:.75}
.more2{background:#F5F3EF;padding:14px 16px;margin:10px 0 22px;font-size:14px;color:#55545A}.more2 b{color:#16161A}.more2 .cl{margin-top:8px}
.dd2{margin-top:10px;width:100%;display:flex;justify-content:space-between;align-items:center;background:#fff;border:1.5px solid #16161A;padding:12px 14px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;cursor:pointer;text-align:left}
.dd2 small{font-weight:400;color:#55545A}
.ddb{border:1.5px solid #16161A;border-top:0;background:#fff;padding:0 0 4px}.ddb[hidden]{display:none}.ddb .batch{margin:10px 12px 6px}
.madetag{font:700 12px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#2F7D4F;white-space:nowrap}
.spt{display:grid;grid-template-columns:repeat(2,40px);gap:2px}.spt img,.spt i{width:40px;height:50px;object-fit:cover;display:block;background:#E6E2DA}
.spx em{display:block;font:700 10.5px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#D9603A;font-style:normal}
.spx b{display:block;font-size:15px;line-height:1.2;margin:1px 0 3px}.spx p{margin:0;font-size:13px;line-height:1.4;color:#55545A}
.spx small{display:block;margin-top:4px;font-size:12px;color:#8A857D}
.none2{background:#fff;padding:14px;font-size:14px;color:#55545A}
.sidesay{font-size:12.5px;color:#55545A}
.byhand{font-size:12.5px;color:#55545A;margin:6px 0 0}
"""

JS = r"""
(function(){
  const W = JSON.parse(document.getElementById('si-words').textContent);
  let S = JSON.parse(document.getElementById('si-data').textContent);
  const live = location.protocol.startsWith('http');
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const ORDER = ['photos', 'bts', 'broll', 'talking', 'carousel', 'stories'];
  let picked = [];          // none picked: Anything
  const OPEN = {old: false, made: false};
  // the line builds itself from the chips and the box (her mock-up)
  function line(){
    const k = ORDER.filter(x => picked.includes(x)).map(x => W.plural[x]);
    const spec = $('spec').value.trim().replace(/\s+/g, ' ');
    const join = k.length > 1 ? k.slice(0, -1).join(', ') + ' and ' + k[k.length - 1] : (k[0] || '');
    let t = k.length ? fmt(W.line_kinds, {kinds: join}) : W.line;
    if (spec) t += (k.length ? ', ' : ': ') + fmt(W.about, {what: spec});
    $('line').textContent = t;
  }
  document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
    const k = c.dataset.k;
    if (k === 'any') picked = []; else { const i = picked.indexOf(k); if (i < 0) picked.push(k); else picked.splice(i, 1); }
    document.querySelectorAll('.chip').forEach(x => x.classList.toggle('on', x.dataset.k === 'any' ? !picked.length : picked.includes(x.dataset.k)));
    line();
  });
  $('spec').oninput = line;
  async function copyText(s){
    let ok = false;
    try { const a = document.createElement('textarea'); a.value = s; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); ok = document.execCommand('copy'); a.remove(); } catch (e) { ok = false; }
    if (!ok && navigator.clipboard) { try { await navigator.clipboard.writeText(s); ok = true; } catch (e) { ok = false; } }
    return ok;
  }
  function wireCopy(btn, code){
    btn.onclick = async () => { if (await copyText(code.textContent)) btn.textContent = W.copied;
      else { let m = btn.parentNode.nextElementSibling; if (!m || !m.classList.contains('byhand')) { m = document.createElement('p'); m.className = 'byhand'; btn.parentNode.after(m); } m.textContent = W.copy_by_hand; } };
  }
  wireCopy($('cp1'), $('line'));
  function row(x, made){
    const th = x.thumbs.map(u => `<img src="${esc(u)}" alt="">`).join('') + '<i></i>'.repeat(Math.max(0, (x.thumbs.length ? 0 : 1)));
    const acts = made ? `<span class="acts2"><span class="madetag">${esc(fmt(W.made, {day: x.made.day}))}</span><button type="button" data-open="${esc(x.made.post)}">${esc(W.open)}</button></span>`
      : `<span class="acts2"><button type="button" data-make="${esc(x.id)}">${esc(W.make)}</button><button type="button" class="rm" data-rm="${esc(x.id)}">${esc(W.remove)}</button></span>`;
    return `<li${made ? ' class="done"' : ''}><div class="spt">${th}</div><div class="spx"><em>${esc(x.kindname)}</em><b>${esc(x.title)}</b><p>${esc(x.why)}</p>${x.from ? `<small>${esc(x.from)}</small>` : ''}</div>${acts}</li>`;
  }
  function draw(){
    const el = $('saved'), n = S.newest;
    const nOld = S.older.reduce((a, b) => a + b.ideas.length, 0), nMade = S.made.length;
    let h = `<h2>${esc(W.newest_h)}</h2>`;
    if (n && n.ideas.length) h += `<div class="batch">${esc(n.label)}</div><ul class="sl">${n.ideas.map(x => row(x, false)).join('')}</ul>`;
    else if (!n) h += `<p class="none2">${esc(W.none)}</p>`;
    else h += `<div class="batch">${esc(n.label)}</div>`;
    if (n) h += `<div class="more2"><b>${esc(W.more_b)}</b>${esc(W.more)}<div class="cl"><code id="moreLine">${esc(W.more_line)}</code><button type="button" id="cp2">${esc(W.copy)}</button></div></div>`;
    h += `<button type="button" class="dd2" data-t="old" aria-expanded="${OPEN.old}"><span>${esc(W.unmade_h)} <small>(${nOld})</small></span><b>${OPEN.old ? '▴' : '▾'}</b></button>`
      + `<div class="ddb" id="dd-old"${OPEN.old ? '' : ' hidden'}>${S.older.map(b => `<div class="batch">${esc(b.label)}</div><ul class="sl">${b.ideas.map(x => row(x, false)).join('')}</ul>`).join('')}</div>`
      + `<button type="button" class="dd2" data-t="made" aria-expanded="${OPEN.made}"><span>${esc(W.made_h)} <small>(${nMade})</small></span><b>${OPEN.made ? '▴' : '▾'}</b></button>`
      + `<div class="ddb" id="dd-made"${OPEN.made ? '' : ' hidden'}><ul class="sl">${S.made.map(x => row(x, true)).join('')}</ul></div>`;
    el.innerHTML = h;
    if ($('cp2')) wireCopy($('cp2'), $('moreLine'));
    el.querySelectorAll('.dd2').forEach(b => b.onclick = () => { OPEN[b.dataset.t] = !OPEN[b.dataset.t]; draw(); });
    el.querySelectorAll('[data-make]').forEach(b => b.onclick = () => makeIt(b));
    el.querySelectorAll('[data-rm]').forEach(b => b.onclick = async () => { b.disabled = true; const j = await send({action: 'remove', id: b.dataset.rm}); if (j && j.ok) refresh(true); else { b.disabled = false; told(b, j && j.words); } });
    el.querySelectorAll('[data-open]').forEach(b => b.onclick = async () => {
      try { const r = await fetch('/single-open', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: b.dataset.open})});
            const j = await r.json(); if (j && j.ok && typeof j.url === 'string' && j.url.charAt(0) === '/') location.href = j.url; else b.textContent = (j && j.words) || W.didnt; }
      catch (e) { b.textContent = W.didnt; } });
  }
  async function send(body){
    if (!live) return null;
    try { const r = await fetch('/single-ideas', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
          const j = await r.json(); return j && typeof j === 'object' ? j : null; } catch (e) { return null; }
  }
  // ours (v39 fix): why a press didn't work, by the idea it was on
  function told(b, s){
    const x = b.closest('li').querySelector('.spx'); let m = x.querySelector('.sidesay');
    if (!m) { m = document.createElement('small'); m.className = 'sidesay'; m.setAttribute('role', 'status'); x.appendChild(m); }
    m.textContent = s || W.didnt;
  }
  let making = 0;           // a copy being followed: the list isn't drawn again under it
  // Make this: the library's own Make, followed to the new single post's page (as Your library does)
  async function makeIt(b){
    b.disabled = true; const was = b.textContent; b.textContent = W.making;
    making++;
    const j = await send({action: 'make', id: b.dataset.make});
    const stop = s => { making--; b.disabled = false; b.textContent = was; told(b, s); };
    if (!j || !j.ok) { stop(j && j.words); return; }
    if (j.go) { location.href = j.go; return; }
    const tray = j.tray;
    // ours (v42): a line said with the make (the clips of a stories idea wait in your library) stays on screen a few
    // seconds before the post's page opens, so it is read
    const said = j.words ? (told(b, j.words), Date.now()) : 0;
    const goTo = u => { const w = said ? Math.max(0, said + 4500 - Date.now()) : 0; setTimeout(() => { location.href = u; }, w); };
    const tick = async () => {
      let s = null; try { s = await (await fetch('/box-status?tray=' + encodeURIComponent(tray), {cache: 'no-store'})).json(); } catch (e) {}
      if (s && s.state === 'done' && typeof s.go === 'string' && s.go.charAt(0) === '/') { goTo(s.go); return; }
      if (s && (s.state === 'stopped' || s.state === 'taken' || s.state === 'none')) { stop(s.words); return; }
      setTimeout(tick, 600);
    };
    setTimeout(tick, 400);
  }
  async function refresh(force){
    if (making) return;
    try { const r = await fetch('/single-ideas-state', {cache: 'no-store'}); if (!r.ok) return; const j = await r.json();
          if (!making && (force || j.stamp !== S.stamp)) { S = j; draw(); } } catch (e) {}
  }
  line(); draw();
  if (live) setInterval(() => { if (!document.hidden) refresh(false); }, 4000);
})();
"""


def _json_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


V40_CSS = r"""
.wrap .lede{max-width:none}
.saved2 h2{margin:34px 0 4px;font:700 24px/1.1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}
.saved2 .batch{margin:0 0 14px;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#55545A}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;align-items:stretch}
@media(max-width:1000px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:720px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:460px){.grid{grid-template-columns:1fr}}
.idea{background:var(--card);border:1.5px solid transparent;display:flex;flex-direction:column;position:relative}
.idea.on{border-color:var(--ink)}
.idea .pic{aspect-ratio:4/5;background:#ddd center 40%/cover no-repeat;position:relative;overflow:hidden}
.idea .tick{position:absolute;top:10px;right:10px;width:30px;height:30px;border-radius:50%;background:rgba(255,255,255,.92);border:1.5px solid var(--ink);display:grid;place-items:center;font-size:16px;font-weight:700;z-index:6;cursor:pointer;padding:0;color:var(--ink)}
.idea.on .tick{background:var(--ink);color:#fff}
.idea.placed .tick{background:#2F7D4F;border-color:#2F7D4F;color:#fff}
.idea .tx{padding:14px 16px 16px;display:flex;flex-direction:column;gap:8px;flex:1;cursor:pointer}
.idea h3{font-size:18px;line-height:1.15;margin:0}
.idea p{margin:0;color:var(--ink-2);font-size:14px}
.tag.tr{border-color:var(--orange);color:var(--orange)}
.cnote{font-size:13px;line-height:1.35;color:var(--ink-2);font-style:italic}
.oslbl{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2)}
.os{background:#fff;border-left:3px solid var(--orange);padding:7px 9px;font-size:13.5px;line-height:1.4;color:var(--ink)}
.os i{font-style:normal;display:block}
.snd{font-size:12.5px;color:var(--ink-2)}
.oncal{display:flex;align-items:center;justify-content:space-between;gap:10px;font:700 12px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#2F7D4F}
.oncal a{font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#fff;background:#16161A;padding:8px 14px;text-decoration:none}
.rp{position:absolute;inset:0;z-index:1;cursor:pointer}
.rp img,.rp video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0}
.rp .on{opacity:1}
.rp .cap{position:absolute;left:9%;right:9%;top:50%;transform:translateY(-50%);text-align:center;color:#fff;font:700 18px/1.15 "Helvetica Neue",Helvetica,Arial,sans-serif;text-shadow:0 1px 10px rgba(0,0,0,.6);z-index:3}
.rp .bars{position:absolute;top:6px;left:6px;right:6px;display:flex;gap:3px;z-index:3}.rp .bars i{flex:1;height:2.5px;background:rgba(255,255,255,.4)}.rp .bars i.d{background:#fff}
.pp{position:absolute;left:10px;bottom:10px;z-index:5;width:34px;height:34px;border-radius:50%;background:rgba(22,22,26,.6);color:#fff;font:13px "Helvetica Neue",Helvetica,Arial,sans-serif;display:flex;align-items:center;justify-content:center;pointer-events:none}
.car{position:absolute;inset:0;display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;background:#fff;z-index:1}
.car::-webkit-scrollbar{display:none}
.car .sl{flex:0 0 100%;scroll-snap-align:start;position:relative;overflow:hidden;background:#fff;display:grid;gap:4px}
.car .sl.n1{gap:0}.car .sl.n2{grid-template-columns:1fr 1fr;padding:4px}.car .sl.n3{grid-template-columns:1fr 1fr 1fr;padding:4px}
.car .sl.n4{grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;padding:4px}
.car .sl img{width:100%;height:100%;object-fit:cover;display:block;min-height:0}
.car.dst .sl.ss{background:#d9d5ce;display:flex;align-items:center;justify-content:center}
.car .sl.ss .sbox{position:relative;height:100%;aspect-ratio:9/16;overflow:hidden;background:#000}
.car .sl.ss .scap{font-size:13px}
.car .sl.ss video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;transition:opacity .2s}.car .sl.ss video.on{opacity:1}
.car .sl .scap{position:absolute;left:14%;right:14%;top:50%;transform:translateY(-50%);text-align:center;color:#fff;font:700 18px/1.15 "Helvetica Neue",Helvetica,Arial,sans-serif;text-shadow:0 1px 10px rgba(0,0,0,.6);z-index:2}
.car .sl.dsl{padding:0;display:block}.car .sl.dsl img{width:calc(100% + 2px);height:calc(100% + 2px);margin:-1px}
.car:has(.dsl){background:transparent}.car.dst,.car.dst .sl.dsl{background:#d9d5ce}.car.dst .sl.dsl img{object-fit:contain;width:100%;height:100%;margin:0}
.dots{position:absolute;bottom:9px;left:0;right:0;display:flex;justify-content:center;gap:5px;pointer-events:none;z-index:3}
.dots b{width:6px;height:6px;border-radius:50%;background:rgba(255,255,255,.55);box-shadow:0 0 2px rgba(0,0,0,.4)}.dots b.on{background:#fff}
.arw{position:absolute;top:50%;transform:translateY(-50%);width:28px;height:28px;border-radius:50%;border:0;background:rgba(255,255,255,.88);font:16px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;display:flex;align-items:center;justify-content:center;z-index:4}
.arw.l{left:8px}.arw.r{right:8px}
.filmpic{position:absolute;inset:0;display:grid;place-items:center;background:repeating-linear-gradient(135deg,#E4E0D8 0 12px,#EAE6DF 12px 24px);color:var(--ink-2);font-size:13px;text-align:center}
.kcard{background:var(--card);display:flex;flex-direction:column}.kcard .kp{aspect-ratio:4/5;background:#E4E0D8 center/cover no-repeat}
.kcard .kt{padding:10px 12px 14px;display:flex;flex-direction:column;gap:6px;font-size:13px}.kcard b{font-size:15px;line-height:1.2}
.kcard a{color:var(--ink);font-weight:700;font-size:13px}
/* Dec 11 (her approved mock-up): the three dots on an idea not made yet, and Archived ideas */
.idea,.kcard{position:relative}
.dots3{position:absolute;right:8px;bottom:8px;width:32px;height:28px;border:0;border-radius:6px;background:transparent;color:var(--ink);font:700 18px/1 Helvetica,Arial,sans-serif;letter-spacing:1px;cursor:pointer;padding:0}
.dots3:hover,.dots3[aria-expanded=true]{background:rgba(0,0,0,.07)}
.menu3{position:absolute;right:8px;bottom:40px;z-index:20;background:#fff;border:1px solid #E2DED6;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.12);min-width:190px;padding:4px;font:500 14px "Helvetica Neue",Helvetica,Arial,sans-serif}
.menu3 button{display:block;width:100%;text-align:left;border:0;background:none;padding:9px 12px;border-radius:6px;cursor:pointer;font:inherit;color:var(--ink)}
.menu3 button:hover{background:#F3F1EC}
.menu3 small{display:block;color:#8a857c;font-size:12px;font-weight:400;margin-top:2px}
.toast3{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#1F2430;color:#fff;padding:12px 16px;border-radius:8px;font:500 14px "Helvetica Neue",Helvetica,Arial,sans-serif;display:flex;gap:16px;align-items:center;z-index:60;max-width:calc(100% - 32px)}
.toast3 button{background:none;border:0;color:#F07F5A;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.likebox{grid-column:1/-1;background:var(--card);padding:14px 16px;font:400 14px "Helvetica Neue",Helvetica,Arial,sans-serif}
.likebox .cl{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.ddb2{margin-top:14px}.ddb2[hidden]{display:none}
.bar{z-index:40}
"""

V40_JS = r"""
(function(){
  const W = JSON.parse(document.getElementById('si-words').textContent);
  let S = JSON.parse(document.getElementById('si-data').textContent);
  const live = location.protocol.startsWith('http');
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const ORDER = ['photos', 'bts', 'broll', 'talking', 'carousel', 'stories'];
  let chosen = [];
  const OPEN = {old: false, arch: false, made: false};
  const PICK = new Set();
  // the line builds itself from the chips and the box (her round 5 mock-up, unchanged)
  function line(){
    const k = ORDER.filter(x => chosen.includes(x)).map(x => W.plural[x]);
    const spec = $('spec').value.trim().replace(/\s+/g, ' ');
    const join = k.length > 1 ? k.slice(0, -1).join(', ') + ' and ' + k[k.length - 1] : (k[0] || '');
    let t = k.length ? fmt(W.line_kinds, {kinds: join}) : W.line;
    if (spec) t += (k.length ? ', ' : ': ') + fmt(W.about, {what: spec});
    $('line').textContent = t;
  }
  document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
    const k = c.dataset.k;
    if (k === 'any') chosen = []; else { const i = chosen.indexOf(k); if (i < 0) chosen.push(k); else chosen.splice(i, 1); }
    document.querySelectorAll('.chip').forEach(x => x.classList.toggle('on', x.dataset.k === 'any' ? !chosen.length : chosen.includes(x.dataset.k)));
    line();
  });
  $('spec').oninput = line;
  async function copyText(s){
    let ok = false;
    try { const a = document.createElement('textarea'); a.value = s; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); ok = document.execCommand('copy'); a.remove(); } catch (e) { ok = false; }
    if (!ok && navigator.clipboard) { try { await navigator.clipboard.writeText(s); ok = true; } catch (e) { ok = false; } }
    return ok;
  }
  function wireCopy(btn, code){
    btn.onclick = async () => { if (await copyText(code.textContent)) btn.textContent = W.copied;
      else { let m = btn.parentNode.nextElementSibling; if (!m || !m.classList.contains('byhand')) { m = document.createElement('p'); m.className = 'byhand'; btn.parentNode.after(m); } m.textContent = W.copy_by_hand; } };
  }
  wireCopy($('cp1'), $('line'));
  const isFilm = k => k === 'talking';
  // ---- one idea: its picture (a reel plays, a carousel swipes), its words; picking never plays and playing never picks
  function card(x){
    const words = [...new Set((x.words || []).map(w => w.text))];      // a line said again (then / now) is listed once
    const tags = `<span class="tag${x.kind === 'talking' || x.kind === 'broll' ? ' film' : ''}">${esc(x.kindname)}</span>${x.feel ? `<span class="tag feel">${esc(x.feel)}</span>` : ''}${x.trend ? `<span class="tag tr">${esc(fmt(W.trend, {t: x.trend}))}</span>` : ''}`;
    const cover = (x.items.find(i => i.u) || {}).u || (x.slides && x.slides[0] && x.slides[0][0]) || '';
    let pic;
    if ((x.kind === 'carousel' || x.kind === 'stories') && x.dcard && x.dcard.urls && x.dcard.urls.length) {   // v41: its design, slide by slide
      pic = `<div class="car${x.kind === 'stories' ? ' dst' : ''}">${x.dcard.urls.map(u => `<div class="sl dsl"><img src="${esc(u)}" alt="" loading="lazy"></div>`).join('')}</div>`
        + (x.dcard.urls.length > 1 ? `<button class="arw l" type="button" aria-label="Back">‹</button><button class="arw r" type="button" aria-label="Next">›</button><div class="dots">${x.dcard.urls.map((_, i) => `<b class="${i ? '' : 'on'}"></b>`).join('')}</div>` : '');
    } else if (x.kind === 'stories' && x.items.some(i => i.clip)) {
      // v42 (Nicole, Dec 15, "A day on set with me" as her Dec 7 mock-up had it): stories with clips swipe, one photo or
      // clip a story, each with its words; a clip plays its moment, over and over, while its story is the one showing
      const wAt = k => { const w = (x.words || []).find(w => k >= w.a && k <= w.b); return w ? w.text : ''; };
      // (Nicole, Dec 15: "not the right proportions") each story is a whole 9:16 story with gray around it, as a designed one's card
      pic = `<div class="car dst">${x.items.map((i, k) => `<div class="sl n1 ss"${i.clip ? ` data-vc="${esc(i.vc)}" data-s="${+i.s || 0}" data-e="${+i.e || 0}"` : ''}><div class="sbox"><img src="${esc(i.clip ? (i.st || '') : i.u)}" alt="" loading="lazy">${wAt(k) ? `<span class="scap">${esc(wAt(k))}</span>` : ''}</div></div>`).join('')}</div>`
        + (x.items.length > 1 ? `<button class="arw l" type="button" aria-label="Back">‹</button><button class="arw r" type="button" aria-label="Next">›</button><div class="dots">${x.items.map((_, i) => `<b class="${i ? '' : 'on'}"></b>`).join('')}</div>` : '');
    } else if ((x.kind === 'carousel' || x.kind === 'stories') && x.slides && x.slides.length) {      // v41: stories swipe too
      pic = `<div class="car">${x.slides.map(sl => { const n = Math.min(4, sl.length); return `<div class="sl n${n}">${sl.slice(0, 4).map(u => `<img src="${esc(u)}" alt="" loading="lazy">`).join('')}</div>`; }).join('')}</div>`
        + (x.slides.length > 1 ? `<button class="arw l" type="button" aria-label="Back">‹</button><button class="arw r" type="button" aria-label="Next">›</button><div class="dots">${x.slides.map((_, i) => `<b class="${i ? '' : 'on'}"></b>`).join('')}</div>` : '');
    } else if (x.items.length) {
      pic = `<div class="rp">${x.items.map(i => i.clip ? `<img src="${esc(i.st || '')}" alt="" loading="lazy" data-vc="${esc(i.vc)}">` : `<img src="${esc(i.u)}" alt="" loading="lazy">`).join('')}`
        + (x.kind === 'stories' ? `<div class="bars">${x.items.map(() => '<i></i>').join('')}</div>` : '') + `<div class="cap"></div></div><span class="pp" aria-hidden="true">▶</span>`;
    } else pic = `<div class="filmpic">🎥</div>`;
    const placed = !!x.cal;
    return `<div class="idea${PICK.has(x.id) ? ' on' : ''}${placed ? ' placed' : ''}" data-id="${esc(x.id)}">
      <div class="pic" style="background-image:url('${esc(cover)}')">${pic}<button class="tick" type="button" aria-label="Pick this idea">${placed || PICK.has(x.id) ? '✓' : ''}</button></div>
      <div class="tx"><div class="tags">${tags}</div>
      ${placed ? `<div class="oncal"><span>${esc(fmt(W.on_cal, {day: x.cal.day}))}</span><a href="/single-idea-open?id=${encodeURIComponent(x.id)}">${esc(W.open_cal)}</a></div>` : ''}
      <h3>${esc(x.title)}</h3>
      ${x.dcard ? `<div class="cnote">${esc(x.kind === 'stories' ? W.dsnote : W.dcnote)}</div>` : x.kind === 'carousel' ? `<div class="cnote">${esc(W.cnote)}</div>` : x.kind === 'stories' ? `<div class="cnote">${esc(W.snote)}</div>` : x.kind === 'photos' ? `<div class="cnote">${esc(W.rnote)}</div>` : ''}
      <p>${esc(x.why)}</p>
      ${words.length ? `<div class="oslbl">${esc(W.on_screen)}</div><div class="os">${words.map(t => `<i>“${esc(t)}”</i>`).join('')}</div>` : ''}
      ${x.sound ? `<div class="snd">♪ ${esc(x.sound)}</div>` : ''}</div></div>`;
  }
  const IDX = {};
  function wire(root){
    root.querySelectorAll('.idea').forEach(el => {
      const x = IDX[el.dataset.id]; if (!x) return;
      const pick = () => { if (x.cal) return; PICK.has(x.id) ? PICK.delete(x.id) : PICK.add(x.id); el.classList.toggle('on', PICK.has(x.id)); el.querySelector('.tick').textContent = PICK.has(x.id) ? '✓' : ''; bar(); };
      el.querySelector('.tick').addEventListener('click', e => { e.stopPropagation(); pick(); });
      el.querySelector('.tx').addEventListener('click', e => { if (e.target.closest('a')) return; pick(); });
      const car = el.querySelector('.car');
      if (car) {
        const dots = [...el.querySelectorAll('.dots b')], at = () => Math.round(car.scrollLeft / car.clientWidth);
        car.addEventListener('scroll', () => { const i = at(); dots.forEach((d, k) => d.classList.toggle('on', k === i)); }, {passive: true});
        const l = el.querySelector('.arw.l'), r = el.querySelector('.arw.r');
        if (l) l.onclick = e => { e.stopPropagation(); car.scrollTo({left: (at() - 1) * car.clientWidth, behavior: 'smooth'}); };
        if (r) r.onclick = e => { e.stopPropagation(); const n = at() + 1 >= dots.length ? 0 : at() + 1; car.scrollTo({left: n * car.clientWidth, behavior: 'smooth'}); };
        if (car.querySelector('.sl[data-vc]')) storyClips(el, car, at);
        return;
      }
      const rp = el.querySelector('.rp'); if (!rp) return;
      player(el, rp, x);
    });
  }
  // v42: a story that is a clip plays its moment (muted, round and round) while it is the story showing
  function storyClips(el, car, at){
    const sls = [...car.children];
    // (Dec 15, "the videos aren't playing") one fetch per clip, shared: a story swiped to while its clip is still on the
    // way waits for it, instead of finding it "already asked for" and never playing it
    function vidOf(sl){
      if (sl._p) return sl._p;
      if (!live || !S.vault) return Promise.resolve(null);
      sl._p = (async () => {
        try { const j = await (await fetch('/vault-clip?id=' + encodeURIComponent(sl.dataset.vc), {cache: 'no-store'})).json();
              if (j && j.ok && j.play) { const v = document.createElement('video'), s = +sl.dataset.s || 0, e = +sl.dataset.e || 0;
                v.muted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto'; v.loop = false;
                v.src = '/reel-video?kit=' + encodeURIComponent(S.vault) + '&key=' + encodeURIComponent(j.key) + '#t=' + s + ',' + e;
                v.addEventListener('loadedmetadata', () => { try { v.currentTime = s; } catch (er) {} });
                v.addEventListener('timeupdate', () => { if (e > s && v.currentTime >= e) { try { v.currentTime = s; } catch (er) {} } });
                v.addEventListener('ended', () => { try { v.currentTime = s; } catch (er) {} if (sl._on) v.play().catch(() => {}); });
                const box = sl.querySelector('.sbox') || sl; box.insertBefore(v, box.querySelector('.scap')); sl._v = v; return v; } } catch (er) {}
        return null;
      })();
      return sl._p;
    }
    // keep asking it to play while its story is the one showing: a video that isn't ready yet starts as soon as it is
    function go(sl, v, tries){
      if (!sl._on) return;
      v.classList.add('on');
      if (v.paused) v.play().catch(() => {});
      if (tries > 0) setTimeout(() => { if (sl._on && v.paused) go(sl, v, tries - 1); }, 400);
    }
    async function showing(){
      const i = at();
      sls.forEach((sl, k) => { sl._on = k === i; if (sl._v && k !== i) { sl._v.pause(); sl._v.classList.remove('on'); } });
      const sl = sls[i]; if (!sl || !sl.dataset.vc) return;
      const v = await vidOf(sl);
      if (v && sl._on) go(sl, v, 25);
    }
    let tm = null;
    car.addEventListener('scroll', () => { clearTimeout(tm); tm = setTimeout(showing, 150); }, {passive: true});
    el.addEventListener('pointerenter', () => sls.forEach(sl => { if (sl.dataset.vc) vidOf(sl); }), {once: true});
    // a browser may hold a video back until the page is touched: any tap on the page starts the story that is showing,
    // and a tap on a story's clip plays or pauses it
    // ours (v42): a card drawn again leaves its old story behind; its listener takes itself off then, so they don't pile up
    const tapped = () => { if (!car.isConnected) { document.removeEventListener('pointerdown', tapped); return; }
      const sl = sls[at()]; if (sl && sl._on && sl._v && sl._v.paused) go(sl, sl._v, 3); };
    document.addEventListener('pointerdown', tapped, {passive: true});
    car.addEventListener('click', e => { const sl = sls[at()]; if (!sl || !sl.dataset.vc) return; e.stopPropagation();
      vidOf(sl).then(v => { if (!v) return; if (v.paused) { sl._on = true; go(sl, v, 3); } else v.pause(); }); });
    showing();
  }
  // a reel or stories plays once from a tap on its picture (tap again to pause) and goes back to the start by itself;
  // text with words shows its first line even before it plays
  function player(el, rp, x){
    const els = [...rp.querySelectorAll('img')], cap = rp.querySelector('.cap'), bars = [...rp.querySelectorAll('.bars i')], pp = el.querySelector('.pp');
    const story = x.kind === 'stories', BEAT = 0.5;
    const wordAt = k => { const w = (x.words || []).find(w => k >= w.a && k <= w.b); return w ? w.text : ''; };
    const dur = k => { const it = x.items[k]; if (story) return 1.6; if (it.clip) return Math.max(1, Math.min(6, (it.e - it.s) || 1.2)); return it.m === '+' ? BEAT * 2.2 : it.m === '-' ? BEAT * 0.7 : BEAT * 1.3; };
    const vids = {};
    async function clipOf(k){
      const it = x.items[k]; if (!it.clip || vids[k] !== undefined || !live || !S.vault) return;
      vids[k] = null;
      try { const j = await (await fetch('/vault-clip?id=' + encodeURIComponent(it.vc), {cache: 'no-store'})).json();
            if (j && j.ok && j.play) { const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto';
              v.src = '/reel-video?kit=' + encodeURIComponent(S.vault) + '&key=' + encodeURIComponent(j.key) + '#t=' + it.s + ',' + it.e;
              v.addEventListener('loadedmetadata', () => { try { v.currentTime = it.s; } catch (e) {} });
              els[k].after(v); vids[k] = v;
              if (k === i && playing) { v.classList.add('on'); try { v.currentTime = it.s; } catch (e) {} v.play().catch(() => {}); } } } catch (e) {}
    }
    let i = -1, t = null, playing = false;
    function show(k){
      els.forEach((m, j) => m.classList.toggle('on', j === k));
      Object.keys(vids).forEach(j => { const v = vids[j]; if (!v) return; const on = +j === k; v.classList.toggle('on', on); if (on) { try { v.currentTime = x.items[j].s; v.play().catch(() => {}); } catch (e) {} } else v.pause(); });
      if (k < 0) { bars.forEach(b => b.classList.remove('d')); const w0 = wordAt(0); if (w0) els[0].classList.add('on'); cap.textContent = w0; return; }
      cap.textContent = wordAt(k);
      bars.forEach((b, j) => b.classList.toggle('d', j <= k));
    }
    function stop(){ playing = false; clearTimeout(t); i = -1; show(-1); pp.textContent = '▶'; }
    function step(){ if (!playing) return; i += 1; if (i >= x.items.length) { stop(); return; } show(i); hold(i, 0); }
    // a clip plays all of its moment before the next piece: its timer starts once its video is really playing (v40 fix, Nicole Dec 11)
    function hold(k, waited){
      const it = x.items[k], v = vids[k];
      if (it.clip && live && S.vault && waited < 8000 && (vids[k] === undefined || vids[k] === null || v.readyState < 3)) { t = setTimeout(() => { if (playing && i === k) hold(k, waited + 150); }, 150); return; }
      if (v && v.paused) { v.classList.add('on'); v.play().catch(() => {}); }
      t = setTimeout(step, dur(k) * 1000);
    }
    function pause(){ playing = false; clearTimeout(t); Object.values(vids).forEach(v => v && v.pause()); pp.textContent = '▶'; }
    function play(){ playing = true; pp.textContent = '❚❚'; x.items.forEach((_, k) => clipOf(k)); if (i >= 0) t = setTimeout(step, 700); else step(); }
    rp.addEventListener('click', e => { e.stopPropagation(); playing ? pause() : play(); });
    show(-1);
    // v42 (Nicole, Dec 15: clips "not playing correctly"): a phone video is big, and fetched only at the first tap it
    // sat on its still and was skipped; a card with clips starts getting them ready once it comes on screen
    if (x.items.some(it => it.clip)) {
      const ready = () => x.items.forEach((_, k) => clipOf(k));
      el.addEventListener('pointerenter', ready, {once: true});
      if ('IntersectionObserver' in window) {
        const io = new IntersectionObserver(es => { if (es.some(en => en.isIntersecting)) { io.disconnect(); ready(); } }, {rootMargin: '200px'});
        io.observe(rp);
      }
    }
  }
  function bar(){
    const n = PICK.size;
    $('count').textContent = fmt(W.picked, {n});
    $('go').textContent = n === 1 ? W.put_one : W.put_many;
    $('bar').classList.toggle('show', n > 0);
  }
  $('go').onclick = async () => {
    if (!PICK.size) return;
    $('go').disabled = true;
    const j = await send({action: 'place', ids: [...PICK]});
    $('go').disabled = false;
    if (j && j.ok && j.go) { location.href = j.go; return; }
    $('count').textContent = (j && j.words) || W.didnt;
  };
  function mrow(x){
    return `<li class="done"><div class="spt">${x.thumbs.map(u => `<img src="${esc(u)}" alt="">`).join('')}</div><div class="spx"><em>${esc(x.kindname)}</em><b>${esc(x.title)}</b><p>${esc(x.why)}</p></div>`
      + `<span class="acts2"><span class="madetag">${esc(fmt(W.made, {day: x.made.day}))}</span><button type="button" data-open="${esc(x.made.post)}">${esc(W.open)}</button></span></li>`;
  }
  // Dec 11 (her approved mock-up): a post kit idea's card, Archived ideas, and the three dots
  function kcard(k){
    return `<div class="kcard" data-key="${esc(k.key)}" data-title="${esc(k.title)}"><div class="kp"${k.pic ? ` style="background-image:url('${esc(k.pic)}')"` : ''}></div><div class="kt"><span class="tag" style="align-self:flex-start">${esc(k.kind)}</span><b>${esc(k.title)}</b><span class="snd">${esc(fmt(W.kit_from, {shoot: k.shoot}))}</span><a href="${esc(k.go)}">${esc(W.see)} →</a></div></div>`;
  }
  function archBar(){
    const a = S.archived || [], ka = S.kitarchived || [], n = a.length + ka.length;
    if (!n) return '';
    return `<button type="button" class="dd2" data-t="arch" aria-expanded="${OPEN.arch}"><span>${esc(W.arch_h)} <small>(${n})</small></span><b>${OPEN.arch ? '▴' : '▾'}</b></button>`
      + `<div class="ddb2" id="dd-arch"${OPEN.arch ? '' : ' hidden'}>${a.length ? `<div class="grid">${a.map(card).join('')}</div>` : ''}`
      + (ka.length ? `<div class="batch" style="margin-top:18px">${esc(W.kit_ideas)}</div><div class="grid">${ka.map(kcard).join('')}</div>` : '') + `</div>`;
  }
  let toast = null, toastT = null;
  function say3(words, undo){
    if (toast) toast.remove(); clearTimeout(toastT);
    toast = document.createElement('div'); toast.className = 'toast3'; toast.setAttribute('role', 'status');
    const sp = document.createElement('span'); sp.textContent = words; toast.appendChild(sp);
    if (undo) { const u = document.createElement('button'); u.type = 'button'; u.textContent = W.undo; u.onclick = async () => { toast.remove(); toast = null; await undo(); }; toast.appendChild(u); }
    document.body.appendChild(toast);
    toastT = setTimeout(() => { if (toast) { toast.remove(); toast = null; } }, 6000);
  }
  async function now3(){
    try { const r = await fetch('/single-ideas-state', {cache: 'no-store'}); if (r.ok) { S = await r.json(); draw(); } } catch (e) {}
  }
  async function setTo(key, to){ const j = await send({action: 'set', id: key, to}); if (j && j.ok) { await now3(); return true; } say3((j && j.words) || W.didnt); return false; }
  function closeMenus(){ document.querySelectorAll('.menu3').forEach(m => m.remove()); document.querySelectorAll('.dots3').forEach(d => d.setAttribute('aria-expanded', 'false')); }
  document.addEventListener('click', closeMenus);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeMenus(); });
  function dots(root){
    root.querySelectorAll('#newest-grid .idea, #dd-old .idea, #dd-old .kcard, #dd-arch .idea, #dd-arch .kcard')   /* Dec 11: the newest ideas too */.forEach(c => {
      const key = c.dataset.id || c.dataset.key, title = c.dataset.key ? c.dataset.title : ((IDX[key] || {}).title || '');
      const archived = !!c.closest('#dd-arch');
      const d = document.createElement('button'); d.type = 'button'; d.className = 'dots3'; d.setAttribute('aria-label', W.dots); d.setAttribute('aria-haspopup', 'menu'); d.textContent = '•••';
      d.onclick = e => {
        e.stopPropagation();
        if (d.getAttribute('aria-expanded') === 'true') { closeMenus(); return; }
        closeMenus();
        const m = document.createElement('div'); m.className = 'menu3'; m.setAttribute('role', 'menu');
        const opt = (a, t, sub) => `<button type="button" role="menuitem" data-a="${a}">${esc(t)}<small>${esc(sub)}</small></button>`;
        m.innerHTML = (archived ? opt('back', W.back, W.back_sub) : opt('like', W.like, W.like_sub) + opt('arch', W.arch, W.arch_sub)) + opt('rem', W.remove, W.rem_sub);
        m.addEventListener('click', ev => ev.stopPropagation());
        c.appendChild(m); d.setAttribute('aria-expanded', 'true');
        m.querySelectorAll('button').forEach(b => b.onclick = async () => {
          closeMenus(); const a = b.dataset.a, was = archived ? 'archived' : 'back';
          if (a === 'rem') { if (await setTo(key, 'removed')) say3(fmt(W.did_rem, {t: title}), () => setTo(key, was)); }
          else if (a === 'arch') { if (await setTo(key, 'archived')) say3(fmt(W.did_arch, {t: title}), () => setTo(key, 'back')); }
          else if (a === 'back') { if (await setTo(key, 'back')) say3(fmt(W.did_back, {t: title})); }
          else if (a === 'like') {
            document.querySelectorAll('.likebox').forEach(x => x.remove());
            const box = document.createElement('div'); box.className = 'likebox';
            box.innerHTML = `<b>${esc(W.like_b)}</b>${esc(W.like_how)}<div class="cl"><code>${esc(fmt(W.like_line, {t: title}))}</code><button type="button">${esc(W.copy)}</button></div>`;
            c.after(box); wireCopy(box.querySelector('button'), box.querySelector('code'));
          }
        });
      };
      c.appendChild(d);
    });
  }
  function draw(){
    const el = $('saved'), n = S.newest;
    [].concat(n ? n.ideas : [], ...S.older.map(b => b.ideas), S.archived || []).forEach(x => IDX[x.id] = x);
    const nOld = S.older.reduce((a, b) => a + b.ideas.length, 0) + (S.kitideas || []).length, nMade = S.made.length;
    let h = `<h2>${esc(W.newest_h)}</h2>`;
    if (n && n.ideas.length) h += `<div class="batch">${esc(n.label)}</div><div class="grid" id="newest-grid">${n.ideas.map(card).join('')}</div>`;
    else if (!n) h += `<div class="ftph"><span></span><span></span><span></span><span></span><p>${esc(W.v42_ph)}</p></div>`;   // v42: spots the ideas fill
    else h += `<div class="batch">${esc(n.label)}</div>`;
    if (n) h += `<div class="more2"><b>${esc(W.more_b)}</b>${esc(W.more)}<div class="cl"><code id="moreLine">${esc(W.more_line)}</code><button type="button" id="cp2">${esc(W.copy)}</button></div></div>`;
    h += `<button type="button" class="dd2" data-t="old" aria-expanded="${OPEN.old}"><span>${esc(W.unmade_h)} <small>(${nOld})</small></span><b>${OPEN.old ? '▴' : '▾'}</b></button>`
      + `<div class="ddb2" id="dd-old"${OPEN.old ? '' : ' hidden'}>${S.older.map(b => `<div class="batch">${esc(b.label)}</div><div class="grid">${b.ideas.map(card).join('')}</div>`).join('')}`
      + ((S.kitideas || []).length ? `<div class="batch" style="margin-top:18px">${esc(W.kit_ideas)}</div><div class="grid">${S.kitideas.map(kcard).join('')}</div>` : '')
      + `</div>`
      + archBar()
      + `<button type="button" class="dd2" data-t="made" aria-expanded="${OPEN.made}"><span>${esc(W.made_h)} <small>(${nMade})</small></span><b>${OPEN.made ? '▴' : '▾'}</b></button>`
      + `<div class="ddb" id="dd-made"${OPEN.made ? '' : ' hidden'}><ul class="sl">${S.made.map(mrow).join('')}</ul></div>`;
    el.innerHTML = h;
    // v42 (Nicole, Dec 15): no ideas at all yet: the how-to in place of the line under the title; it goes with the first ideas
    const fresh = !n && !nOld && !nMade && !(S.archived || []).length;
    // v42 round 2: also the first time the page is opened with ideas on it, until Got it or a later visit (first_time.py)
    const showing = window.FTSYNC ? window.FTSYNC($('ftIdeas'), fresh) : false;
    document.querySelectorAll('.lede').forEach(x => x.hidden = showing);
    if ($('cp2')) wireCopy($('cp2'), $('moreLine'));
    el.querySelectorAll('.dd2').forEach(b => b.onclick = () => { OPEN[b.dataset.t] = !OPEN[b.dataset.t]; draw(); });
    wire(el);
    dots(el);
    el.querySelectorAll('[data-open]').forEach(b => b.onclick = async () => {
      try { const r = await fetch('/single-open', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: b.dataset.open})});
            const j = await r.json(); if (j && j.ok && typeof j.url === 'string' && j.url.charAt(0) === '/') location.href = j.url; else b.textContent = (j && j.words) || W.didnt; }
      catch (e) { b.textContent = W.didnt; } });
  }
  async function send(body){
    if (!live) return null;
    try { const r = await fetch('/single-ideas', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
          const j = await r.json(); return j && typeof j === 'object' ? j : null; } catch (e) { return null; }
  }
  async function refresh(){
    if (document.querySelector('.idea .pp') && [...document.querySelectorAll('.idea .pp')].some(p => p.textContent !== '▶')) return;    // never redrawn under a playing reel
    try { const r = await fetch('/single-ideas-state', {cache: 'no-store'}); if (!r.ok) return; const j = await r.json();
          if (j.stamp !== S.stamp) { S = j; draw(); } } catch (e) {}
  }
  line(); draw(); bar();
  if (live) setInterval(() => { if (!document.hidden) refresh(); }, 5000);
})();
"""


def page_html():
    """v40 (Nicole's approved mock-up, version 10, Dec 8): the post kit ideas look (the Naya page's: its cards, the
    circle to pick, Put it / Put them on my calendar), reels that play from a tap on their picture with their text on
    screen, carousels that swipe with the note under the title. The ask (what kind, anything specific, the line to
    copy) is as round 5 had it."""
    import brand
    import ideas_look
    import first_time
    import ideas_page
    import look
    e = html.escape
    chips = f"<button type='button' class='chip on' data-k='any'>{e(W['anything'])}</button>" + "".join(
        f"<button type='button' class='chip' data-k='{k}'>{e(KIND_NAMES[k])}</button>" for k in KINDS)
    name = brand.own_name() or brand.PRODUCT
    when = this_computer.strftime(date.today(), "%A, %B %-d")
    body = (f"<div class='top'><span><b>{e(name.upper())}</b> {e(brand.MAKER)}</span><span>{e(when)}</span></div>"
            f"<div class='crumb'><a href='/home'>{e(W['home'].replace('← ', ''))}</a> · <a href='/single-posts'>Single posts</a></div>"
            # v42 (Nicole, Dec 15: "you're seeing the ideas, but then that's also where you ask for the ideas... confusing"):
            # laid out like a post kit's ideas page, a title and one line, the ideas right under it; asking for new ideas
            # is its own button, + Get new ideas, which opens the same ask in a pop-up
            f"<div class='ihead'><h1>{e(W['title_a'])} <span>{e(W['title_b'])}.</span></h1>"
            f"<button class='inew' type='button' id='askOpen'>{e(W['v42_new'])}</button></div><p class='lede'>{e(W['v42_lede'])}</p>"
            + first_time.block(W["v42_ft_lead"], W["v42_ft_steps"], W["v42_ft_note"], ident="ftIdeas", page="ideas") +
            f"<div class='askpop' id='askPop' hidden><div class='askbox' role='dialog' aria-modal='true' aria-labelledby='askH'>"
            f"<button class='askx' type='button' id='askX' aria-label='{e(W['v42_close'], quote=True)}'>×</button>"
            f"<h3 id='askH'>{e(W['v42_ask_h'])}</h3><p>{e(W['v42_ask_p'])}</p>"
            f"<section class='ask2'><div class='q'>{e(W['q_kind'])}</div><div class='chips'>{chips}</div>"
            f"<div class='q'>{e(W['q_spec'])} <small>{e(W['optional'])}</small></div>"
            f"<input id='spec' type='text' maxlength='120' placeholder='{e(W['spec_ph'], quote=True)}' aria-label='{e(W['q_spec'], quote=True)}'>"
            f"<div class='q'>{e(W['q_copy'])}</div><div class='cl'><code id='line'>{e(W['line'])}</code><button type='button' id='cp1'>{e(W['copy'])}</button></div>"
            f"<p class='note2'>{e(W['note'])}</p></section></div></div>"
            "<section class='saved2' id='saved'></section>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Your single post ideas'))}</title><style>{look.font_css()}{ideas_look.css()}{ideas_page.BIG_CSS}{CSS}{V40_CSS}{V42_CSS}{first_time.CSS}</style></head><body>"
            f"<div class='wrap'>{body}</div>"
            f"<div class='bar' id='bar'><span id='count'></span><button class='btn' id='go' type='button'>{e(W['put_many'])}</button></div>"
            f"<script type='application/json' id='si-words'>{_json_script(W)}</script>"
            f"<script type='application/json' id='si-data'>{_json_script(state())}</script>{first_time.script_tag()}<script>window.FT_AFTER = () => document.querySelectorAll('.lede').forEach(x => x.hidden = false);</script><script>{V40_JS}</script><script>{V42_JS}</script></body></html>")


# v42 (Nicole, Dec 15, her approved mock-up): the title with + Get new ideas beside it, the ask in a pop-up, and no
# "Want more ideas?" box under the ideas (the button is the one way to ask)
V42_CSS = r"""
.ihead{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;padding-top:34px}   /* v42: the calendar's space under the top bar */
.lede[hidden]{display:none}
.ftph{position:relative;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:6px 0 18px}
.ftph span{height:240px;border:1.5px dashed #CFC8BD;background:rgba(255,255,255,.45)}
.ftph p{position:absolute;inset:0;display:grid;place-items:center;margin:0;background:none;border:0;padding:0;font:600 15px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#8A857D}
@media(max-width:700px){.ftph{grid-template-columns:repeat(2,minmax(0,1fr))}.ftph span{height:160px}}
.ihead h1{margin-bottom:0}
.inew{background:#D9603A;color:#fff;border:0;padding:13px 18px;font:700 15px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;margin-bottom:10px}
.inew:hover{background:#c4532f}
.more2{display:none!important}
.askpop{position:fixed;inset:0;background:rgba(22,22,26,.45);display:grid;place-items:center;padding:16px;z-index:100}
.askpop[hidden]{display:none}
.askbox{background:#F5F3EF;width:min(640px,100%);max-height:calc(100vh - 40px);overflow:auto;padding:24px 24px 18px;position:relative;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}
.askbox h3{margin:0 0 4px;font:700 24px/1.1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.askbox>p{margin:0 0 14px;color:#55545A;font-size:14px}
.askbox .ask2{margin:0;background:none;padding:0;max-width:none}
.askx{position:absolute;right:12px;top:10px;border:0;background:none;font-size:22px;line-height:1;cursor:pointer;color:#55545A}
@media(max-width:600px){.inew{width:100%}}
"""

V42_JS = r"""
(function(){
  const pop = document.getElementById('askPop'), open = document.getElementById('askOpen');
  if (!pop || !open) return;
  const close = () => { pop.hidden = true; open.focus(); };
  open.onclick = () => { pop.hidden = false; const c = pop.querySelector('.chip.on') || pop.querySelector('button'); if (c) c.focus(); };
  document.getElementById('askX').onclick = close;
  pop.addEventListener('click', e => { if (e.target === pop) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !pop.hidden) close(); });
  // v42 (Nicole, Dec 15): "Not sure what to post? Get ideas" in the New single post box lands here with the ask open,
  // not on the page with Get new ideas still to press (/single-ideas#ask); a reload doesn't open it again
  const asked = () => { if (location.hash !== '#ask') return; try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} open.onclick(); };
  asked(); window.addEventListener('hashchange', asked);
})();
"""


GET_PATHS = ("/single-ideas", "/single-ideas-state", "/single-idea-open")


def _open_page(iid):
    """v40: the little page a calendar tap on a single idea opens: it presses Make this for it (or, made already, opens
    its post) and follows the copy to the post's own page, as the ideas page does."""
    e = html.escape
    ok = isinstance(iid, str) and re.fullmatch(r"s\d{1,6}", iid or "")
    # ours (v40 fix): the page's own line is `told` (its function and its element); it was named for the word the PC
    # check reads as the Mac's speaking command, which stopped tools/check_pc.py
    js = r"""
(async function(){
  const id = document.body.dataset.id, told = t => { document.getElementById('told').textContent = t; };
  if (!id) { location.href = '/calendar'; return; }
  let j = null;
  try { const st = await (await fetch('/single-ideas-state', {cache: 'no-store'})).json();
        const all = [].concat(st.newest ? st.newest.ideas : [], ...(st.older || []).map(b => b.ideas), st.made || []);
        const x = all.find(y => y.id === id);
        if (x && x.made && x.made.post) {
          const r = await fetch('/single-open', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: x.made.post})});
          const o = await r.json(); if (o && o.ok && typeof o.url === 'string' && o.url.charAt(0) === '/') { location.href = o.url; return; } } } catch (e) {}
  try { const r = await fetch('/single-ideas', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'make', id})});
        j = await r.json(); } catch (e) {}
  if (!j || !j.ok) { told((j && j.words) || document.body.dataset.didnt); return; }
  if (j.go) { location.href = j.go; return; }
  const said = j.words ? (told(j.words), Date.now()) : 0;     // ours (v42): the clips wait in your library, read first
  const goTo = u => setTimeout(() => { location.href = u; }, said ? Math.max(0, said + 4500 - Date.now()) : 0);
  const tick = async () => {
    let s = null; try { s = await (await fetch('/box-status?tray=' + encodeURIComponent(j.tray), {cache: 'no-store'})).json(); } catch (e) {}
    if (s && s.state === 'done' && typeof s.go === 'string' && s.go.charAt(0) === '/') { goTo(s.go); return; }
    if (s && (s.state === 'stopped' || s.state === 'taken' || s.state === 'none')) { told(s.words || document.body.dataset.didnt); return; }
    setTimeout(tick, 600);
  };
  setTimeout(tick, 400);
})();
"""
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Making your post</title>"
            "<style>body{font:17px/1.5 'Helvetica Neue',Helvetica,Arial,sans-serif;color:#16161A;background:#EDEAE4;margin:0;padding:60px 24px;text-align:center}</style></head>"
            f"<body data-id='{e(iid if ok else '', quote=True)}' data-didnt='{e(W['didnt'], quote=True)}'><p id='told'>{e(W['making'])}</p>"
            f"<script>{js}</script></body></html>")
POST_PATHS = ("/single-ideas",)


def _send(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def handle_get(handler, path, query):
    try:
        if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return _send(handler, {"ok": False}, 403)
        if path == "/single-ideas-state":
            return _send(handler, state())
        if path == "/single-idea-open":
            # v40: a single idea on the calendar, tapped: it is made (the library's own Make) and its post opens
            from urllib.parse import parse_qs
            iid = (parse_qs(query or "").get("id") or [""])[0]
            body = _open_page(iid).encode("utf-8")
            handler.send_response(200)
            handler.send_header("Content-Type", "text/html; charset=utf-8")
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            handler.wfile.write(body)
            return
        body = page_html().encode("utf-8")
        handler.send_response(200)
        handler.send_header("Content-Type", "text/html; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(body)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"single ideas: GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _send(handler, {"ok": False, "words": W["didnt"]}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def handle_post(handler, path, query):
    try:
        refused = arrange.guard(handler, "application/json", 2000, path)
        if refused is None and (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site"):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _send(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if (isinstance(body, dict) and body.get("action") == "place" and set(body) == {"action", "ids"} and isinstance(body["ids"], list)
                and 1 <= len(body["ids"]) <= IDEAS_MOST * 4 and all(isinstance(i, str) and re.fullmatch(r"s\d{1,6}", i) for i in body["ids"])):
            # v40: Put it / Put them on my calendar, then the calendar with them lit up (Just added)
            import ideas
            from datetime import timedelta
            new, placed = place(body["ids"])
            if not new:
                return _send(handler, {"ok": True, "placed": 0, "go": ideas.CALENDAR_PAGE})
            first = min(dd for _, dd in placed)
            said = (f"{len(new)} single post{'s' if len(new) != 1 else ''} on your calendar, around what you already have planned. "
                    + ideas.WORDS["on_cal_drafts"])
            return _send(handler, {"ok": True, "placed": len(new),
                                   "go": f"{ideas.CALENDAR_PAGE}?kit={quote(_kit().name)}&placed={len(new)}&said={quote(said)}"
                                         f"&first={(first - timedelta(days=first.weekday())).isoformat()}&just={quote(','.join(new))}"})
        if (isinstance(body, dict) and body.get("action") == "set" and set(body) == {"action", "id", "to"}
                and isinstance(body["id"], str) and KEY_RE.fullmatch(body["id"]) and body["to"] in ("removed", "archived", "back")):
            code, out = set_state(body["id"], body["to"])
            return _send(handler, out, code)
        if (not isinstance(body, dict) or set(body) != {"action", "id"} or body["action"] not in ("make", "remove")
                or not isinstance(body["id"], str) or not re.fullmatch(r"s\d{1,6}", body["id"])):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        code, out = make(body["id"]) if body["action"] == "make" else remove(body["id"])
        return _send(handler, out, code)
    except (arrange.Busy,):
        return _send(handler, {"ok": False, "words": W["didnt"]}, 409)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"single ideas: POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _send(handler, {"ok": False, "words": W["didnt"]}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("save"); s.add_argument("--file", required=True)
    sub.add_parser("show")
    sub.add_parser("unmade", help="v40: every post kit idea not made and not on the calendar")
    a = ap.parse_args()
    if a.cmd == "unmade":
        dd = load()
        xs = _kit_unmade(dd.get("kit_hidden") if isinstance(dd.get("kit_hidden"), dict) else {}, "all")
        if not xs:
            say("Every post kit idea is made or on the calendar.")
            return 0
        say(f"{len(xs)} post kit ideas not made yet (Ideas you haven't made yet lists them; build on them, never repeat them):")
        for x in xs:
            say(f"  {x['shoot']} · {x['kind']}: {x['title']}" + (f"  [{x['state']} by them on the page]" if x.get("state") else ""))
        return 0
    if a.cmd == "show":
        d = load()
        there = _post_ids()
        if not d["batches"]:
            say("No ideas for a single post saved yet.")
            return 0
        for b in d["batches"]:
            say(f"{_day(b['at'])} · {b['asked']}  ({b['id']})")
            for x in b["ideas"]:
                st = ("removed" if x.get("removed") else f"made {_day(x['made'].get('at'))}" if _made(x, there)
                      else "archived" if x.get("archived") else "not made")
                say(f"  {x['id']}  {KIND_NAMES.get(x['kind'])}: {x['title']}  [{st}]  photos {', '.join(x['photos'][:8])}{'…' if len(x['photos']) > 8 else ''}")
        return 0
    try:
        data = json.loads(Path(a.file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        say(f"STOP: couldn't read {Path(a.file).name} as JSON ({e.__class__.__name__}). Nothing was saved.")
        return 1
    import library_page
    library_page.ensured()          # ours (v39 fix): no library yet is made here, so a right photo number is never refused
    batch, why = check_batch(data)
    if batch is None:
        say(f"STOP: {why}. Nothing was saved.")
        return 1
    b, why = save_batch(batch)
    if b is None:
        say(f"STOP: {why}")
        return 1
    say(f"SAVED: {len(b['ideas'])} idea{'s' if len(b['ideas']) != 1 else ''} for a single post ({b['asked']}). "
        "The Ideas for a single post page shows them within a few seconds.")
    # v41 (Nicole, Dec 14): every card opens on a picture of its own, as post kit ideas are checked (ideas.save)
    seen, same = {}, []
    for x in b["ideas"]:
        d_ = x.get("design")
        o = d_[0]["photos"][0] if x.get("kind") in ("carousel", "stories") and isinstance(d_, list) and d_ and d_[0].get("photos") \
            else (x.get("photos") or [None])[0]
        if o is None or x.get("kind") == "talking":
            continue
        if o in seen:
            same.append(f"\"{seen[o]}\" and \"{x['title']}\" both open on {o}")
        else:
            seen[o] = x["title"]
    if same:
        say("WARNING: two ideas open on the same picture (" + "; ".join(same) + "). Give each its own opener (its first photo, or"
            " its design's first photo) so the cards don't look alike.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
