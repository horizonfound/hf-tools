#!/usr/bin/env python3
"""Single posts and single post ideas as Nicole's v42 has them (single_posts.py, post_kits.py, single_ideas.py,
new_kit_box_js.py, ideas_page.py's put-day pop-up), and the faults we fixed underneath them.

    python3 tests/v42_single_posts_check.py [--port 9580] [--chrome] [--work <a folder under /private/tmp>]

On a pretend library (tests/vault_reel_check.py's world: two shoots with photos, footage and clips), a scratch
STUDIO_HOME and a page server of this test's own. Never the real ~/.studio, never /Volumes, never ports 8790 to 8799.

Without a browser:
  * her pages as served: Your single posts laid out like Your post kits (the Your single post ideas row, no Your
    library →, the search row hidden before the first post, her first-time how-to, See archived), the post kits page
    with no Your library row and no Get ideas, the New single post box's Get ideas going to /single-ideas#ask, the
    ideas page's + Get new ideas pop-up;
  * /single-posts-data gives each post the `cal` its own page passes (a reel {kit, reel}, a carousel and stories
    {kit, design, what}); a talking reel {kit, talk} by the function itself; OURS: the post kits page's row and the
    archive look no calendar up;
  * Put on my calendar with that `cal`: it goes on, and asked again the pop-up says it is there already (no second
    post); a made single idea whose reel is on the calendar through its idea is "already" too;
  * OURS (the must): a Stories idea with clips plays them on its card, but stories hold photos: Make makes the
    stories with the photos and the answer says, in her own line, that the clips wait in the library; an idea with no
    clips says nothing;
  * OURS: the instructions describe the v42 pages, not the buttons that are gone.
With --chrome, the real pages in a hidden Chrome: the ⋯ menu's Put on my calendar on a reel, a carousel and stories
opens the pop-up with the single posts note, puts it on, and a second press says it is there already; OURS: when the
pop-up can't be loaded the card says so (it did nothing); OURS: every single post archived says where they went;
/single-ideas#ask opens + Get new ideas and takes the #ask off; a calendar tap on the stories idea with clips shows
the clips line before its stories open.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac (the
pretend photos are drawn with sips, the clips with the Mac's video tools); elsewhere SKIP, exit 0.
"""
import argparse
import json
import os
import sys
import tempfile
SCRATCH = "/private/tmp" if os.path.isdir("/private/tmp") else tempfile.gettempdir()   # a PC has no /private/tmp
import time
from pathlib import Path
from urllib.parse import quote, urlencode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402
import vault_reel_check as vr  # noqa: E402
from vault_core_check import A, case, group  # noqa: E402
import v40_single_ideas_check as v40  # noqa: E402
from v40_single_ideas_check import CLIP_A, WHY, js, posts_of, save, skip, standing, done, part  # noqa: E402

PARTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "parts"
TODAY = "2026-12-22"


def lib_words():
    sys.path.insert(0, str(core.SCRIPTS))
    import library_page
    return library_page.WORDS


# ---------- the pages as served ----------

def check_pages(s):
    code, _j, raw = s.get("/single-posts")
    page = raw.decode("utf-8", "replace")
    case("Your single posts: her title, + New single post, the Your single post ideas row with Open my ideas, no Your library →",
         code == 200 and "Your <em>single posts</em>" in page and "id='new'>+ New single post</button>" in page and "id='ideas'" in page
         and "Your single post ideas" in page and "Open my ideas" in page and "libcard" not in page and "Your library →" not in page)
    case("... the search and count in a row hidden until the first single post; See archived at the bottom; the first-time how-to",
         "<div class='tools' id='tools' hidden>" in page and "id='archBtn'" in page and "When you want to post one thing, not a whole shoot, start here." in page
         and "+ Make my first single post" in page)
    case("... OURS: Put on my calendar says so on the card when its pop-up can't be loaded; every post archived has its line",
         "if (!shown && !(got && got.already)) el.querySelector('.note').textContent = W.didnt" in page and '"all_arch"' in page)
    code, _j, raw = s.get("/make-posts")
    mp = raw.decode("utf-8", "replace")
    case("the post kits page: no Your library row, no Not sure what to post? Get ideas (v42)",
         code == 200 and "id='vault'" not in mp and "id='spIdeas'" not in mp and "id='vGo'" not in mp and "id='single'" in mp)
    code, d, _raw = s.get("/post-kits-data")
    case("... OURS: its data no longer works out the library row nothing draws", code == 200 and d.get("vault") is None, d.get("vault") if isinstance(d, dict) else d)
    code, _j, raw = s.get("/box.js")
    case("the New single post box's Get ideas goes to /single-ideas#ask", code == 200 and "leaveTo('/single-ideas#ask')" in raw.decode("utf-8", "replace"))
    code, _j, raw = s.get("/single-ideas")
    ip = raw.decode("utf-8", "replace")
    case("the single post ideas page: + Get new ideas and its pop-up (closed), her lede", code == 200 and "id='askOpen'>+ Get new ideas</button>" in ip
         and "id='askPop'" in ip and "Stuck on what to post? Every idea I give you is saved here" in ip)


