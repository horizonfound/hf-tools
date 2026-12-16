#!/usr/bin/env python3
"""Nicole's v40, the shoot ideas side: an idea's trend, song tip and text on screen, that text going into its draft reel,
carousels the Assistant lays out (full and Four only), "Just added" on the calendar, a single post idea on the calendar,
and today's square. Each mend of ours ("ours (v40 fix)" in the scripts) has a check here that fails without it.

    python3 tests/v40_ideas_check.py [--port 9840] [--work <a folder to keep the run in>] [--chrome]

On ideas_v38_check's pretend Assistant (a scratch STUDIO_HOME, post kits written by hand, STUDIO_TODAY fixed at Mon
Dec 7, 2026; no pictures, so a PC runs it too):
  * an idea's new fields: kept as checked ({"text", "a", "b"} places in its own photos), refused plainly (text on a
    carousel, a Photo reel's text with no trend, a line on a photo that isn't the idea's, 13 lines, a hashtag); an
    ideas record as version 20 wrote it still reads, and its pages still answer;
  * the text goes into the draft reel on the right photos, lines that overlap on rows of their own; the draft is made
    once; (ours) text they deleted is never put back, and a line never lands on a photo the reel no longer has;
  * carousels: a saved design is held to full and cs-4, stories are not; the rule's own layout uses only those two and
    every photo; an OLDER saved design with another layout still becomes its draft; (ours) a design the Assistant
    gives at draft time (draft --design) is held to the same two;
  * Just added: Put them on my calendar answers with &just=<the calendar ids>; junk in the address never reaches the
    page's HTML; with --chrome: the line, the tags, Got it, the page's own refresh, a title with HTML or "$&" in it,
    the address cleaned, a calendar with nothing just added unchanged, and today's square;
  * a single post idea on the calendar ({"sidea": id}): drawn; removed, missing or odd ones left off without a stop;
    posted, moved, taken off; (ours) once it is made it is ONE post with its single post's reel: "Put it on your
    calendar?" finds it there (it used to go on a second time), its stage is the real one, its queue piece is drawn
    once and follows the tick;
  * days: never Christmas Eve, Christmas or New Year's Day, tomorrow at the earliest, for a shoot's ideas (one place
    decides it: ideas.QUIET_DAYS, in plan_days and next_free_day).

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a window. Python 3.9, standard library only. (V40_SCRIPTS_FOR_TESTS points it at another copy of the scripts, to
see the checks fail. Chrome parts run alone, under tests/guard.py.)
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ideas_v38_check as iv  # noqa: E402  (its pretend Assistant, page server and helpers)
import v39_dates_check as vd  # noqa: E402  (reel_rec: a kit's one reel as the reel page keeps it)

if os.environ.get("V40_SCRIPTS_FOR_TESTS"):
    iv.SCRIPTS = Path(os.environ["V40_SCRIPTS_FOR_TESTS"]).resolve()
case, group, gp, snippet, js, rec, WHY = iv.case, iv.group, iv.gp, iv.snippet, iv.js, iv.rec, iv.WHY


def fresh(work, name):
    e = iv.Env(Path(work) / name)
    e.env["REMINDERS_BACKEND"] = "none"
    e.env["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    e.setup()
    return e


def ask(e, code, *args):
    """One answer from the scripts: code sets `out`, which comes back as JSON."""
    c, o = snippet(e, "import ideas, arrange\nfrom pathlib import Path\n" + code + "\nprint('\\n' + 'OUT ' + json.dumps(out, default=str))", *args)
    line = [x for x in o.splitlines() if x.startswith("OUT ")]
    return json.loads(line[-1][4:]) if line else {"error": o[-600:]}


def save(e, ideas, kit="Katie"):
    c, o = e.ideas("save", kit, "--file", e.file({"ideas": ideas}))
    return c, o


def ideas_of(k):
    return {x["id"]: x for x in js(rec(k))["ideas"]}


def reel_page(k):
    return js(k / ".kit" / "reel-page.json")


def texts_of(k):
    return (reel_page(k).get("saved") or {}).get("texts")


TREND_REEL = {"kind": "Photo reel", "feel": "warm", "title": "Lately on my SD card", "why": WHY, "photos": ["3+", 5, "7-", 9, 11],
              "trend": "Lately on my SD card", "sound": "No one song: any upbeat song.",
              "text": [{"text": "first line", "on": 3, "to": 5}, {"text": "overlaps", "on": 5, "to": 9}, {"text": "last", "on": 11}]}


# ---------- an idea's new fields ----------

def check_fields(work, port):
    group("an idea's trend, song tip and text on screen: kept as checked, refused plainly")
    e = fresh(work, "fields")
    c, o = save(e, [TREND_REEL,
                    {"kind": "Stories", "title": "Three frames, one morning", "why": WHY, "photos": [5, 6, 7], "text": [{"text": "one morning", "on": 5, "to": 7}]},
                    {"kind": "Carousel", "feel": "warm", "title": "No words on these", "why": WHY, "photos": [1, 2]}])
    by = ideas_of(e.a) if c == 0 else {}
    i1 = by.get("i1", {})
    case("a Photo reel made on a trend saves with its trend, its song tip and its text", c == 0 and i1.get("trend") == "Lately on my SD card"
         and i1.get("sound") == "No one song: any upbeat song.", o[-300:])
    case("...each line kept as its words and its places in the idea's own photos ({text, a, b})",
         i1.get("text") == [{"text": "first line", "a": 0, "b": 1}, {"text": "overlaps", "a": 1, "b": 3}, {"text": "last", "a": 4, "b": 4}], i1.get("text"))
    case("...and the marks beside the photos are kept as before", i1.get("marks") == "3+,5,7-,9,11" and i1.get("photos") == [3, 5, 7, 9, 11], (i1.get("marks"), i1.get("photos")))
    case("stories may carry text; an idea with none has no text, trend or sound field at all",
         by.get("i2", {}).get("text") == [{"text": "one morning", "a": 0, "b": 2}] and not ({"text", "trend", "sound"} & set(by.get("i3", {}))), by.get("i3"))
    before = iv.rd(rec(e.a))
    base = {"kind": "Stories", "title": "T", "why": WHY, "photos": [1, 2, 3, 4]}
    bad = [
        ("text on a carousel", {"kind": "Carousel", "feel": "warm", "title": "B1", "why": WHY, "photos": [1, 2], "text": [{"text": "x", "on": 1}]}, "no text on screen for a carousel"),
        ("an empty text list on a carousel", {"kind": "Carousel", "feel": "warm", "title": "B2", "why": WHY, "photos": [1, 2], "text": []}, "no text on screen for a carousel"),
        ("a Photo reel's text with no trend", {"kind": "Photo reel", "feel": "warm", "title": "B3", "why": WHY, "photos": [1, 2], "text": [{"text": "x", "on": 1}]}, "only when it is made on a trend"),
        ("a line on a photo that isn't the idea's", dict(base, title="B4", text=[{"text": "x", "on": 9}]), "photos of this idea"),
        ("a line that ends before it starts", dict(base, title="B5", text=[{"text": "x", "on": 3, "to": 1}]), "photos of this idea"),
        ("\"on\": true", dict(base, title="B6", text=[{"text": "x", "on": True}]), "photos of this idea"),
        ("\"to\": 2.0", dict(base, title="B7", text=[{"text": "x", "on": 1, "to": 2.0}]), "photos of this idea"),
        ("13 lines", dict(base, title="B8", text=[{"text": "x", "on": 1}] * 13), "1 to 12 lines"),
        ("text that is words, not a list", dict(base, title="B9", text="hello"), "1 to 12 lines"),
        ("a line that isn't a {...}", dict(base, title="B10", text=["hello"]), "text line 1"),
        ("a hashtag in a line", dict(base, title="B11", text=[{"text": "#love this", "on": 1}]), "hashtag"),
        ("a hashtag in the song tip", dict(base, title="B12", sound="#trending sound"), "hashtag"),
        ("a trend that isn't words", dict(base, title="B13", trend=["a"]), "trend"),
        ("a line of 81 letters", dict(base, title="B14", text=[{"text": "x" * 81, "on": 1}]), "keep it to 80"),
    ]
    for name, idea, want in bad:
        c, o = save(e, [idea])
        case("refused, nothing saved: %s" % name, c == 1 and want in o and "Nothing was saved" in o and iv.rd(rec(e.a)) == before, o[-240:])

    group("an ideas record as version 20 wrote it still reads, and its pages still answer")
    e2 = fresh(work, "v20")
    rec(e2.a).write_text(json.dumps({"v": 1, "ideas": [
        {"id": "i1", "kind": "photos", "feel": "warm", "title": "A version 20 reel", "why": WHY, "photos": [1, 2, 3], "cover": 1, "cover2": None,
         "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1, "marks": "1+,2,3-"},
        {"id": "i2", "kind": "carousel", "feel": "warm", "title": "A version 20 carousel", "why": WHY, "photos": [4, 5, 6], "cover": 4, "cover2": None,
         "film": False, "whole": False, "picked": True, "at": "2026-12-01T10:00:00", "batch": 1,
         "design": [{"layout": "cs-2t", "photos": [4, 5]}, {"layout": "cs-border", "photos": [6]}]},
        {"id": "i3", "kind": "talk", "feel": "", "title": "You could film this: a version 20 talk", "why": WHY, "photos": [], "cover": None, "cover2": None,
         "film": True, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1}],
        "batches": [{"n": 1, "count": 3, "at": "2026-12-01T10:00:00"}]}), encoding="utf-8")
    out = ask(e2, "k = arrange.kit_by_name(sys.argv[1]); st = ideas.kit_state(k); out = [{kk: x.get(kk) for kk in ('id','trend','sound','text','marks','design','tag')} for x in st['ideas']]", e2.a.name)
    case("kit_state reads it: three ideas, no trend, song tip or text, its marks and its old design handed to the page",
         isinstance(out, list) and [x["id"] for x in out] == ["i1", "i2", "i3"] and all(x["trend"] is None and x["text"] is None and x["sound"] is None for x in out)
         and out[0]["marks"] == "1+,2,3-" and out[1]["design"][0]["layout"] == "cs-2t", out)
    s = iv.Server(e2, iv.free_port(port))
    s.start()
    try:
        code, _, b = s.http("GET", "/shoot-ideas?kit=" + quote(e2.a.name))
        case("/shoot-ideas draws for it (200, the three titles in its data, the v40 words there to use)",
             code == 200 and b"A version 20 carousel" in b and b"On screen, something like" in b and b"Your carousel designer lays them out" in b, (code, b[:100]))
        code, j, _ = s.http("GET", "/ideas-state?kit=" + quote(e2.a.name))
        case("/ideas-state answers it", code == 200 and j and len(j["ideas"]) == 3, code)
        code, _, b = s.http("GET", "/content/%s/Post%%20kit.html" % quote(e2.a.name, safe=""))
        case("the post kit page still draws with it", code == 200 and b"<html" in b.lower(), code)
        code, _, b = s.http("GET", "/single-idea-open?id=s1")
        case("posting_queue's one new route: /single-idea-open answers its little page", code == 200 and b"<html" in b.lower(), (code, b[:80]))
        code, _, b = s.http("GET", "/single-idea-open?id=s1", headers={"Sec-Fetch-Site": "cross-site"})
        case("...and not to another website (403)", code == 403, code)
        code, _, b = s.http("GET", "/single-idea-open?id=" + quote("<script>alert(1)</script>"))
        case("...and an id that isn't one puts nothing of it in the page", code == 200 and b"alert(1)" not in b, (code, b[:200]))
    finally:
        s.stop()


# ---------- the text goes into the draft reel ----------

def check_fill(work):
    group("an idea's text goes into its draft reel: the right photos, once")
    e = fresh(work, "fill")
    two = {"kind": "Photo reel", "feel": "warm", "title": "A second trend reel", "why": WHY, "photos": [2, 4, 6], "trend": "Slow zoom",
           "text": [{"text": "kept", "on": 2, "to": 4}, {"text": "on the sixth", "on": 6}]}
    c, o = save(e, [TREND_REEL, two])
    c, o = e.ideas("draft", "Katie", "--idea", "i1")
    tx = texts_of(e.a) if c == 0 else None
    case("the draft reel carries the idea's lines, each from and to its own photos (p:<n>)", c == 0 and tx
         and [(ln["t"], ln["from"], ln["to"]) for ln in tx["lines"]] == [("first line", "p:3", "p:5"), ("overlaps", "p:5", "p:9"), ("last", "p:11", "p:11")], (o[-200:], tx))
    case("...lines that overlap sit on rows of their own, the rest on the top row", tx and [ln["r"] for ln in tx["lines"]] == [0, 1, 0], tx)
    # v42: a draft's text starts in the middle (y 0.5), not at the top over faces
    case("...placed in the middle, sized and in the font the reel page starts with", tx and (tx["x"], tx["y"], tx["size"], tx["font"]) == (0.5, 0.5, 1.0, "clean"), tx)
    ok = ask(e, "import reel_page\nr = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))\nout = reel_page._texts(r['saved']['texts']) == r['saved']['texts']", e.a / ".kit" / "reel-page.json")
    case("...exactly as the reel page's own check keeps text (reel_page._texts gives it back unchanged)", ok is True, ok)
    r = reel_page(e.a)
    case("...on the reel made for the idea, with the idea's photos in its order", [x["n"] for x in r["saved"]["picks"]] == [3, 5, 7, 9, 11]
         and ideas_of(e.a)["i1"]["draft"]["reel"] == r.get("current"), (r["saved"].get("picks"), r.get("current")))
    n_reels = len(r.get("versions") or [])
    before = iv.rd(e.a / ".kit" / "reel-page.json")
    c, o = e.ideas("draft", "Katie", "--idea", "i1")
    case("the draft asked for again: nothing made, nothing changed (claimed once)", c == 0 and "already has its draft" in o
         and iv.rd(e.a / ".kit" / "reel-page.json") == before and len(reel_page(e.a).get("versions") or []) == n_reels, o[-200:])

    group("(ours) text they deleted is never put back; a late fill never hangs a line on a photo that left the reel")
    vid = ideas_of(e.a)["i1"]["draft"]["reel"]

    def forget_filled(iid):
        d = js(rec(e.a))
        for x in d["ideas"]:
            if x["id"] == iid:
                x.pop("notes_filled", None)
        rec(e.a).write_text(json.dumps(d), encoding="utf-8")

    def reopen(iid):
        return ask(e, "k = arrange.kit_by_name(sys.argv[1]); i = next(x for x in ideas.load_ideas(k)['ideas'] if x['id'] == sys.argv[2]); out = ideas.open_address(k, i)", e.a.name, iid)

    # the page saved the reel with every line deleted; the idea's "filled" note is lost (a fill that ran late)
    r = reel_page(e.a)
    r["saved"]["texts"] = {"lines": [], "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}
    (e.a / ".kit" / "reel-page.json").write_text(json.dumps(r), encoding="utf-8")
    forget_filled("i1")
    where = reopen("i1")
    case("their deleted text stays deleted when the calendar post is opened again (it was written back)",
         isinstance(where, str) and "/reel" in where and texts_of(e.a) == {"lines": [], "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}, (where, texts_of(e.a)))
    mine = {"lines": [{"t": "my own words", "from": "p:3", "to": "p:3", "r": 0}], "x": 0.3, "y": 0.6, "size": 1.4, "font": "hand"}
    r = reel_page(e.a)
    r["saved"]["texts"] = mine
    (e.a / ".kit" / "reel-page.json").write_text(json.dumps(r), encoding="utf-8")
    forget_filled("i1")
    reopen("i1")
    case("text of their own is never written over", texts_of(e.a) == mine, texts_of(e.a))

    c, o = e.ideas("draft", "Katie", "--idea", "i2")
    r = reel_page(e.a)
    case("(a second idea's draft is a second reel with its own two lines)", c == 0 and r["saved"].get("texts")
         and [ln["t"] for ln in r["saved"]["texts"]["lines"]] == ["kept", "on the sixth"] and r.get("current") != vid, (o[-200:], r["saved"].get("texts")))
    # a fill that runs late: the reel has no text yet, and they have already taken photo 6 out
    r["saved"].pop("texts", None)
    r["saved"]["picks"] = [{"n": 2, "h": ""}, {"n": 4, "h": ""}]
    r["saved"]["mine"] = True
    (e.a / ".kit" / "reel-page.json").write_text(json.dumps(r), encoding="utf-8")
    forget_filled("i2")
    reopen("i2")
    tx = texts_of(e.a)
    case("a late fill: the line on photos still in the reel goes in, the line on the photo they took out does not",
         tx and [(ln["t"], ln["from"], ln["to"]) for ln in tx["lines"]] == [("kept", "p:2", "p:4")], tx)
    case("...and the reel's photos are as they left them", [x["n"] for x in reel_page(e.a)["saved"]["picks"]] == [2, 4])


# ---------- carousels the Assistant lays out ----------

def check_layouts(work):
    group("carousels the Assistant lays out: full and Four only; stories unchanged; older designs still made")
    e = fresh(work, "layouts")
    car = {"kind": "Carousel", "feel": "warm", "title": "Laid out", "why": WHY, "photos": [1, 2, 3, 4, 5]}
    c, o = save(e, [dict(car, title="Two side by side", design=[{"layout": "cs-2t", "photos": [1, 2]}, {"layout": "full", "photos": [3]},
                                                                  {"layout": "full", "photos": [4]}, {"layout": "full", "photos": [5]}])])
    # v41: the designer's own templates are back for a carousel the Assistant lays out; only cs-2t and cs-three stay out
    case("a carousel idea saved with Two stacked (cs-2t): refused in plain words, nothing saved",
         c == 1 and "\"cs-2t\"" in o and "Use another of the designer's templates" in o and not rec(e.a).exists(), o[-300:])
    c, o = save(e, [dict(car, design=[{"layout": "full", "photos": [1]}, {"layout": "cs-4", "photos": [2, 3, 4, 5]}]),
                    {"kind": "Stories", "title": "Stories keep their layouts", "why": WHY, "photos": [6, 7], "design": [{"layout": "sg-border1", "photos": [6]}, {"layout": "full", "photos": [7]}]}])
    by = ideas_of(e.a) if c == 0 else {}
    # v41: stories keep their own layouts but for the strips (sg-2, sg-3, sg-full, sg-peek: tests/v41_ideas_check.py)
    case("full and cs-4 save; a stories idea keeps its own layouts (sg-border1)", c == 0 and [p["layout"] for p in by["i1"]["design"]] == ["full", "cs-4"]
         and by["i2"]["design"][0]["layout"] == "sg-border1", o[-300:])
    # the review round: what the commands tell the Assistant about a carousel's design is what the check takes
    import re as _re
    told = {}
    for name, args in (("look", ("look", "Katie")), ("layouts --kind carousel", ("layouts", "--kind", "carousel"))):
        c, o = e.ideas(*args)
        told[name] = (c, [json.loads(m) for m in _re.findall(r'\[\{"layout".*?\}\]', o)], o)
    out = ask(e, "out = [ideas.our_carousel_layouts('carousel', d) for d in json.loads(sys.argv[1])]", json.dumps([d for _c, ds, _o in told.values() for d in ds]))
    case("OURS: look's and layouts --kind carousel's own example designs are ones a carousel may use (they showed tp-layered and cs-border, which save refuses)",
         all(c == 0 and ds for c, ds, _o in told.values()) and isinstance(out, list) and out and all(x is None for x in out), (out, {k: v[1] for k, v in told.items()}))
    case("... and both say which two a carousel may NOT use (v41: every other template of the designer's is back)",
         all('"cs-2t"' in o and '"cs-three"' in o and "refused" in o and 'only "full"' not in o for _c, _ds, o in told.values()), [v[2][-300:] for v in told.values()])
    c, o = e.ideas("layouts", "--kind", "stories")
    case("... stories are told what they were", c == 0 and "sg-" in o and 'only "full"' not in o, o[-200:])
    out = ask(e, """
