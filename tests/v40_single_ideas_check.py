#!/usr/bin/env python3
"""Ideas for a single post, as Nicole's v40 rebuilt it (single_ideas.py, single_posts.py, library_page.py), and the
faults we fixed underneath it.

    python3 tests/v40_single_ideas_check.py [--port 9470] [--chrome] [--work <a folder under /private/tmp>]

On a pretend library (tests/vault_reel_check.py's world: two shoots with photos, footage and clips, a third, the
library's own store), a scratch STUDIO_HOME and a page server of this test's own. Never the real ~/.studio, never
/Volumes, never ports 8790 to 8799.

Without a browser:
  * the little page a calendar tap opens no longer carries a `say` the PC check reads as the Mac's speaking command;
  * `single_ideas.py save`: an idea's feel, trend, song tip and text on screen are kept; text on a carousel, a Photo
    reel's text with no trend, a line on a photo the idea doesn't have, a carousel layout that isn't full or cs-4 and
    a title given before are refused in plain words; `show` and `unmade` print the states;
  * /single-ideas-state: everything the Assistant saved reaches the page as data (text), a clip by its id, never a path;
  * the routes: another website (Origin, Sec-Fetch-Site, Host) is refused; a body with an extra field, a path for an
    id or a wrong state is refused; /single-idea-open takes an id only;
  * the three dots (POST /single-ideas {action: "set"}): archived, back, removed on a single idea and on a post kit
    idea (kit_hidden; the post kit's own record untouched); the version before kept; nothing deleted; OURS: a press
    that changes nothing writes nothing, and a key that names no idea makes nothing;
  * a record version 20 made (no feel, no words, "removed" its way) still reads; a damaged one is set aside, not lost;
  * Put them on my calendar: free days from tomorrow at their rhythm, never Dec 25, no day shared, a post already on
    the calendar not added twice; OURS: an id given twice in one ask is placed once;
  * THE ONE NICOLE ASKED US TO TEST: Make this on a single post idea carries its text on screen into the new reel,
    each line on the right photos (by the kit's own numbers, each a hard link of the library's photo) and the right
    clip (this reel's own moment, the library clip's seconds); its marks too; the reel page's own check takes the
    text as saved; OURS: lines that overlap sit on rows of their own; Make this pressed twice (at once, and again
    later) makes one single post.
With --chrome, the real page in a hidden Chrome: a card with one photo, a card with a clip and photos, and a card whose
clip's video is gone each play to their end and go back to the start with no page error; a tap on the picture never
picks; the circle and the words do, and the bar says Put it on my calendar; the three dots archive an idea; a markup-looking title is drawn as text; the little
page a calendar tap opens makes ONE single post however often it is opened.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac (the
pretend photos are drawn with sips, the clips with the Mac's video tools); elsewhere SKIP, exit 0.
"""
import argparse
import subprocess
import concurrent.futures
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402
import vault_reel_check as vr  # noqa: E402
from vault_core_check import A, B, case, group  # noqa: E402

WHY = "A quiet minute before the light went. It shows how they work with people, which is who they want to book."
TODAY = "2026-12-22"          # so the first free days run into Christmas
CLIP_A = "c:%s:m1-aaaaaa" % A
CLIP_B = "c:%s:m1-cccccc" % B
MARKUP = "How the beach <b>came</b> together"


def skip(line):
    print("SKIP  " + line, flush=True)


def part(name, fn, *args):
    """One part of the test: a part that stops half way is a FAIL of its own, and the parts after it still run."""
    group(name)
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        case(name + ": ran to its end", False, "%s: %s" % (e.__class__.__name__, str(e)[:300]))
        return None


def no_path(obj):
    return not re.search(r"/private/|/Users/|/Volumes/|[A-Za-z]:\\\\|\.kit/", json.dumps(obj, ensure_ascii=False))