# ---------- the calendar from a single post ----------

def check_cal(s):
    for kind in ("photos", "carousel", "stories"):
        code, j = s.post("/single-empty", {"kind": kind})
        case("an empty %s single post is made" % kind, code == 200 and j and j.get("ok"), (code, j))
    code, d, _raw = s.get("/single-posts-data")
    posts = d.get("posts") or []
    kit = standing(s)
    by = {p["what"]: p for p in posts}
    reel = next((p for p in posts if p["what"] in ("Photo reel",)), None)
    car, sto = by.get("Carousel"), by.get("Stories")
    case("/single-posts-data: every post carries `cal`", posts and all("cal" in p for p in posts), [p.get("cal") for p in posts])
    ok = reel and car and sto and kit is not None
    case("... a reel's is {kit, reel}; a carousel's {kit, design, what: design}; stories' {kit, design, what: stories}",
         ok and set(reel["cal"]) == {"kit", "reel"} and reel["cal"]["kit"] == kit.name
         and set(car["cal"]) == {"kit", "design", "what"} and car["cal"]["what"] == "design"
         and set(sto["cal"]) == {"kit", "design", "what"} and sto["cal"]["what"] == "stories", [p.get("cal") for p in posts])
    if not ok:
        return None
    sys.path.insert(0, str(core.SCRIPTS))
    import single_posts as SP
    case("a talking reel's is {kit, talk} (the function its card uses)", SP._cal_of(kit, {"kind": "talking", "talk": "t1"}) == {"kit": kit.name, "talk": "t1"})
    case("... a post with no piece yet has none", SP._cal_of(kit, {"kind": "carousel"}) is None)
    try:
        quiet = all(p.get("cal") is None for p in SP.all_posts(with_cal=False))
    except TypeError:
        quiet = False
    case("OURS: the post kits page's row and the archive look up no calendar", quiet)
    cal = s.studio / "calendar.json"
    for i, p in enumerate((reel, car, sto)):
        before = len(js(cal)["posts"]) if cal.exists() else 0
        q = urlencode(dict(p["cal"], weeks="2"))
        c1, st, _ = s.get("/put-day-state?" + q)
        case("%s: the pop-up's days come up (not on the calendar yet)" % p["what"], c1 == 200 and st and not st.get("already") and st.get("days"), (c1, str(st)[:200]))
        day = "2026-12-%d" % (28 + i)
        c2, j = s.post("/ideas", dict(p["cal"], action="put", day=day))
        case("... Put it on my calendar puts it on %s" % day, c2 == 200 and j and j.get("ok") and j.get("date") == day and len(js(cal)["posts"]) == before + 1, (c2, j))
        c3, st, _ = s.get("/put-day-state?" + q)
        case("... asked again: it is on your calendar already (the pop-up won't ask)", c3 == 200 and st.get("already") is True, st)
        s.post("/ideas", dict(p["cal"], action="put", day="2026-12-31"))
        case("... and a second put makes no second calendar post", len(js(cal)["posts"]) == before + 1, len(js(cal)["posts"]) - before)
    return kit