res = {}
k = arrange.kit_by_name(sys.argv[1]); rows = {x['n']: x for x in arrange.sheet_rows(k)}
for n in list(range(1, 21)):
    parts = ideas.auto_design('carousel', list(range(1, n + 1)))
    used = [x for p in parts for x in p['photos']]
    try:
        slides = ideas.design_state('carousel', parts, rows)['slides']
    except ValueError as ex:
        slides = str(ex)
    res[n] = [ideas.our_carousel_layouts('carousel', parts), used == list(range(1, n + 1)), parts[0]['layout'], slides]
st = ideas.auto_design('stories', list(range(1, 9)))
out = {'res': res, 'stories': sorted({p['layout'] for p in st}), 'twelve': [p['layout'] for p in ideas.auto_design('carousel', list(range(1, 13)))]}""", e.a.name)
    res = out.get("res") or {}
    # v41: the rule lays a carousel out with the designer's sets again (not only full and cs-4). What this protected stays:
    # every photo once, in order, nothing a save refuses, a design the designer takes, 20 slides at the most. An idea
    # with no design holds 20 photos at the most (ideas.PHOTOS_MOST), so 1 to 20 is every case there is.
    case("the rule's own carousel (auto_design), 1 to 20 photos: every photo once in order, no layout a save refuses, a design of 20 slides at the most",
         len(res) == 20 and all(v[0] is None and v[1] and isinstance(v[3], int) and v[3] <= 20 for v in res.values()), {k: v for k, v in res.items() if v[0] or not v[1] or not isinstance(v[3], int)} or out.get("error"))
    case("...never one flat photo after another all the way", len(set(out.get("twelve") or [])) > 1 or (out.get("twelve") or ["full"])[0] != "full", out.get("twelve"))
    case("...stories are laid out by their own sets, as before", any(x.startswith("sg-") for x in out.get("stories") or []), out.get("stories"))

    # an OLDER saved idea (version 20) whose design uses layouts the Assistant may no longer choose
    d = js(rec(e.a))
    d["ideas"] += [
        {"id": "i8", "kind": "carousel", "feel": "warm", "title": "An older design", "why": WHY, "photos": [8, 9, 10], "cover": 8, "cover2": None,
         "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1,
         "design": [{"layout": "cs-2t", "photos": [8, 9]}, {"layout": "cs-border", "photos": [10]}]},
        {"id": "i9", "kind": "carousel", "feel": "warm", "title": "Another older design", "why": WHY, "photos": [11, 12, 13], "cover": 11, "cover2": None,
         "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1,
         "design": [{"layout": "cs-three", "photos": [11, 12, 13]}]},
        {"id": "i10", "kind": "carousel", "feel": "warm", "title": "A design whose layout is gone", "why": WHY, "photos": [14, 15], "cover": 14, "cover2": None,
         "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1,
         "design": [{"layout": "no-such-layout", "photos": [14, 15]}]},
        {"id": "i11", "kind": "carousel", "feel": "warm", "title": "Given at draft time", "why": WHY, "photos": [16, 17, 18, 19, 20], "cover": 16, "cover2": None,
         "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1}]
    rec(e.a).write_text(json.dumps(d), encoding="utf-8")
    c, o = e.ideas("draft", "Katie", "--idea", "i8")
    case("an older saved design with other layouts still becomes its draft from the chat (never refused, never a stop)",
         c == 0 and o.startswith("DRAFT:") and ideas_of(e.a)["i8"].get("draft", {}).get("design"), o[-300:])
    out = ask(e, "k = arrange.kit_by_name(sys.argv[1]); out = [list(ideas.make_draft(k, 'i9', by='page')), list(ideas.make_draft(k, 'i10', by='page'))]", e.a.name)
    by = ideas_of(e.a)
    case("...and from a tap on the page (i9 as designed; i10, whose layout is gone, laid out by rule)",
         isinstance(out, list) and out[0][0] is True and out[1][0] is True and by["i9"].get("draft", {}).get("design") and by["i10"].get("draft", {}).get("design"), out)
    f = e.file([{"layout": "cs-2t", "photos": [16, 17]}, {"layout": "full", "photos": [18]}, {"layout": "full", "photos": [19]}, {"layout": "full", "photos": [20]}])
    c, o = e.ideas("draft", "Katie", "--idea", "i11", "--design", f)
    case("(ours) a carousel design the Assistant gives at draft time (draft --design) with Two stacked: refused the same way, no draft made",
         c != 0 and "\"cs-2t\"" in o and not ideas_of(e.a)["i11"].get("draft"), (c, o[-300:]))
    f = e.file([{"layout": "full", "photos": [16]}, {"layout": "cs-4", "photos": [17, 18, 19, 20]}])
    c, o = e.ideas("draft", "Katie", "--idea", "i11", "--design", f)
    case("...and with full and cs-4 it is made", c == 0 and o.startswith("DRAFT:") and ideas_of(e.a)["i11"].get("draft", {}).get("design"), o[-300:])
    out = ask(e, """