def js(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def standing(s):
    for d in sorted(s.content.iterdir()):
        try:
            if js(d / ".kit" / "kit.json").get("singles") is True:
                return d
        except (OSError, ValueError):
            pass
    return None


def posts_of(kit):
    try:
        return js(kit / ".kit" / "single-posts.json").get("posts") or []
    except (OSError, ValueError):
        return []


def record(kit):
    return js(kit / ".kit" / "single-ideas.json")


def idea(kit, iid):
    return next(x for b in record(kit)["batches"] for x in b["ideas"] if x["id"] == iid)


def done(s, tray, seconds=120):
    return s.wait(lambda: (lambda x: x if x and x.get("state") in ("done", "stopped", "taken", "none") else None)(
        s.get("/box-status?tray=" + quote(tray))[1]), seconds)


def save(s, ideas, asked="Anything"):
    s.files = getattr(s, "files", 0) + 1
    f = s.work / ("batch%02d.json" % s.files)
    f.write_text(json.dumps({"asked": asked, "ideas": ideas}, ensure_ascii=False), encoding="utf-8")
    return s.cmd("single_ideas.py", "save", "--file", str(f))


# ---------- 0. the page's own source ----------

def check_source(scripts):
    sys.path.insert(0, str(scripts))
    import single_ideas as I
    page = I._open_page("s12")
    case("OURS: the little page a calendar tap opens has no `say` (the PC check read it as the Mac's speaking command)",
         "'say'" not in page and " say " not in page and "getElementById('told')" in page and "id='told'" in page, re.findall(r".{20}say.{20}", page)[:3])
    case("... and it takes an id only: anything else leaves it empty, so the page goes back to the calendar",
         "data-id='s12'" in page and "data-id=''" in I._open_page("../../etc") and "data-id=''" in I._open_page("\"><script>alert(1)</script>")
         and "<script>alert" not in I._open_page("\"><script>alert(1)</script>"))
    src = (Path(scripts) / "single_ideas.py").read_text(encoding="utf-8")
    case("her black-card fix is in: the picture placeholder is `filmpic`, never the kind tag's `film`", "class=\"filmpic\"" in src and ".filmpic{" in src)
    case("the card's words reach the page through esc() or textContent, never as markup",
         "${esc(x.title)}" in src and "${esc(x.why)}" in src and "${esc(x.sound)}" in src and "${esc(x.feel)}" in src and "esc(t)" in src and "sp.textContent = words" in src)


# ---------- 1. saving ----------

def check_save(s, d):
    pa = [p["id"] for p in d["photos"] if p["key"] == A]
    pb = [p["id"] for p in d["photos"] if p["key"] == B]
    s.pa, s.pb = pa, pb
    base = {"kind": "Photo reel", "title": "x", "why": WHY, "photos": pa[:3]}
    for name, more, want in (
            ("text on a carousel", {"kind": "Carousel", "title": "No words here", "words": [{"text": "hello", "on": pa[0]}]}, "carousel"),
            ("a Photo reel's text with no trend", {"title": "Plain reel", "words": [{"text": "hello", "on": pa[0]}]}, "trend"),
            ("a line on a photo the idea doesn't have", {"title": "Wrong photo", "trend": "the slow reveal", "words": [{"text": "hello", "on": pb[0]}]}, "photos of this idea"),
            ("a line that ends before it starts", {"title": "Backwards", "trend": "the slow reveal", "words": [{"text": "hello", "on": pa[2], "to": pa[0]}]}, "in its order"),
            ("a carousel laid out two side by side", {"kind": "Carousel", "title": "Side by side", "photos": pa[:2], "design": [{"layout": "cs-2t", "photos": pa[:2]}]}, "design"),
            ("a caption field", {"title": "With a caption", "caption": "so blessed"}, "no caption")):
        code, out = save(s, [dict(base, **more)])
        case("save refuses %s, in plain words, and saves nothing" % name, code == 1 and "STOP" in out and want in out and "Nothing was saved" in out, out[-300:])
    kit = standing(s)
    case("... nothing was saved by the refused asks", kit is None or not (kit / ".kit" / "single-ideas.json").exists())
    batch = [
        {"kind": "Behind the scenes reel", "title": MARKUP, "why": WHY, "photos": [CLIP_A, pa[0] + "+", pa[1], pa[2]],
         "feel": "Slow and dreamy", "sound": "Something soft, with room in it.",
         "words": [{"text": "the plan", "on": CLIP_A}, {"text": "what we got", "on": pa[0], "to": pa[2]}, {"text": "this one", "on": pa[1]}]},
        {"kind": "B-roll reel", "title": "Just the waves", "why": WHY, "photos": [CLIP_A], "words": [{"text": "listen", "on": CLIP_A}]},
        {"kind": "Photo reel", "title": "Wait for it", "why": WHY, "photos": pa[:3], "trend": "the slow reveal",
         "words": [{"text": "wait for it", "on": pa[0], "to": pa[1]}, {"text": "there", "on": pa[2]}]},
        {"kind": "Stories", "title": "A day of it", "why": WHY, "photos": pb[:2], "words": [{"text": "morning", "on": pb[0]}]},
        {"kind": "Carousel", "title": "Ten frames", "why": WHY, "photos": pb[:3]},
        {"kind": "Photo reel", "title": "One frame", "why": WHY, "photos": [pa[3]], "trend": "one photo, one line", "words": [{"text": "just this", "on": pa[3]}]},
        {"kind": "Behind the scenes reel", "title": "Walking in", "why": WHY, "photos": [CLIP_B, pb[0]], "words": [{"text": "before", "on": CLIP_B}, {"text": "after all", "on": pb[0]}]},
        {"kind": "Photo reel", "title": "Plain and clean", "why": WHY, "photos": pa[4:7]},
    ]
    code, out = save(s, batch)
    case("a batch of eight ideas is saved (feel, trend, song tip, text on screen)", code == 0 and "SAVED: 8 ideas" in out, out[-400:])
    kit = standing(s)
    if kit is None:
        case("the standing Single posts kit is there", False)
        return None
    x = idea(kit, "s1")
    case("... the record keeps the text by its places in the idea's order, the feel and the song tip; photos are library ids, never a path",
         x["words"] == [{"text": "the plan", "a": 0, "b": 0}, {"text": "what we got", "a": 1, "b": 3}, {"text": "this one", "a": 2, "b": 2}]
         and x["feel"] == "Slow and dreamy" and x["sound"].startswith("Something soft") and x["photos"] == [CLIP_A, pa[0], pa[1], pa[2]]
         and x["marks"] == {pa[0]: "+"} and no_path(record(kit)), x)
    code, out = save(s, [dict(base, title="just the WAVES")])
    case("a title given before is refused (never the same idea again)", code == 1 and "was given already" in out, out[-200:])
    return kit


def check_show(s, kit):
    code, out = s.cmd("single_ideas.py", "show")
    case("show lists every idea with its id, kind and state", code == 0 and "s1  Behind the scenes reel: " + MARKUP + "  [not made]" in out and "s8  Photo reel: Plain and clean  [not made]" in out, out[-600:])
    code, out = s.cmd("single_ideas.py", "unmade")
    case("unmade lists the post kit ideas never made (and leaves out the one with a draft)", code == 0 and "1 post kit ideas not made yet" in out and "Low sun on the farm" in out and "Already drafted" not in out, out)


# ---------- 2. what the page is handed ----------

def check_state(s, kit):
    code, st, raw = s.get("/single-ideas-state")
    ids = [x["id"] for x in st["newest"]["ideas"]]
    case("GET /single-ideas-state: the eight newest ideas, in order", code == 200 and st["ok"] and ids == ["s%d" % i for i in range(1, 9)], ids)
    x = st["newest"]["ideas"][0]
    case("everything the Assistant saved is data: the title with its < and > as it was typed, the why, feel, song tip and text",
         x["title"] == MARKUP and x["why"] == WHY and x["feel"] == "Slow and dreamy" and x["trend"] == "" and x["sound"].startswith("Something soft")
         and [w["text"] for w in x["words"]] == ["the plan", "what we got", "this one"], x)
    case("a clip is named by its id (shoot and moment), with its still's address and its seconds; a photo by an address",
         x["items"][0] == {"clip": 1, "vc": "%s:m1-aaaaaa" % A, "s": 1.0, "e": 4.0, "st": "/reel-vault-still?kit=%s&from=%s&id=m1-aaaaaa" % (quote(s.vault().name), quote(A))}
         and all(i["u"].startswith("/kit-photo?kit=") for i in x["items"][1:]) and x["items"][1]["m"] == "+", x["items"])
    case("no path anywhere in the state", no_path(st), raw[:300])
    car = next(y for y in st["newest"]["ideas"] if y["id"] == "s5")
    case("a carousel has its slides to swipe; a reel has none", car["slides"] and len(car["slides"]) == 3 and x["slides"] is None, car["slides"])
    k = st["kitideas"]
    # v42 (Nicole, Dec 15): the single post ideas page no longer lists post kit ideas (they stay on their post kit)
    case("v42: Ideas you haven't made yet no longer carries post kit ideas (they stay on their post kit's own page)",
         k == [] and st["kitarchived"] == [], k)
    code, _j, raw = s.get("/single-ideas")
    page = raw.decode("utf-8", "replace")
    case("GET /single-ideas: the page, with her v40 words, and the saved title nowhere as markup",
         code == 200 and "Put them on my calendar" in page and "On screen, something like" in page and "<b>came</b>" not in page.split("id='si-data'")[0]
         and "<b>came<\\/b>" in page, code)


# ---------- 3. the routes ----------

def check_routes(s, kit):
    before = (kit / ".kit" / "single-ideas.json").read_bytes()
    ok = {"action": "set", "id": "s8", "to": "archived"}
    code, j = s.post("/single-ideas", ok, origin="http://evil.example")
    case("POST /single-ideas from another website is refused (403)", code == 403, (code, j))
    code, j = s.post("/single-ideas", ok, more={"Sec-Fetch-Site": "cross-site"})
    case("... and a cross-site press the browser itself marks (403)", code == 403, (code, j))
    code, j = s.post("/single-ideas", ok, more={"Host": "evil.example"})
    case("... and one addressed to another name (403)", code == 403, (code, j))
    for name, body in (("an extra field", dict(ok, more=1)), ("a path for an id", dict(ok, id="../../etc/passwd")), ("a state that isn't one", dict(ok, to="deleted")),
                       ("a kit key with a slash in its folder", dict(ok, id="k:a/b/i1")), ("place with a path", {"action": "place", "ids": ["s1", "/etc"]}),
                       ("place with nothing", {"action": "place", "ids": []}), ("make with a kit key", {"action": "make", "id": "k:%s/i1" % B})):
        code, j = s.post("/single-ideas", body)
        case("a body with %s is refused (400)" % name, code == 400 and j and j["ok"] is False, (code, j))
    case("nothing was written by the refused asks", (kit / ".kit" / "single-ideas.json").read_bytes() == before)
    code, _j, _raw = s.get("/single-idea-open?id=s8", headers={"Sec-Fetch-Site": "cross-site"})
    case("GET /single-idea-open from another website is refused (403)", code == 403, code)
    code, _j, _raw = s.get("/single-idea-open?id=s8", headers={"Host": "evil.example"})
    case("... and addressed to another name (403)", code == 403, code)
    code, _j, raw = s.get("/single-idea-open?id=" + quote("\"><script>alert(1)</script>"))
    case("GET /single-idea-open takes an id only: anything else is left out of the page", code == 200 and b"data-id=''" in raw and b"alert(1)" not in raw, raw[:200])
    case("... and merely opening pages has made no single post", not posts_of(kit))


# ---------- 4. the three dots ----------

def check_set(s, kit):
    p = kit / ".kit" / "single-ideas.json"
    prev = kit / ".kit" / "single-ideas.prev.json"

    def setto(key, to):
        return s.post("/single-ideas", {"action": "set", "id": key, "to": to})
    was = p.read_bytes()
    code, j = setto("s8", "archived")
    st = s.get("/single-ideas-state")[1]
    case("Archive: the idea is archived in the record (a time), out of the newest ideas, under Archived ideas",
         code == 200 and j["ok"] and idea(kit, "s8").get("archived") and "s8" not in [x["id"] for x in st["newest"]["ideas"]] and [x["id"] for x in st["archived"]] == ["s8"], (code, j))
    case("... the version before is kept beside the record, whole", prev.exists() and prev.read_bytes() == was)
    case("... nothing is deleted: all eight ideas are still in the record", len(record(kit)["batches"][0]["ideas"]) == 8)
    first, pv = p.read_bytes(), prev.read_bytes()
    time.sleep(1.1)                 # the record's times are to the second
    code, j = setto("s8", "archived")
    case("OURS: Archive pressed again changes nothing: the record and the version before are byte for byte what they were",
         code == 200 and j["ok"] and p.read_bytes() == first and prev.read_bytes() == pv, idea(kit, "s8"))
    code, out = s.cmd("single_ideas.py", "show")
    case("show marks it archived, so it is never given again", "s8  Photo reel: Plain and clean  [archived]" in out, out[-300:])
    code, j = setto("s8", "removed")
    x = idea(kit, "s8")
    st = s.get("/single-ideas-state")[1]
    case("Remove: removed (a time), no longer archived, on no list of the page, still in the record",
         code == 200 and x.get("removed") and not x.get("archived") and "s8" not in json.dumps([st["newest"], st["older"], st["archived"], st["made"]]), x)
    first = p.read_bytes()
    time.sleep(1.1)
    code, j = setto("s8", "removed")
    case("OURS: Remove pressed again writes nothing", code == 200 and p.read_bytes() == first)
    code, out = s.cmd("single_ideas.py", "show")
    case("show marks it removed", "Plain and clean  [removed]" in out, out[-300:])
    code, j = setto("s8", "back")
    x = idea(kit, "s8")
    case("Undo (back): neither removed nor archived, among the newest ideas again", code == 200 and not x.get("removed") and not x.get("archived")
         and "s8" in [y["id"] for y in s.get("/single-ideas-state")[1]["newest"]["ideas"]], x)
    first = p.read_bytes()
    code, j = setto("s8", "back")
    case("OURS: back on an idea that is already back writes nothing", code == 200 and p.read_bytes() == first)
    code, j = setto("s999", "archived")
    case("an id that names no idea: 404, nothing written", code == 404 and p.read_bytes() == first, (code, j))
    # a post kit idea, hidden here only
    key = "k:%s/i1" % B
    theirs = (s.content / B / ".kit" / "ideas.json").read_bytes()
    code, j = setto(key, "archived")
    rec = record(kit)
    st = s.get("/single-ideas-state")[1]
    case("a post kit idea archived here: kit_hidden in the Single posts record (v42: not listed on this page either way)",
         code == 200 and rec.get("kit_hidden", {}).get(key, {}).get("state") == "archived" and not st["kitideas"] and st["kitarchived"] == [], rec.get("kit_hidden"))   # v42: no post kit ideas listed here
    case("... its own post kit's record is byte for byte unchanged", (s.content / B / ".kit" / "ideas.json").read_bytes() == theirs)
    first = p.read_bytes()
    time.sleep(1.1)
    code, j = setto(key, "archived")
    case("OURS: the same press again writes nothing", code == 200 and p.read_bytes() == first)
    code, out = s.cmd("single_ideas.py", "unmade")
    case("unmade still lists it, marked archived by them, so the chat never gives it again", "Low sun on the farm  [archived by them on the page]" in out, out)
    code, j = setto(key, "back")
    case("Bring it back: off kit_hidden (v42: post kit ideas are not listed on this page)", code == 200 and key not in record(kit).get("kit_hidden", {}) and s.get("/single-ideas-state")[1]["kitideas"] == [])
    first = p.read_bytes()
    code, j = setto("k:%s/nope" % B, "removed")
    case("a key that names no post kit idea: 404, nothing written", code == 404 and p.read_bytes() == first, (code, j))
    code, j = setto("k:%s/i2" % B, "removed")
    case("... nor one that has its draft already (it isn't on this page)", code == 404 and p.read_bytes() == first, (code, j))


def check_no_kit_made(s):
    """OURS: before there is a Single posts kit at all, a press on a key that names nothing makes nothing."""
    if standing(s) is not None:
        skip("the Single posts kit is there already: the 'makes nothing' press can't be shown")
        return
    code, j = s.post("/single-ideas", {"action": "set", "id": "k:%s/nope" % B, "to": "archived"})
    case("OURS: a press on a key that names no idea is refused (404) and makes no Single posts kit for it", code == 404 and standing(s) is None, (code, j, standing(s)))


def check_older_records(s, kit):
    sys.path.insert(0, str(core.SCRIPTS))
    p = kit / ".kit" / "single-ideas.json"
    keep = p.read_bytes()
    keep_prev = (kit / ".kit" / "single-ideas.prev.json").read_bytes()
    try:
        v20 = {"v": 1, "batches": [{"id": "b1", "at": "2026-12-07T09:00:00", "asked": "Anything", "ideas": [
            {"id": "s1", "kind": "photos", "title": "Made in version 20", "why": "The light.", "photos": [s.pa[0], s.pa[1]], "marks": {s.pa[0]: "+"}},
            {"id": "s2", "kind": "carousel", "title": "Removed in version 20", "why": "The light.", "photos": [s.pb[0]], "removed": "2026-12-07T09:30:00"}]}]}
        p.write_text(json.dumps(v20), encoding="utf-8")
        code, st, _raw = s.get("/single-ideas-state")
        x = (st.get("newest") or {}).get("ideas") or [{}]
        case("a record version 20 made (no feel, no text, no kit_hidden) reads: its idea shows, its removed one doesn't",
             code == 200 and [y["title"] for y in x] == ["Made in version 20"] and x[0]["words"] == [] and x[0]["feel"] == "" and st["archived"] == [] and x[0]["items"][0]["m"] == "+", st)
        code, j = s.post("/single-ideas", {"action": "set", "id": "s1", "to": "archived"})
        case("... and its three dots work on it", code == 200 and idea(kit, "s1").get("archived"))
        good = p.read_bytes()
        p.write_text("{ this is not a record", encoding="utf-8")
        code, st, _raw = s.get("/single-ideas-state")
        aside = [f.name for f in (kit / ".kit").iterdir() if f.name.startswith("single-ideas.damaged-")]
        case("a damaged record is set aside whole (never deleted) and the version before is used: the page still opens",
             code == 200 and st["ok"] and aside and [y["title"] for y in (st.get("newest") or {}).get("ideas") or []] == ["Made in version 20"], (code, aside))
        del good
    finally:
        for f in (kit / ".kit").iterdir():
            if f.name.startswith("single-ideas.damaged-"):
                f.unlink()                     # the test's own damaged file
        p.write_bytes(keep)
        (kit / ".kit" / "single-ideas.prev.json").write_bytes(keep_prev)


# ---------- 5. on the calendar ----------

def check_place(s, kit):
    cal = s.studio / "calendar.json"
    case("(no calendar yet)", not cal.exists() or not js(cal).get("posts"))
    code, j = s.post("/single-ideas", {"action": "place", "ids": ["s4", "s5", "s4"]})
    posts = js(cal)["posts"] if cal.exists() else []
    case("OURS: an id given twice in one ask is placed once: two ideas, two calendar posts",
         code == 200 and j["ok"] and j["placed"] == 2 and [c["sidea"] for c in posts] == ["s4", "s5"], (j, posts))
    case("free days from tomorrow at their rhythm (every other day with none set): Dec 23, then past Christmas Day to Dec 26",
         [c["date"] for c in posts] == ["2026-12-23", "2026-12-26"], [c["date"] for c in posts])
    case("the calendar post names the idea by its id (sidea) and the Single posts kit", all(c.get("by") == "page" and Path(c["kit"]).name == kit.name for c in posts), posts)
    go = j.get("go") or ""
    case("the answer leads to the calendar with them lit up (Just added)", go.startswith("/calendar?kit=" + quote(kit.name)) and "&placed=2" in go and "&just=" + quote(",".join(c["id"] for c in posts)) in go and no_path(go), go)
    was = cal.read_bytes()
    code, j = s.post("/single-ideas", {"action": "place", "ids": ["s4", "s5"]})
    case("a post already on the calendar is not added twice: nothing placed, the calendar byte for byte as it was", code == 200 and j["placed"] == 0 and cal.read_bytes() == was, j)
    code, j = s.post("/single-ideas", {"action": "place", "ids": ["s6", "s3", "s999"]})
    posts = js(cal)["posts"]
    days = [c["date"] for c in posts]
    case("two more go on free days after tomorrow: no day is shared, none is Christmas Day, an id that names nothing is left out",
         j["placed"] == 2 and len(posts) == 4 and len(set(days)) == 4 and "2026-12-25" not in days and min(days) >= "2026-12-23", days)
    st = s.get("/single-ideas-state")[1]
    on = {x["id"]: x["cal"] for x in st["newest"]["ideas"] if x["cal"]}
    case("the page shows each as on the calendar, with its day in words", set(on) == {"s3", "s4", "s5", "s6"} and on["s4"]["day"] == "Wed Dec 23", on)
    code, cs, _raw = s.get("/calendar-state")
    if code == 200 and isinstance(cs, dict):
        flat = json.dumps(cs)
        case("the calendar draws them, each opening /single-idea-open by its id", "/single-idea-open?id=s4" in flat and "A day of it" in flat and no_path(cs), flat[:300])
    else:
        skip("the calendar's own state route isn't at /calendar-state here (another lane's): not looked at")


# ---------- 6. Make this, with its text ----------

def kit_file(kit, n):
    row = next(x for x in js(kit / ".kit" / "sheet.json")["photos"] if x["n"] == n)
    return kit / "Photos" / Path(row["file"]).name


def lib_file(s, pid):
    row = next(x for x in s.rows() if x["n"] == int(pid[1:]))
    f = Path(row["file"])
    return f if f.is_absolute() else s.content / row["kit"] / "Photos" / f.name


def same_file(a, b):
    try:
        x, y = os.stat(a), os.stat(b)
        return x.st_ino == y.st_ino and x.st_dev == y.st_dev
    except OSError:
        return False


def make(s, iid):
    code, j = s.post("/single-ideas", {"action": "make", "id": iid})
    if code != 200 or not j or not j.get("ok") or not j.get("tray"):
        return code, j, None
    return code, j, done(s, j["tray"])


def check_make(s, kit):
    sys.path.insert(0, str(core.SCRIPTS))
    pa = s.pa
    n0 = len(posts_of(kit))
    code, j, st = make(s, "s1")
    case("Make this on the behind the scenes idea: the library's own Make, followed to the new reel's page",
         code == 200 and st and st["state"] == "done" and st.get("go", "").startswith("/reel.html?kit=" + quote(kit.name)) and "kind=bts" in st["go"], (code, j, st))
    posts = posts_of(kit)
    case("one single post was made, a behind the scenes reel, from the idea's library photos and clip", len(posts) == n0 + 1 and posts[-1]["kind"] == "bts"
         and posts[-1].get("reel") and set(posts[-1].get("from_library") or []) == {CLIP_A, pa[0], pa[1], pa[2]}, posts[-1:])
    rec = js(kit / ".kit" / "reel-page.json")
    saved = rec.get("saved") or {}
    tx = saved.get("texts") or {}
    lines = {ln["t"]: ln for ln in tx.get("lines") or []}
    picks = saved.get("picks") or []
    nums = [x["n"] for x in picks]
    case("the reel's photos are the idea's, in its order, each a hard link of the library's own photo, with the idea's Longer mark",
         len(nums) == 3 and all(same_file(kit_file(kit, n), lib_file(s, pid)) for n, pid in zip(nums, pa[:3])) and [x["h"] for x in picks] == ["+", "", ""], picks)
    case("NICOLE'S ASK: the idea's text on screen is in the new reel, all three lines", sorted(lines) == ["the plan", "this one", "what we got"], tx)
    if len(lines) == 3 and len(nums) == 3:
        case("... 'what we got' sits on the idea's first photo through its third (by this kit's own numbers)",
             lines["what we got"]["from"] == "p:%d" % nums[0] and lines["what we got"]["to"] == "p:%d" % nums[2], lines["what we got"])
        case("... 'this one' sits on its second photo only", lines["this one"]["from"] == lines["this one"]["to"] == "p:%d" % nums[1], lines["this one"])
        mom = {m["id"]: m for m in rec.get("moments") or []}
        cl = lines["the plan"]
        m = mom.get(cl["from"][2:]) if cl["from"].startswith("c:") else None
        case("... 'the plan' sits on the clip: this reel's own clip, on the linked video, with the library clip's seconds (1.0 to 4.0)",
             m is not None and cl["to"] == cl["from"] and m["start"] == 1.0 and m["end"] == 4.0 and Path(m["video"]).name in posts[-1]["videos"], (cl, mom))
        case("OURS: the two lines that overlap ('what we got' over photos 1 to 3, 'this one' on photo 2) sit on rows of their own; the clip's line stays on the top row",
             lines["what we got"]["r"] != lines["this one"]["r"] and lines["what we got"]["r"] == 0 and lines["the plan"]["r"] == 0, [(k, v["r"]) for k, v in lines.items()])
    case("... placed where her page starts text (middle, near the top), in the Clean font", (tx.get("x"), tx.get("y"), tx.get("size"), tx.get("font")) == (0.5, 0.16, 1.0, "clean"), tx)
    try:
        import reel_page
        kept = reel_page._texts(tx)
        case("the reel page's own check takes the text exactly as saved (so the page can save it again)", kept["lines"] == tx["lines"], kept)
    except Exception as e:  # noqa: BLE001
        case("the reel page's own check takes the text exactly as saved", False, e)
    code, rs, _raw = s.get("/reel-state?kit=%s" % quote(kit.name))
    case("the reel page is handed that text for this reel", code == 200 and ((rs.get("saved") or {}).get("texts") or {}).get("lines") == tx.get("lines"), (code, (rs or {}).get("saved", {}).get("texts")))
    x = idea(kit, "s1")
    stt = s.get("/single-ideas-state")[1]
    case("the idea is marked made with that post, and moves to Ideas you've made", (x.get("made") or {}).get("post") == posts[-1]["id"]
         and [y["id"] for y in stt["made"]] == ["s1"] and "s1" not in [y["id"] for y in stt["newest"]["ideas"]], x.get("made"))
    code, j = s.post("/single-ideas", {"action": "make", "id": "s1"})
    case("Make this on it again makes nothing new: it opens the same post", code == 200 and j.get("ok") and j.get("go", "").startswith("/reel.html?kit=") and not j.get("tray")
         and len(posts_of(kit)) == n0 + 1, (code, j))
    # B-roll: the line on its one clip
    code, j, st = make(s, "s2")
    rec = js(kit / ".kit" / "reel-page.json")
    tx = (rec.get("saved") or {}).get("texts") or {}
    mom = {m["id"] for m in rec.get("moments") or []}
    ln = (tx.get("lines") or [{}])[0]
    case("a B-roll idea's line goes into its reel on its clip (the new reel, the open one now)", st and st["state"] == "done" and "kind=broll" in st["go"]
         and len(tx.get("lines") or []) == 1 and ln["t"] == "listen" and ln["from"].startswith("c:") and ln["from"][2:] in mom and ln["r"] == 0, (st, tx))
    # a photo reel on a trend: two lines side by side, one row
    code, j, st = make(s, "s3")
    rec = js(kit / ".kit" / "reel-page.json")
    saved = rec.get("saved") or {}
    nums = [x["n"] for x in saved.get("picks") or []]
    got = [(ln["t"], ln["from"], ln["to"], ln["r"]) for ln in (saved.get("texts") or {}).get("lines") or []]
    case("a Photo reel made on a trend: its two lines, one after the other on the top row", len(nums) == 3 and got == [
        ("wait for it", "p:%d" % nums[0], "p:%d" % nums[1], 0), ("there", "p:%d" % nums[2], "p:%d" % nums[2], 0)], (nums, got))
    # a plain reel: no text
    n1 = len(posts_of(kit))
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        both = list(ex.map(lambda _: s.post("/single-ideas", {"action": "make", "id": "s8"}), range(2)))
    trays = [b[1].get("tray") for b in both if b[1]]
    case("Make this pressed twice at the same moment (two windows, or the calendar's little page opened twice): both follow ONE copy",
         len(trays) == 2 and trays[0] and trays[0] == trays[1], both)
    st = done(s, trays[0]) if trays and trays[0] else None
    case("... and one single post is made, not two", st and st["state"] == "done" and len(posts_of(kit)) == n1 + 1, (st, len(posts_of(kit)) - n1))
    rec = js(kit / ".kit" / "reel-page.json")
    case("an idea with no text makes a reel with none", "texts" not in (rec.get("saved") or {}), (rec.get("saved") or {}).get("texts"))
    case("the idea's record never holds a path", no_path(record(kit)))


# ---------- 6b. the calendar follows Remove, and a made idea is never on it twice (the review round) ----------

def check_calendar_follows(s, kit):
    cal = s.studio / "calendar.json"
    def setto(key, to):
        return s.post("/single-ideas", {"action": "set", "id": key, "to": to})
    def shown():
        code, cs, _raw = s.get("/calendar-state")
        return [p["id"] for p in cs["posts"]] if code == 200 and isinstance(cs, dict) else None
    before = js(cal)
    c6 = next((c for c in before["posts"] if c.get("sidea") == "s6"), None)
    if c6 is None or shown() is None:
        case("(s6 is on the calendar from the part before)", False, before)
        return
    # a reminder on it, as the calendar's own Remind me saves one
    d = js(cal)
    for c in d["posts"]:
        if c["id"] == c6["id"]:
            c.update(remind_on=True, remind_time="09:00")
    cal.write_text(json.dumps(d), encoding="utf-8")
    c6 = dict(c6, remind_on=True, remind_time="09:00")
    code, j = setto("s6", "removed")
    d = js(cal)
    hidden = [c for c in d["posts"] if c["id"] not in (shown() or [])]
    case("OURS: Remove on an idea that is on the calendar takes its calendar post off with it: no post is left in the file that the calendar doesn't draw",
         code == 200 and not any(c.get("sidea") == "s6" for c in d["posts"]) and not [c for c in hidden if c.get("sidea")], (code, d["posts"]))
    case("... so no reminder is left on a post nobody can see (every post with a reminder on is one the calendar shows)",
         all(c["id"] in (shown() or []) for c in d["posts"] if c.get("remind_on")), [c for c in d["posts"] if c.get("remind_on")])
    off = [y for y in d.get("off") or [] if y.get("sidea") == "s6"]
    case("... it is kept in the calendar's off list as it was (so the reminders round takes its event away), nothing deleted",
         len(off) == 1 and off[0]["id"] == c6["id"] and off[0]["date"] == c6["date"] and off[0].get("off_at") and off[0].get("remind_time") == "09:00", off)
    case("... and its day is free again for the next ideas put on the calendar", c6["date"] not in {c["date"] for c in d["posts"]}, c6["date"])
    code, j = setto("s6", "back")
    d = js(cal)
    back = [c for c in d["posts"] if c.get("sidea") == "s6"]
    case("OURS: Undo brings the very same post back on its day, reminder and all, and takes it out of the off list",
         code == 200 and len(back) == 1 and back[0] == c6 and not [y for y in d.get("off") or [] if y.get("sidea") == "s6"] and c6["id"] in (shown() or []), (back, d.get("off")))
    was = cal.read_bytes()
    setto("s7", "removed")
    setto("s7", "back")
    case("Remove and Undo on an idea that was never on the calendar leave the calendar byte for byte as it was", cal.read_bytes() == was)
    # an idea made, its reel put on the calendar from the pop-up, then Put it on my calendar from a page a step behind
    post = next((y for y in posts_of(kit) if y["id"] == (idea(kit, "s8").get("made") or {}).get("post")), None)
    if post is None or not post.get("reel"):
        case("(s8 was made into a reel in the part before)", False, post)
        return
    n = len(js(cal)["posts"])
    code, j = s.post("/ideas", {"action": "put", "kit": kit.name, "reel": post["reel"], "day": "2027-01-12"})
    case("(the made idea's reel goes on the calendar from the pop-up)", code == 200 and j.get("ok") and len(js(cal)["posts"]) == n + 1, (code, j))
    was = cal.read_bytes()
    code, j = s.post("/single-ideas", {"action": "place", "ids": ["s8"]})
    code2, cs, _raw = s.get("/calendar-state")
    case("OURS: Put it on my calendar for that idea from a page a step behind places nothing: the reel is on the calendar once",
         code == 200 and j.get("placed") == 0 and cal.read_bytes() == was and [p.get("reel") for p in cs["posts"]].count(post["reel"]) == 1, (j, [(p["id"], p.get("reel")) for p in cs["posts"]]))


def check_words_on_shoot_photo(s, kit):
    """The review round: text on screen on a photo named as a shoot's own ("<shoot folder>#<n>"), as the part allows."""
    v = s.vault()
    nums = js(v / ".kit" / "vault.json").get("numbers") or {} if v is not None else {}
    keys = sorted(k for k in nums if "#" in k)[:3]
    if v is None or len(keys) < 3:
        case("(the library numbers three shoot photos)", False, nums)
        return

    def check(ideas_):
        r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import single_ideas; "
                            "print('OUT ' + json.dumps(single_ideas.check_batch(json.loads(sys.argv[2]))))", str(core.SCRIPTS),
                            json.dumps({"asked": "Anything", "ideas": ideas_})], capture_output=True, text=True, env=s.env)
        line = [x for x in r.stdout.splitlines() if x.startswith("OUT ")]
        return json.loads(line[-1][4:]) if line else (None, (r.stdout + r.stderr)[-300:])
    base = {"kind": "Stories", "title": "On a shoot's own photo", "why": WHY, "photos": [keys[0], keys[1], "p%d" % nums[keys[2]]]}
    before = record(kit)
    got, why = check([dict(base, words=[{"text": "first", "on": keys[0], "to": keys[1]}, {"text": "last", "on": "p%d" % nums[keys[2]]}])])
    case("OURS: a line \"on\" a shoot's own photo (<shoot folder>#<n>) is taken, as \"photos\" takes it (it was refused as not a photo of this idea)",
         why is None and got and [(w["text"], w["a"], w["b"]) for w in got["ideas"][0]["words"]] == [("first", 0, 1), ("last", 2, 2)], why or got)
    got, why = check([dict(base, words=[{"text": "nope", "on": "No such shoot#3"}])])
    case("... a line on a photo that names nothing is still refused in plain words", got is None and "photos of this idea" in (why or ""), why)
    case("... the check saves nothing", record(kit) == before)
    f = s.studio / "proof-design-for-this-test.json"
    f.write_text(json.dumps([{"layout": "full", "photos": [keys[0]]}, {"layout": "full", "photos": ["p%d" % nums[keys[1]]]}]), encoding="utf-8")
    code, out = s.cmd("ideas.py", "proof", v.name, "--file", str(f))
    case("OURS: ideas.py proof on the library draws a design whose photos are named that way (it stopped: photos is a list of the photos' numbers)",
         code == 0 and "Proof:" in out and "STOP" not in out, (code, out[-300:]))
    code, found = s.cmd("library_page.py", "find", "laughing", "--clips")
    ln = next((x for x in found.splitlines() if x.strip().startswith(CLIP_A)), "")
    case("OURS: find --clips names each clip's video file and its seconds in it (1 to 4 s), so steady.py's steadiest seconds can be matched to a clip id; a file name, never a path",
         code == 0 and re.search(r"\| in [^/\\|]+\.(mov|mp4|MOV|MP4), 1-4 s$", ln) is not None and no_path(found), (code, ln or found[-300:]))
    code, out = s.cmd("ideas.py", "proof", v.name, "--file", str(f))
    # v41: a carousel has the designer's own templates again, so "another layout" is a real choice once more; what
    # this protected stays: the closing line never suggests a layout a save refuses (see ideas.py, ours (v41 fix))
    case("... and its closing line, for a carousel, suggests no layout a carousel may not use (v41: it names the two that are refused)",
         "two stacked" not in out and "cs-2t" in out and "refused" in out, out[-300:])