def check_made_idea(s, kit_unused):
    d = s.get("/library-data")[1]
    pa = [p["id"] for p in d["photos"] if p["key"] == A]
    code, out = save(s, [{"kind": "Photo reel", "title": "Morning light, v42", "why": WHY, "photos": pa[:3]}])
    kit = standing(s)
    sid = next((x["id"] for b in v40.record(kit)["batches"] for x in b["ideas"] if x["title"] == "Morning light, v42"), None)
    case("a photo reel idea is saved", code == 0 and sid, out[-200:])
    code, j = s.post("/single-ideas", {"action": "place", "ids": [sid]})
    case("... put on the calendar as an idea (sidea)", code == 200 and j.get("placed") == 1, j)
    code, j = s.post("/single-ideas", {"action": "make", "id": sid})
    st = done(s, j["tray"]) if j and j.get("tray") else None
    case("... made: its single post", st and st.get("state") == "done", (j, st))
    rec = v40.idea(kit, sid)
    pid = (rec.get("made") or {}).get("post")
    p = next((x for x in s.get("/single-posts-data")[1]["posts"] if x["id"] == pid), None)
    case("... its card carries a {kit, reel} cal", p and p.get("cal") and set(p["cal"]) == {"kit", "reel"}, p)
    if not p or not p.get("cal"):
        return
    cal = s.studio / "calendar.json"
    before = len(js(cal)["posts"])
    st = s.get("/put-day-state?" + urlencode(dict(p["cal"], weeks="2")))[1]
    case("a made single idea already on the calendar through its idea: Put on my calendar says it is there already", st.get("already") is True, st)
    s.post("/ideas", dict(p["cal"], action="put", day="2026-12-30"))
    case("... and no second calendar post is made for it", len(js(cal)["posts"]) == before, len(js(cal)["posts"]) - before)


# ---------- the must: a Stories idea's clips ----------

def check_story_clips(s):
    sys.path.insert(0, str(core.SCRIPTS))
    import single_ideas as SI
    W = lib_words()
    d = s.get("/library-data")[1]
    pa = [p["id"] for p in d["photos"] if p["key"] == A]
    code, out = save(s, [
        {"kind": "Stories", "title": "A day on set, v42", "why": WHY, "photos": [CLIP_A, pa[3], pa[4]],
         "words": [{"text": "on set", "on": CLIP_A}]},
        {"kind": "Stories", "title": "Just the photos, v42", "why": WHY, "photos": [pa[5], pa[6]]}])
    kit = standing(s)
    case("a Stories idea with a clip is saved (her v42: stories ideas can have clips)", code == 0, out[-300:])
    ids = {x["title"]: x["id"] for b in v40.record(kit)["batches"] for x in b["ideas"]}
    clip_id, plain_id = ids.get("A day on set, v42"), ids.get("Just the photos, v42")
    st = s.get("/single-ideas-state")[1]
    x = next((y for y in st["newest"]["ideas"] if y["id"] == clip_id), None)
    case("... the page is handed its clip as a story (a clip item first, then the photos)", x and x["items"] and x["items"][0].get("clip") and x["items"][0].get("vc"), x and x["items"][:1])
    cl = getattr(SI, "clips_left_line", None)
    case("OURS: clips_left_line: her library line for photo kinds with clips, nothing otherwise", cl is not None and
         SI.clips_left_line({"kind": "stories", "photos": [CLIP_A, pa[0]]}) == W["fit_photo_kinds"]
         and SI.clips_left_line({"kind": "photos", "photos": [CLIP_A, pa[0]]}) == W["fit_photos"]
         and SI.clips_left_line({"kind": "bts", "photos": [CLIP_A, pa[0]]}) == "" and SI.clips_left_line({"kind": "stories", "photos": [pa[0]]}) == "")
    n0 = len(posts_of(kit))
    code, j = s.post("/single-ideas", {"action": "make", "id": plain_id})
    stt = done(s, j["tray"]) if j and j.get("tray") else None
    case("Make on a Stories idea with no clips: no line about clips", code == 200 and j.get("ok") and W["fit_photo_kinds"] not in (j.get("words") or ""), j)
    code, j = s.post("/single-ideas", {"action": "make", "id": clip_id})
    case("OURS: Make on the Stories idea with a clip says, in her line, that the clips wait in your library",
         code == 200 and j and j.get("ok") and j.get("tray") and W["fit_photo_kinds"] in (j.get("words") or ""), j)
    stt = done(s, j["tray"]) if j and j.get("tray") else None
    posts = posts_of(kit)
    last = posts[-1] if posts else {}
    case("... its stories are made from its photos (stories hold photos), and open in the stories designer",
         stt and stt.get("state") == "done" and "kind=stories" in (stt.get("go") or "") and len(posts) == n0 + 2 and last.get("kind") == "stories"
         and CLIP_A not in (last.get("from_library") or []) and {pa[3], pa[4]} <= set(last.get("from_library") or []), (stt, last))
    return clip_id


# ---------- the instructions ----------