import design
k = arrange.kit_by_name(sys.argv[1]); rows = arrange.sheet_rows(k)
def t(kind, parts):
    try:
        design.layout_state(kind, parts, rows); return 'ok'
    except ValueError as ex:
        return str(ex)
out = [t(design.CAROUSEL, [{'layout': 'cs-2t', 'photos': [1, 2]}]), t(design.CAROUSEL, [{'layout': 'full', 'photos': [1]}, {'layout': 'cs-4', 'photos': [2, 3, 4, 5]}]),
       t(design.STORIES, [{'layout': 'sg-4', 'photos': [1, 2, 3, 4]}]), t(design.STORIES, [{'layout': 'sg-2', 'photos': [1, 2]}])]""", e.a.name)
    case("the designer's fill by the Assistant (design.layout_state) goes by the same rule: cs-2t refused, full and cs-4 fine, stories fine (v41: but for strips)",
         isinstance(out, list) and "cs-2t" in out[0] and out[1:3] == ["ok", "ok"] and "sg-2" in out[3], out)


# ---------- Just added, and a single post idea on the calendar ----------

def standing(e):
    """The standing Single posts kit, with a numbered list of its own (three photos)."""
    c, o = snippet(e, "import single_posts; k = single_posts.standing_kit(make=True); print('KIT ' + str(k)); print('REC ' + str(single_posts.record_path(k)))")
    sk = Path([x for x in o.splitlines() if x.startswith("KIT ")][-1][4:])
    rp = Path([x for x in o.splitlines() if x.startswith("REC ")][-1][4:])
    (sk / ".kit").mkdir(parents=True, exist_ok=True)
    (sk / ".kit" / "sheet.json").write_text(json.dumps({"photos": [{"n": i, "file": "IMG_%04d.jpg" % i, "w": 1080, "h": 1350, "way": "tall"} for i in range(1, 4)]}), encoding="utf-8")
    return sk, rp


def single_ideas(sk, ideas):
    (sk / ".kit" / "single-ideas.json").write_text(json.dumps({"v": 1, "batches": [{"id": "b1", "at": "2026-12-07T09:00:00", "asked": "Anything", "ideas": ideas}]}), encoding="utf-8")


def set_cal(e, posts):
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [dict({"added": "2026-12-07T10:00:00", "by": "page"}, **p) for p in posts]}), encoding="utf-8")


def cal(e):
    return {c["id"]: c for c in js(e.studio / "calendar.json")["posts"]}


def state(e):
    return ask(e, "out = ideas.calendar_state()")


def check_single_on_calendar(work):
    group("a single post idea on the calendar ({\"sidea\": id}): drawn, and never a stop")
    e = fresh(work, "single")
    sk, rp = standing(e)
    single_ideas(sk, [
        {"id": "s1", "kind": "photos", "title": "A single reel idea", "why": WHY, "photos": ["p1", "p2"], "feel": "calm"},
        {"id": "s2", "kind": "talking", "title": "A talk", "why": WHY, "photos": []},
        {"id": "s3", "kind": "not-a-kind", "title": "An odd kind", "why": WHY, "photos": "junk"},
        {"id": "s4", "kind": "carousel", "title": "A removed one", "why": WHY, "photos": ["p1"], "removed": "2026-12-07T10:00:00"},
        {"id": "s5", "kind": "stories", "title": "An archived one", "why": WHY, "photos": ["p1"], "archived": "2026-12-07T10:00:00"}])
    set_cal(e, [{"id": "c1", "kit": str(sk), "sidea": "s1", "date": "2026-12-09"}, {"id": "c2", "kit": str(sk), "sidea": "s2", "date": "2026-12-10"},
                {"id": "c3", "kit": str(sk), "sidea": "s3", "date": "2026-12-11"}, {"id": "c4", "kit": str(sk), "sidea": "s4", "date": "2026-12-12"},
                {"id": "c5", "kit": str(sk), "sidea": "s5", "date": "2026-12-13"}, {"id": "c6", "kit": str(sk), "sidea": "s99", "date": "2026-12-14"},
                {"id": "c7", "kit": str(sk), "sidea": ["x"], "date": "2026-12-15"},
                {"id": "c8", "kit": str(e.a), "reel": "v1", "date": "2026-12-16"}])
    vd.reel_rec(e.a)
    st = state(e)
    by = {p["id"]: p for p in st.get("posts", [])}
    case("the ideas that are there are drawn; a removed one, a missing one and a broken one are left off; the rest of the calendar is still drawn",
         sorted(by) == ["c1", "c2", "c3", "c5", "c8"], (sorted(by), st.get("error")))
    c1 = by.get("c1", {})
    case("...as a draft to tap: its title, Reel, \"Draft\", opening /single-idea-open for its idea",
         c1.get("title") == "A single reel idea" and c1.get("short") == "Reel" and c1.get("stage") == "idea" and c1.get("words") == "Draft"
         and c1.get("open") == "/single-idea-open?id=s1" and c1.get("feel") == "calm", c1)
    case("...a talking one as a film card, an odd kind as a plain reel, never a path in any of them",
         by.get("c2", {}).get("film") is True and by.get("c3", {}).get("kind") == "photos" and str(e.work) not in json.dumps(st), (by.get("c2"), by.get("c3")))
    out = ask(e, "out = [list(ideas.set_posted('c1', True)), [p['stage'] for p in ideas.calendar_state()['posts'] if p['id'] == 'c1'], list(ideas.set_posted('c1', False)),"
                 " list(ideas.move('c1', '2026-12-20')), list(ideas.set_remind('c1', '09:00')), [[p['remind_on'], p['remind_time']] for p in ideas.calendar_state()['posts'] if p['id'] == 'c1']]")
    case("marked posted and back, moved to another day", isinstance(out, list) and out[0][0] and out[1] == ["posted"] and out[2][0] and out[3][0] and cal(e)["c1"]["date"] == "2026-12-20", out)
    case("(ours) a reminder set on it shows as set (it was always drawn as off)", isinstance(out, list) and out[4][0] and out[5] == [[True, "09:00"]], out)
    c, o = e.ideas("calendar")
    case("ideas.py calendar lists it", c == 0 and "A single reel idea" in o, o[-300:])
    c, o = e.ideas("off", "c2")
    case("ideas.py off takes it off the calendar", c == 0 and "c2" not in cal(e), o[-200:])

    group("(ours) a single post idea that was made is ONE post with its single post")
    e = fresh(work, "single-made")
    sk, rp = standing(e)
    single_ideas(sk, [{"id": "s1", "kind": "photos", "title": "Made from an idea", "why": WHY, "photos": ["p1", "p2"], "made": {"at": "2026-12-07T10:00:00", "post": "t1"}},
                      {"id": "s2", "kind": "photos", "title": "Made, its post gone", "why": WHY, "photos": ["p1"], "made": {"at": "2026-12-07T10:00:00", "post": "t-gone"}}])
    rp.write_text(json.dumps({"v": 1, "posts": [{"id": "t1", "kind": "photos", "reel": "v1", "name": "Made from an idea", "at": "2026-12-07T10:00:00"}]}), encoding="utf-8")
    vd.reel_rec(sk, made=True)
    set_cal(e, [{"id": "c1", "kit": str(sk), "sidea": "s1", "date": "2026-12-09"}, {"id": "c2", "kit": str(sk), "sidea": "s2", "date": "2026-12-11"}])
    st = state(e)
    by = {p["id"]: p for p in st.get("posts", [])}
    c1 = by.get("c1", {})
    case("its calendar post is its single post's reel, at that reel's real stage (made in CapCut: Ready), still under the idea's title",
         c1.get("reel") == "v1" and c1.get("stage") == "ready" and c1.get("words") == "Ready" and c1.get("title") == "Made from an idea"
         and c1.get("open") == "/single-idea-open?id=s1", c1 or st.get("error"))
    case("...one whose single post isn't there is still drawn as the idea's draft", by.get("c2", {}).get("stage") == "draft" and by.get("c2", {}).get("reel") is None, by.get("c2"))
    out = ask(e, "sk = Path(sys.argv[1]); a = ideas.day_picker_state(sk, reel='v1').get('already'); p, why = ideas.put_piece(sk, reel='v1', day='2026-12-15')\n"
                 "out = [a, p and p['id'], why, sorted(c['id'] for c in ideas.load_cal()['posts'])]", sk)
    case("\"Put it on your calendar?\" for that finished reel: it is already on (it used to go on a second time, on another day)",
         isinstance(out, list) and out[0] is True and out[1] == "c1" and out[3] == ["c1", "c2"], out)
    # its reel in the posting queue, ready, on the same day
    qid = "kit:single-posts-reel"
    iv.set_queue(e, [gp("Single posts", "green", 1, "2026-12-09", "calendar", qid, sk)])
    st = state(e)
    ids = sorted(p["id"] for p in st.get("posts", []))
    c1 = next((p for p in st.get("posts", []) if p["id"] == "c1"), {})
    case("its reel's piece in the posting queue is drawn as this one post, not as a second", ids == ["c1", "c2"] and c1.get("queue") == qid, (ids, c1.get("queue"), st.get("error")))
    out = ask(e, "out = list(ideas.move('c1', '2026-12-18'))")
    case("moved on the calendar: its queue piece follows to that day", isinstance(out, list) and out[0] and iv.queue_of(e)[qid].get("date") == "2026-12-18", (out, iv.queue_of(e)[qid]))
    out = ask(e, "out = list(ideas.set_posted('c1', True))")
    case("ticked posted on the calendar: its queue piece is posted too (one post, counted once)",
         isinstance(out, list) and out[0] and iv.queue_of(e)[qid].get("status") == "posted", (out, iv.queue_of(e)[qid].get("status")))
    out = ask(e, "import posting_queue as pq\nout = [[list(x) for x in ideas.posted_posts()], len([x for x in pq.load()['pieces'] if x.get('status') == 'posted'])]")
    case("...and the recap counts it once: through its queue piece, not a second time as a calendar post", out == [[], 1], out)


def check_just(work, port, chrome):
    group("Just added: Put them on my calendar answers with &just=<the calendar ids>; junk in the address is harmless")
    e = fresh(work, "just")
    weird = "Tom & <b>Jerry</b> $& $' at the “beach”"
    c, o = save(e, [dict(TREND_REEL, title=weird), {"kind": "Stories", "title": "Three frames, one morning", "why": WHY, "photos": [5, 6, 7]},
                    {"kind": "Carousel", "feel": "warm", "title": "A carousel to swipe", "why": WHY, "photos": [1, 2, 4, 8, 10],
                     "design": [{"layout": "full", "photos": [1]}, {"layout": "cs-4", "photos": [2, 4, 8, 10]}]},
                    {"kind": "Photo reel", "feel": "warm", "title": "Not picked", "why": WHY, "photos": [12, 13]}])
    sk, rp = standing(e)
    single_ideas(sk, [{"id": "s1", "kind": "photos", "title": "A single idea", "why": WHY, "photos": ["p1"]}])
    s = iv.Server(e, iv.free_port(port))
    s.start()
    base = "http://127.0.0.1:%d" % s.port
    try:
        code0, _, plain = s.http("GET", "/calendar")
        for i in ("i1", "i2"):
            s.http("POST", "/ideas", {"action": "pick", "kit": e.a.name, "id": i})
        code, j, _ = s.http("POST", "/ideas", {"action": "place", "kit": e.a.name, "how": "soon"})
        go = (j or {}).get("go") or ""
        q = parse_qs(urlsplit(go).query)
        just = (q.get("just") or [""])[0].split(",")
        mine = sorted(c["id"] for c in cal(e).values() if c.get("idea") in ("i1", "i2"))
        case("the answer's link opens the calendar with just=<the two new posts' calendar ids> (ids only)",
             code == 200 and j.get("placed") == 2 and sorted(just) == mine and len(mine) == 2 and all(x.startswith("c") and x[1:].isdigit() for x in just), (code, go))
        days = sorted(c["date"] for c in cal(e).values())
        case("...on days from tomorrow on, never Christmas Eve, Christmas or New Year's Day", all("2026-12-08" <= d and d[5:] not in ("12-24", "12-25", "01-01") for d in days), days)
        code, j2, _ = s.http("POST", "/ideas", {"action": "place", "kit": e.a.name, "how": "soon"})
        case("pressed again with nothing new picked: nothing placed, no just in the link", code == 200 and j2.get("placed") == 0 and "just=" not in (j2.get("go") or "") and len(cal(e)) == 2, j2)
        junk = "<script>window.PWNED=1</script>,\"'><img src=x onerror=window.PWNED=1>,c1"
        code0, _, plain = s.http("GET", "/calendar")
        code, _, b = s.http("GET", "/calendar?just=" + quote(junk) + "&said=" + quote("<b>x</b><script>window.PWNED=2</script>") + "&placed=1&kit=" + quote(e.a.name))
        case("junk in ?just= and ?said=: the page comes as ever, with none of the address in its HTML", code == 200 and b"PWNED" not in b and b"onerror" not in b and b == plain, (code, len(b), len(plain)))
        code, _, b = s.http("GET", "/calendar?just=" + ",".join("c%d" % i for i in range(1, 10001)))
        case("10,000 ids in ?just=: the page comes as ever", code == 200 and b == plain, (code, len(b)))
        code, _, b = s.http("GET", "/calendar")
        case("today's square: a soft colour besides the orange circle (.day.today's background)", b".day.today{outline:none;background:#FDEEE5}" in b, None)
        if chrome:
            chrome_part(work, e, s, base, go, just, weird, junk, sk)
    finally:
        s.stop()


def chrome_part(work, e, s, base, go, just, weird, junk, sk):
    import chrome_drive
    group("--chrome: Just added on the real calendar page")
    JA = ("(function(){ var l = document.querySelector('.ja-line'); return {line: l ? l.querySelector('span').textContent : null,"
          " bold: l ? [].map.call(l.querySelectorAll('b'), function(b){ return b.textContent; }) : [],"
          " kids: l ? l.querySelectorAll('span *:not(b)').length : 0,"
          " tags: [].map.call(document.querySelectorAll('.post.ja .jat'), function(t){ return t.textContent; }),"
          " taps: [].map.call(document.querySelectorAll('.post.ja .st'), function(t){ return t.textContent; }),"
          " days: document.querySelectorAll('.day.ja').length, just: new URLSearchParams(location.search).has('just'),"
          " pwned: window.PWNED || 0, scripts: document.querySelectorAll('.ja-line script, .ja-line img').length}; })()")
    with chrome_drive.Chrome(work=str(Path(work) / "chrome-profile"), size=(1280, 900)) as c:
        c.open(base + "/calendar")
        c.wait_for("document.querySelectorAll('.day').length > 20", 15)
        r = c.js("(function(){ var t = document.querySelector('.day.today'); return {today: !!t, bg: t ? getComputedStyle(t).backgroundColor : '',"
                 " dot: t ? getComputedStyle(t.querySelector('.n .d')).backgroundColor : '', ja: document.querySelectorAll('.ja-line, .ja, .jat').length,"
                 " k: t ? t.dataset.k : ''}; })()")
        case("a calendar with nothing just added: no line, no tag, no lit square", r.get("ja") == 0, r)
        case("today's square (Dec 7) has its soft background and its orange circle", r.get("today") and r.get("k") == "2026-12-07" and r.get("bg") == "rgb(253, 238, 229)"
             and r.get("dot") not in ("", "rgba(0, 0, 0, 0)"), r)
        c.open(base + go)
        c.wait_for("!!document.querySelector('.ja-line')", 15)
        r = c.js(JA)
        case("after Put them on my calendar: the line names both posts with their days, the odd title shown exactly as written (no HTML made of it, \"$&\" kept)",
             r.get("line") and weird in r["line"] and "Three frames, one morning" in r["line"] and r.get("kids") == 0 and sorted(r.get("bold") or []) == sorted([weird, "Three frames, one morning"])
             and r["line"].startswith("Just added to your calendar: ") and r["line"].endswith("Tap one to open your draft."), r)
        case("...both posts tagged Just added, \"Draft · Tap to open\", their day squares lit", r.get("tags") == ["Just added", "Just added"]
             and r.get("taps") == ["Draft · Tap to open"] * 2 and r.get("days") == 2, r)
        case("(ours) ...and just= is gone from the address", r.get("just") is False, r)
        c.js("window.CAL.refresh(true)")
        time.sleep(1.2)
        r = c.js(JA)
        case("the page's own refresh keeps the line and the tags", r.get("line") and len(r.get("tags") or []) == 2 and r.get("days") == 2, r)
        c.js("document.querySelector('.ja-line .x').click()")
        time.sleep(0.4)
        r = c.js(JA)
        case("Got it: the line, the tags and the lit squares go", r.get("line") is None and r.get("tags") == [] and r.get("days") == 0, r)
        c.js("window.CAL.refresh(true)")
        time.sleep(1.0)
        r = c.js(JA)
        case("...and stay gone through the next refresh", r.get("line") is None and r.get("tags") == [], r)
        c.reload()
        c.wait_for("document.querySelectorAll('.day').length > 20", 15)
        case("...and through a reload", c.js(JA).get("line") is None)
        # a link with just= alone (no placed, no kit): lit, and the address still cleaned
        c.open(base + "/calendar?just=" + quote(just[0]))
        c.wait_for("!!document.querySelector('.ja-line')", 15)
        r = c.js(JA)
        case("(ours) a link with just= alone lights its one post, and just= still leaves the address (a reload after Got it lit it again)",
             len(r.get("tags") or []) == 1 and r.get("just") is False and r["line"].endswith("Tap it to open your draft."), r)
        c.open(base + "/calendar?just=" + quote(junk.replace("c1", just[0])))
        c.wait_for("document.querySelectorAll('.day').length > 20", 15)
        time.sleep(0.6)
        r = c.js(JA)
        case("junk in ?just=: nothing of it runs or is drawn; the real id among it still lights its post", r.get("pwned") == 0 and r.get("scripts") == 0 and len(r.get("tags") or []) == 1, r)
        c.open(base + "/calendar?just=" + ",".join("c%d" % i for i in range(1, 10001)))
        c.wait_for("!!document.querySelector('.ja-line')", 20)
        r = c.js(JA)
        case("10,000 ids: the calendar draws, the two real posts lit", len(r.get("tags") or []) == 2 and r.get("days") == 2, r)

        group("--chrome: the shoot ideas page plays, swipes, and a tap on the picture never picks")
        c.open(base + "/shoot-ideas?kit=" + quote(e.a.name))
        c.wait_for("document.querySelectorAll('.idea').length >= 4", 15)
        r = c.js("(function(){ var all = [].slice.call(document.querySelectorAll('#ideas .idea, .idea')); var by = {};"
                 " all.forEach(function(el){ var t = el.querySelector('h3').textContent; by[t] = {rp: !!el.querySelector('.rp'), car: !!el.querySelector('.car'),"
                 " cnote: !!el.querySelector('.cnote'), os: el.querySelector('.os') ? el.querySelector('.os').textContent : null, tr: el.querySelector('.tag.tr') ? el.querySelector('.tag.tr').textContent : null,"
                 " snd: el.querySelector('.snd2') ? el.querySelector('.snd2').textContent : null, see: !!el.querySelector('.see'), slides: el.querySelectorAll('.car .sl').length,"
                 " cap: el.querySelector('.rp .cap') ? el.querySelector('.rp .cap').textContent : null, html: el.querySelectorAll('h3 *').length}; }); return by; })()")
        t = r.get(weird, {})
        case("a reel with text: plays in its picture, shows Trend, \"On screen\" with its three lines, its song tip, and its first line before it plays",
             t.get("rp") and t.get("tr") == "Trend: Lately on my SD card" and t.get("os") and "first line" in t["os"] and "last" in t["os"] and t.get("snd", "").endswith("any upbeat song.")
             and t.get("cap") == "first line" and not t.get("see") and t.get("html") == 0, t)
        cz = r.get("A carousel to swipe", {})
        # v41: a carousel's card shows its design drawn slide by slide (tests/v41_ideas_check.py --chrome, on a post kit with
        # real pictures); while that isn't drawn (this pretend kit has no picture files) it swipes its photos in order, one a slide
        case("a carousel swipes (v41: its 5 photos in order while its design isn't drawn), with the italic note and no Example photos",
             cz.get("car") and cz.get("slides") == 5 and cz.get("cnote") and not cz.get("see") and not cz.get("os"), cz)
        np = r.get("Not picked", {})
        case("an idea with no text, trend or song tip shows none of them", np.get("rp") and np.get("os") is None and np.get("tr") is None and np.get("snd") is None, np)
        c.js("(function(){ var el = [].slice.call(document.querySelectorAll('.idea')).filter(function(x){ return x.querySelector('h3').textContent === 'Not picked'; })[0]; el.querySelector('.rp').click(); })()")
        time.sleep(0.9)
        picked = ideas_of(e.a)["i4"]["picked"]
        playing = c.js("(function(){ var el = [].slice.call(document.querySelectorAll('.idea')).filter(function(x){ return x.querySelector('h3').textContent === 'Not picked'; })[0]; return el.querySelector('.pp').textContent; })()")
        case("a tap on the picture plays it and never picks the idea", picked is False and playing == "❚❚", (picked, playing))
        c.js("(function(){ var el = [].slice.call(document.querySelectorAll('.idea')).filter(function(x){ return x.querySelector('h3').textContent === 'Not picked'; })[0]; el.querySelector('h3').click(); })()")
        c.wait_for("true", 1)
        t0 = time.time()
        while time.time() - t0 < 5 and not ideas_of(e.a)["i4"]["picked"]:
            time.sleep(0.1)
        case("a tap on its words picks it", ideas_of(e.a)["i4"]["picked"] is True)

        group("--chrome: a single post idea on the calendar")
        set_cal(e, [{"id": "c50", "kit": str(sk), "sidea": "s1", "date": "2026-12-10"}])
        c.open(base + "/calendar?just=c50&placed=1&kit=" + quote(sk.name))
        c.wait_for("!!document.querySelector('.ja-line')", 15)
        r = c.js(JA)
        case("it is drawn, named on the Just added line, tagged and lit", r.get("bold") == ["A single idea"] and r.get("tags") == ["Just added"] and r.get("days") == 1, r)


# ---------- days ----------

def check_days(work):
    group("days: never Christmas Eve, Christmas or New Year's Day, tomorrow at the earliest (ideas.QUIET_DAYS decides, in one place)")
    e = fresh(work, "days")
    many = [{"kind": "Stories", "title": "Idea number %d of many" % i, "why": WHY, "photos": [i]} for i in range(1, 13)]
    c, o = save(e, many)
    for i in range(1, 13):
        e.ideas("pick", "Katie", "i%d" % i)
    out = ask(e, """