# ---------- 7. the page in a browser ----------

def check_browser(c, s, kit):
    c.open(s.url("/single-ideas"))
    c.wait_for("document.querySelectorAll('#newest-grid .idea').length >= 3", 20)
    case("the page draws the newest ideas as cards with no page error", not c.page_errors(), c.page_errors())
    sel = lambda i, more="": ".idea[data-id=\"%s\"]%s" % (i, more)  # noqa: E731
    case("a title that looks like markup is drawn as text: no <b> inside any card, the words as typed (the made idea's row too)",
         c.js("document.querySelectorAll('.idea h3 b, #dd-made b b').length") == 0 and MARKUP in c.js("document.getElementById('saved').textContent"))
    case("text with words shows its first line on the picture before it plays", c.js("document.querySelector('%s').textContent" % sel("s6", " .cap").replace("'", "\\'")) == "just this")

    def played(i, seconds):
        pp = "document.querySelector('%s').textContent" % sel(i, " .pp").replace("'", "\\'")
        c.clear_errors()
        c.click(sel(i, " .rp"))
        started = c.wait_for(pp + " !== '▶'", 5)
        ended = c.wait_for(pp + " === '▶'", seconds, every=0.1)
        time.sleep(0.5)
        return started, ended, c.page_errors()
    st, en, errs = played("s6", 10)
    case("a card with ONE photo plays from a tap, comes to its end and goes back to the start, with no page error", st and en and not errs, (st, en, errs))
    case("... and the tap on its picture did not pick it", c.js("document.querySelectorAll('.idea.on').length") == 0 and not c.js("document.getElementById('bar').classList.contains('show')"))
    st, en, errs = played("s7", 25)
    vid = c.js("document.querySelectorAll('%s').length" % sel("s7", " .rp video").replace("'", "\\'"))
    case("a card with a clip and a photo plays its clip from the library (a video in the picture), then the photo, to its last step with no page error",
         st and en and not errs and vid == 1, (st, en, errs, vid))
    # the clip's video is gone now (their footage folder was tidied): the card still plays to its end
    gone = s.content / B / "Footage" / "IMG_1234.MOV"
    aside = s.work / "IMG_1234.aside.MOV"
    os.replace(str(gone), str(aside))
    try:
        c.reload()
        c.wait_for("document.querySelectorAll('#newest-grid .idea').length >= 3", 20)
        st, en, errs = played("s7", 25)
        case("a card whose clip's video is gone still plays to its end and goes back to the start, with no page error", st and en and not errs, (st, en, errs))
    finally:
        os.replace(str(aside), str(gone))
    # picking: the circle or the words; the bar's two wordings
    c.click(sel("s7", " .tick"))
    case("the circle picks it: the bar says Put it on my calendar", c.js("document.getElementById('bar').classList.contains('show')") and c.text("#go") == "Put it on my calendar" and c.text("#count") == "1 picked", c.text("#go"))
    c.click(sel("s7", " .tx h3"))
    case("a tap on its words unpicks it again, and the bar goes", c.js("document.querySelectorAll('.idea.on').length") == 0 and not c.js("document.getElementById('bar').classList.contains('show')"))
    c.click(sel("s7", " .tx h3"))
    case("... and picks it again (the circle or the words, her rule)", c.js("document.querySelectorAll('.idea.on').length") == 1 and c.text("#go") == "Put it on my calendar")
    c.click(sel("s7", " .tick"))
    # the three dots
    if c.count(sel("s7", " .dots3")):
        c.click(sel("s7", " .dots3"))
        c.wait_for("!!document.querySelector('.menu3')", 5)
        labels = c.js("[...document.querySelectorAll('.menu3 button')].map(b => b.firstChild.textContent)")
        case("the three dots on a newest idea: More like this, Archive, Remove; opening them never picks", labels == ["More like this", "Archive", "Remove"], labels)
        c.click(".menu3 button[data-a='arch']")
        c.wait_for("!!document.querySelector('.toast3')", 10)
        c.wait_for("!!document.querySelector('.dd2[data-t=\"arch\"]')", 10)
        case("Archive: the toast says so with Undo, the Archived ideas bar appears, and the record says archived",
             "Archived" in c.text(".toast3") and c.count(".toast3 button") == 1 and bool(idea(kit, "s7").get("archived")), c.text(".toast3"))
        c.click(".toast3 button")
        c.wait_for("!document.querySelector('.dd2[data-t=\"arch\"]')", 10)
        case("Undo brings it back", not idea(kit, "s7").get("archived"))
    else:
        case("the three dots are on a newest idea", False)
    case("no page error from picking and the dots", not c.page_errors(), c.page_errors())
    # the little page a calendar tap opens: one single post however often it is opened
    n0 = len(posts_of(kit))
    c.open(s.url("/single-idea-open?id=s7"))
    c.wait_for("location.pathname === '/reel.html'", 90, every=0.2)
    first = c.js("location.search")
    case("a tap on a single idea on the calendar makes its single post and opens the reel's own page", "kind=bts" in first and len(posts_of(kit)) == n0 + 1, (first, len(posts_of(kit)) - n0))
    rec = js(kit / ".kit" / "reel-page.json")
    got = [ln["t"] for ln in ((rec.get("saved") or {}).get("texts") or {}).get("lines") or []]
    case("... with the idea's text in it", got == ["before", "after all"], got)
    c.open(s.url("/single-idea-open?id=s7"))
    c.wait_for("location.pathname === '/reel.html'", 60, every=0.2)
    case("opened again, it opens the same post: no second single post is made", len(posts_of(kit)) == n0 + 1 and "kind=bts" in c.js("location.search"), len(posts_of(kit)) - n0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9470)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="the page in a hidden Chrome too (run alone, under tests/guard.py)")
    ap.add_argument("--scripts", help="another copy of studio-manager/scripts to test (a scratch copy with a fix taken out)")
    a = ap.parse_args()
    if a.scripts:
        core.SCRIPTS = vr.SCRIPTS = Path(a.scripts).resolve()
    part("the page's own source", check_source, core.SCRIPTS)
    if not Path("/usr/bin/sips").exists():
        skip("the pretend library's photos are drawn with the Mac's own sips: the rest has nothing to run on this computer")
        return 1 if core.FAILED else 0
    if 8790 <= a.port <= 8799:
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-v40-single-ideas-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none", PHOTO_WORDS_PRETEND="{}", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                 STUDIO_TODAY=TODAY, REMINDERS_BACKEND="none", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    os.environ.update({k: s.env[k] for k in ("STUDIO_HOME", "STUDIO_NO_WINDOWS_FOR_TESTS", "STUDIO_IDEAS_POPUP_FOR_TESTS", "STUDIO_TODAY", "REMINDERS_BACKEND")})
    try:
        group("(two shoots with footage and clips, a third, the library; a post kit with one idea not made and one drafted)")
        vr.make_world(s, run)
        (s.content / B / ".kit" / "ideas.json").write_text(json.dumps({"v": 1, "batches": [], "ideas": [
            {"id": "i1", "kind": "photos", "title": "Low sun on the farm", "why": WHY, "photos": [1, 2], "feel": "warm"},
            {"id": "i2", "kind": "carousel", "title": "Already drafted", "why": WHY, "photos": [3, 4], "feel": "warm", "draft": {"design": "d1"}}]}), encoding="utf-8")
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 100 and not 8790 <= s.port <= 8799)
        code, d, _raw = s.get("/library-data")
        if code != 200 or not d or not d.get("photos"):
            case("the pretend library answers", False, code)
            return 1
        part("a key that names nothing makes nothing", check_no_kit_made, s)
        kit = part("saving a batch: what is kept, what is refused", check_save, s, d)
        if kit is None:
            return 1
        part("show and unmade", check_show, s, kit)
        part("what the page is handed", check_state, s, kit)
        part("the routes: another website, a bad body", check_routes, s, kit)
        part("the three dots: archived, removed, back", check_set, s, kit)
        part("a record version 20 made, and a damaged one", check_older_records, s, kit)
        part("Put them on my calendar", check_place, s, kit)
        part("Make this: the idea's text on screen goes into the new reel", check_make, s, kit)
        part("the calendar follows Remove; a made idea is never on it twice", check_calendar_follows, s, kit)
        part("text on a shoot's own photo; proof on the library", check_words_on_shoot_photo, s, kit)
        if not a.chrome:
            skip("the page in a browser: not asked for (--chrome)")
        else:
            import chrome_drive
            if not chrome_drive.find_chrome():
                skip("the page in a browser: no Chrome on this computer")
            else:
                group("the page in a hidden Chrome")
                try:
                    with chrome_drive.Chrome(work=str(run), size=(1280, 900), extra_args=vr.LIGHT) as c:
                        check_browser(c, s, kit)
                except Exception as e:  # noqa: BLE001
                    import traceback
                    traceback.print_exc()
                    case("the page in a hidden Chrome ran to its end", False, "%s: %s" % (e.__class__.__name__, str(e)[:300]))
    finally:
        s.stop()
    bad = list(core.FAILED)
    print("\n%d of %d passed%s" % (core.COUNT[0] - len(bad), core.COUNT[0], "" if not bad else "; FAILED: " + "; ".join(bad)[:900]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