def check_parts():
    sp = (PARTS / "pages" / "single-posts.md").read_text(encoding="utf-8")
    spi = (PARTS / "single-post-ideas.md").read_text(encoding="utf-8")
    pk = (PARTS / "post-kits-page.md").read_text(encoding="utf-8") + (PARTS / "pages" / "post-kit.md").read_text(encoding="utf-8") \
        + (PARTS / "pages" / "home.md").read_text(encoding="utf-8") + (PARTS / "pages" / "library.md").read_text(encoding="utf-8")
    case("OURS: the Single posts look-up describes v42 (See archived, Put on my calendar, the ideas row; no Archived tab, no Your library →)",
         "See archived" in sp and "Put on my calendar" in sp and "Your single post ideas" in sp and "Two tabs" not in sp and "Your library →" not in sp)
    case("OURS: the single post ideas part names + Get new ideas and no longer sends them to the post kits page's card or the Copy box",
         "+ Get new ideas" in spi and "post kits page's Single posts card" not in spi and "\"Give me more ideas\" Copy box" not in spi and "From your post kits" not in spi
         and "the clips wait in your library" in spi)
    case("OURS: no part still puts Your library or Open my library on the post kits page",
         "Open my library" not in pk and "two matching cream cards" not in pk and "first of two cards above the kits" not in pk)


# ---------- in a hidden Chrome ----------

