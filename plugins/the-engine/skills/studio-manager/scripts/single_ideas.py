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
    POST /single-ideas {action: "make" | "remove", id}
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
    "title_a": "Ideas for a", "title_b": "single post",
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
            return None, f"idea {k}: {left} of its photos can't be found in the library right now"
        kept, _ = library_page.fit("talking" if kind == "talking" else kind, items)
        if kind != "talking" and library_page.need_line(kind, kept):
            return None, f"idea {k}: a {KIND_NAMES[kind]} needs {'clips' if kind == 'broll' else 'photos'} (library_page.py find --{'clips' if kind == 'broll' else 'photos'})"
        seen.add(t.strip().casefold())
        y = {"kind": kind, "title": t.strip(), "why": why.strip(), "photos": ids}
        if marks:
            y["marks"] = marks
        if design:
            y["design"] = design
        out.append(y)
    return {"asked": asked.strip(), "ideas": out}, None


MARK_KINDS = ("photos", "bts")


def _check_design(kind, parts, ids, nums):
    """Round 9: a single post idea's design, checked exactly as ideas.py draft --design checks a post kit's
    (ideas.design_state: a known layout, as many photos as it has frames, none twice, not too many slides), its photos
    named the same ways as the idea's (p12, "<folder>#<n>") and made of the idea's photos, every one once.
    -> (the design kept, layouts by id, photos as library ids, None) or (None, why)."""
    import ideas
    if not isinstance(parts, list) or not parts:
        return None, "a list of layouts: [{\"layout\": \"tp-layered\", \"photos\": [\"p12\", \"p30\", \"p41\", \"p7\"]}, ...]"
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
    kit = _kit(make=True)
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

    def pub(x):
        made = _made(x, there)
        return {"id": x["id"], "kind": x["kind"], "kindname": KIND_NAMES.get(x["kind"], ""), "title": x["title"], "why": x["why"],
                "thumbs": _thumbs(x["photos"], rows), "from": W["from"].format(src=_from(x["photos"], rows)) if x["photos"] else "",
                "made": {"day": _day(made.get("at")), "post": made.get("post")} if made else None}
    bs = [b for b in d["batches"] if any(not x.get("removed") for x in b["ideas"])]
    newest = None
    if d["batches"]:
        b = d["batches"][-1]
        newest = {"label": f"{_day(b['at'])} · {b['asked']}", "ideas": [pub(x) for x in b["ideas"] if not x.get("removed") and not _made(x, there)]}
    older = []
    for b in reversed(d["batches"][:-1]):
        ls = [pub(x) for x in b["ideas"] if not x.get("removed") and not _made(x, there)]
        if ls:
            older.append({"label": f"{_day(b['at'])} · {b['asked']}", "ideas": ls})
    made = sorted((pub(x) | {"_at": x["made"].get("at", "")} for b in d["batches"] for x in b["ideas"] if _made(x, there) and not x.get("removed")),
                  key=lambda y: y["_at"], reverse=True)
    for m in made:
        m.pop("_at", None)
    st = {"ok": True, "newest": newest, "older": older, "made": made}
    st["stamp"] = hashlib.sha1(json.dumps([newest, older, made, len(bs)], sort_keys=True).encode("utf-8")).hexdigest()[:12]
    return st


def _find(d, iid):
    for b in d["batches"]:
        for x in b["ideas"]:
            if x.get("id") == iid:
                return x
    return None


_MAKING = threading.Lock()      # ours (v39 fix): one Make this at a time: a second press finds what the first began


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
    # round 9: the idea's own order, marks and layouts go with it (a carousel or stories idea with no design: laid out
    # by rule, never one flat photo a slide)
    plan = {"order": list(x["photos"])}
    if isinstance(x.get("marks"), dict) and x["marks"]:
        plan["marks"] = dict(x["marks"])
    if x["kind"] in ("carousel", "stories"):
        if isinstance(x.get("design"), list) and x["design"]:
            plan["design"] = [dict(p_) for p_ in x["design"]]
        else:
            plan["auto"] = True
    code, out = library_page.make(x["kind"], x["photos"], plan)
    if code != 200 or not out.get("ok"):
        return code, out
    with _lock(kit):
        d = load(kit)
        y = _find(d, iid)
        if y is not None:
            y["made"] = {"at": now(), "post": out["tray"]}
            save(kit, d)
    return 200, out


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
    const tick = async () => {
      let s = null; try { s = await (await fetch('/box-status?tray=' + encodeURIComponent(tray), {cache: 'no-store'})).json(); } catch (e) {}
      if (s && s.state === 'done' && typeof s.go === 'string' && s.go.charAt(0) === '/') { location.href = s.go; return; }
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


def page_html():
    """The page, in the post kits page's look (its top bar: the name, ← Home and the date)."""
    import brand
    import home
    import home_base
    import post_kits
    e = html.escape
    chips = f"<button type='button' class='chip on' data-k='any'>{e(W['anything'])}</button>" + "".join(
        f"<button type='button' class='chip' data-k='{k}'>{e(KIND_NAMES[k])}</button>" for k in KINDS)
    body = (f"<div class='head'><div><h1>{e(W['title_a'])} <em>{e(W['title_b'])}</em></h1><p class='sub'>{e(W['lede'])}</p></div></div>"
            f"<section class='ask2'><div class='q'>{e(W['q_kind'])}</div><div class='chips'>{chips}</div>"
            f"<div class='q'>{e(W['q_spec'])} <small>{e(W['optional'])}</small></div>"
            f"<input id='spec' type='text' maxlength='120' placeholder='{e(W['spec_ph'], quote=True)}' aria-label='{e(W['q_spec'], quote=True)}'>"
            f"<div class='q'>{e(W['q_copy'])}</div><div class='cl'><code id='line'>{e(W['line'])}</code><button type='button' id='cp1'>{e(W['copy'])}</button></div>"
            f"<p class='note2'>{e(W['note'])}</p></section>"
            "<section class='saved' id='saved'></section>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Ideas for a single post'))}</title><style>{home.HOME_LOOK}{post_kits.CSS_TOKENS}{post_kits.CSS}{CSS}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}<a class='home' href='/home'>{e(W['home'])}</a>"
            f"<span class='when'>{e(home_base.today_words())}</span></div>{body}</div>"
            f"<script type='application/json' id='si-words'>{_json_script(W)}</script>"
            f"<script type='application/json' id='si-data'>{_json_script(state())}</script><script>{JS}</script></body></html>")


GET_PATHS = ("/single-ideas", "/single-ideas-state")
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
    a = ap.parse_args()
    if a.cmd == "show":
        d = load()
        there = _post_ids()
        if not d["batches"]:
            say("No ideas for a single post saved yet.")
            return 0
        for b in d["batches"]:
            say(f"{_day(b['at'])} · {b['asked']}  ({b['id']})")
            for x in b["ideas"]:
                st = "removed" if x.get("removed") else f"made {_day(x['made'].get('at'))}" if _made(x, there) else "not made"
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