import datetime
k = arrange.kit_by_name(sys.argv[1])
placed, words = ideas.place(k, 'spread')
days = sorted(d.isoformat() for _, d in placed)
taken = {(datetime.date(2026, 12, 20) + datetime.timedelta(days=i)).isoformat() for i in range(0, 4)}
nf = [ideas.next_free_day(taken | set(days), start=datetime.date(2026, 12, 24)).isoformat(), ideas.next_free_day(set(), start=datetime.date(2026, 12, 25)).isoformat(),
      ideas.next_free_day(set(), start=datetime.date(2027, 1, 1)).isoformat(), ideas.next_free_day(set()).isoformat()]
out = {'days': days, 'nf': nf, 'quiet': list(ideas.QUIET_DAYS)}""", e.a.name)
    days = out.get("days") or []
    case("12 ideas spread from Dec 7: 12 days, all after today, none on Dec 24, Dec 25 or Jan 1, no day twice",
         len(days) == 12 and len(set(days)) == 12 and all(d > "2026-12-07" and d[5:] not in ("12-24", "12-25", "01-01") for d in days), out)
    nf = out.get("nf") or []
    case("the first free day never lands on one of them either (asked from Dec 24, Dec 25 and Jan 1), and is tomorrow at the earliest",
         len(nf) == 4 and nf[0][5:] not in ("12-24", "12-25") and nf[1] == "2026-12-26" and nf[2] == "2027-01-02" and nf[3] == "2026-12-08", nf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9840)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true")
    a = ap.parse_args()
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="v40-ideas-"))
    if a.work:
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    import traceback
    try:
        for fn, args in ((check_fields, (work, a.port)), (check_fill, (work,)), (check_layouts, (work,)), (check_single_on_calendar, (work,)),
                         (check_just, (work, a.port + 20, a.chrome)), (check_days, (work,))):
            try:
                fn(*args)
            except Exception as x:  # noqa: BLE001
                traceback.print_exc()
                case(fn.__name__ + " ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    bad = [n for n, ok in iv.RESULTS if not ok]
    print("\n%d of %d passed." % (len(iv.RESULTS) - len(bad), len(iv.RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