def check_browser(c, s, kit, clip_id):
    c.open(s.url("/single-posts"))
    c.wait_for("document.querySelectorAll('#grid .kit').length >= 3", 30)
    case("the cards show the kind as a small word above the name", c.js("[...document.querySelectorAll('#grid .kit .kind')].length") >= 3)

    def card(what):
        return "[...document.querySelectorAll('#grid .kit')].find(k => k.querySelector('.kind').textContent === %s)" % json.dumps(what)

    for what in ("Photo reel", "Carousel", "Stories"):
        c.js(card(what) + ".querySelector('.more').click()")
        first = c.js(card(what) + ".querySelector('.menu button').textContent")
        case("%s: the ⋯ menu's first item is Put on my calendar" % what, first == "Put on my calendar", first)
    # a fresh carousel, not on the calendar yet: the pop-up opens, with the single posts note, and puts it on
    s.post("/single-empty", {"kind": "carousel"})
    c.reload()
    c.wait_for("document.querySelectorAll('#grid .kit').length >= 4", 30)
    newest = "document.querySelector('#grid .kit')"
    c.js(newest + ".querySelector('.more').click()")
    c.js(newest + ".querySelector('.menu button.cal').click()")
    c.wait_for("!!document.querySelector('.pdwrap') && !document.querySelector('.pdwrap').hidden", 15)
    case("Put on my calendar opens the Put it on your calendar? pop-up, with the single posts note",
         "Not now keeps it in your single posts." in c.js("document.querySelector('.pdbox').innerText"))
    c.js("document.querySelector('.mc.free').click()")
    c.js("document.getElementById('pdGo').click()")
    c.wait_for("document.querySelector('.pdwrap').hidden", 15)
    case("... a day picked: it is put on, and the pop-up closes", True)
    c.js(newest + ".querySelector('.more').click()")
    c.js(newest + ".querySelector('.menu button.cal').click()")
    try:
        c.wait_for("document.getElementById('toast').classList.contains('on')", 10)
        said = c.text("#toast")
    except Exception:  # noqa: BLE001
        said = ""
    case("... pressed again: That one is on your calendar already.", said == "That one is on your calendar already.", said)
    # OURS: a pop-up that can't be loaded is said on the card
    c.js("window.__f = window.fetch; window.fetch = (u, o) => String(u).indexOf('/put-day-state') >= 0 ? Promise.reject(new Error('x')) : window.__f(u, o);")
    c.js(card("Stories") + ".querySelector('.more').click()")
    c.js(card("Stories") + ".querySelector('.menu button.cal').click()")
    time.sleep(1.0)
    note = c.js(card("Stories") + ".querySelector('.note').textContent")
    case("OURS: Put on my calendar when its pop-up can't be loaded: the card says it didn't work (it did nothing before)",
         note == "That didn't work. Try again in a moment.", note)
    c.js("window.fetch = window.__f")
    # OURS: every single post archived
    ids = [p["id"] for p in s.get("/single-posts-data")[1]["posts"] if not p.get("archived")]
    for i in ids:
        s.post("/single-archive", {"id": i, "on": True})
    c.reload()
    c.wait_for("!!document.querySelector('#grid .allarch') || document.querySelectorAll('#grid .kit').length === 0 && !document.getElementById('archBox').hidden", 20)
    case("OURS: every single post archived: the page says where they went, and See archived is there",
         c.text("#grid .allarch") == "All your single posts are archived. They’re under See archived at the bottom." and not c.js("document.getElementById('archBox').hidden"),
         c.js("document.getElementById('grid').innerText"))
    for i in ids:
        s.post("/single-archive", {"id": i, "on": False})
    # the ideas page: #ask opens + Get new ideas, and is taken off
    c.open(s.url("/single-ideas#ask"))
    c.wait_for("!!document.getElementById('askPop') && !document.getElementById('askPop').hidden", 15)
    case("/single-ideas#ask lands with + Get new ideas open, and the #ask is taken off (a reload won't open it again)", c.js("location.hash") == "")
    c.key("Escape")
    case("... Escape closes it", c.js("document.getElementById('askPop').hidden") is True)
    case("no page error on the way", not c.page_errors(), c.page_errors())
    # the stories idea with clips: tapped on the calendar, the clips line is read before its stories open
    d = s.get("/library-data")[1]
    pa = [p["id"] for p in d["photos"] if p["key"] == A]
    code, _out = save(s, [{"kind": "Stories", "title": "A day on set, again", "why": WHY, "photos": [CLIP_A, pa[0], pa[1]]}])
    clip_id = next((x["id"] for b in v40.record(kit)["batches"] for x in b["ideas"] if x["title"] == "A day on set, again"), None)   # not made yet
    if clip_id:
        s.post("/single-ideas", {"action": "place", "ids": [clip_id]})
        W = lib_words()
        c.open(s.url("/single-idea-open?id=" + quote(clip_id)))
        try:
            c.wait_for("document.getElementById('told') && document.getElementById('told').textContent === %s" % json.dumps(W["fit_photo_kinds"]), 15, every=0.1)
            seen = True
        except Exception:  # noqa: BLE001
            seen = c.js("location.pathname") != "/design.html" and False
        case("OURS: the stories idea with a clip, opened from the calendar: the page says the clips wait in your library", seen)
        c.wait_for("location.pathname === '/design.html'", 60, every=0.2)
        case("... then its stories open", "kind=stories" in c.js("location.search"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9580)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="the pages in a hidden Chrome too (run alone, under tests/guard.py)")
    ap.add_argument("--scripts", help="another copy of studio-manager/scripts to test (a scratch copy with a fix taken out)")
    a = ap.parse_args()
    if a.scripts:
        core.SCRIPTS = vr.SCRIPTS = Path(a.scripts).resolve()
    part("the instructions", check_parts)
    if not Path("/usr/bin/sips").exists():
        skip("the pretend library's photos are drawn with the Mac's own sips: the rest has nothing to run on this computer")
        return 1 if core.FAILED else 0
    if 8790 <= a.port <= 8799:
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-v42-single-", dir=SCRATCH))
    if Path(SCRATCH).resolve() not in work.parents:
        print("STOP: --work must be under %s." % SCRATCH)
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none", PHOTO_WORDS_PRETEND="{}", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                 STUDIO_TODAY=TODAY, REMINDERS_BACKEND="none", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    s.env.setdefault("STUDIO_SAMPLES_FOR_TESTS", str(run / "no-samples"))
    os.environ.update({k: s.env[k] for k in ("STUDIO_HOME", "STUDIO_NO_WINDOWS_FOR_TESTS", "STUDIO_IDEAS_POPUP_FOR_TESTS", "STUDIO_TODAY", "REMINDERS_BACKEND")})
    try:
        group("(two shoots with footage and clips, the library)")
        vr.make_world(s, run)
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 100 and not 8790 <= s.port <= 8799)
        part("her pages as served", check_pages, s)
        kit = part("Put on my calendar from a single post", check_cal, s)
        part("a made single idea already on the calendar", check_made_idea, s, kit)
        clip_id = part("a Stories idea with clips", check_story_clips, s)
        kit = standing(s)
        if not a.chrome:
            skip("the pages in a browser: not asked for (--chrome)")
        else:
            import chrome_drive
            if not chrome_drive.find_chrome():
                skip("the pages in a browser: no Chrome on this computer")
            else:
                group("the pages in a hidden Chrome")
                try:
                    with chrome_drive.Chrome(work=str(run), size=(1280, 900), extra_args=vr.LIGHT) as c:
                        check_browser(c, s, kit, clip_id)
                except Exception as e:  # noqa: BLE001
                    import traceback
                    traceback.print_exc()
                    case("the pages in a hidden Chrome ran to their end", False, "%s: %s" % (e.__class__.__name__, str(e)[:300]))
    finally:
        s.stop()
    bad = list(core.FAILED)
    print("\n%d of %d passed%s" % (core.COUNT[0] - len(bad), core.COUNT[0], "" if not bad else "; FAILED: " + "; ".join(bad)[:900]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
