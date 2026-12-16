#!/usr/bin/env python3
"""The Single posts page and the + New single post box as Nicole's v36 (section 13) has them, in a hidden Chrome.

    /usr/bin/lockf -t 5400 <chrome.lock> python3 tests/guard.py 3000 python3 tests/single_posts_v36_check.py [--port 9948] [--work <folder under /private/tmp>] [--no-chrome]

Pretend shoots under /private/tmp, a scratch STUDIO_HOME, STUDIO_NO_WINDOWS_FOR_TESTS; never the real ~/.studio, no
drive, no Finder.

  * the Single posts page: the path at the top (Home › Your post kits › Single posts), + New single post, Your library →
    under it, a search once there are nine (FIND_FROM), and ?new=1 opening the box;
  * the box in single mode: her two steps in her order (1 · What do you want to make? then 2 · Add your photos and
    videos), Drag in your own beside Choose from your library, no folder picker, the button reads Make it, Back only
    when a page asked for it, the box's own history entry (Back on the browser closes it, nothing else);
  * Choose from your library with no kind: our line; with a kind and nothing dragged in: a new empty post of that
    kind and its page with library=1, the box's entry replaced (Back from the page comes to the Single posts page);
  * a box opened for one kind (Create a carousel): only that kind, already picked; for the reels (only: 'reel'): the
    four reel kinds and not the two; Escape closes it and takes its entry off;
  * the home page's Create a carousel › Single post opens the box with carousel picked.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac with
Chrome (the pretend photos are drawn with sips); elsewhere SKIP, exit 0.
"""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
import vault_reel_check as vr  # noqa: E402
from vault_core_check import case, group  # noqa: E402
from library_check import skip, standing, posts_of  # noqa: E402

sys.path.insert(0, str(SCRIPTS))

BOX = ("(() => { const $ = id => document.getElementById(id), vis = el => !!el && el.getClientRects().length > 0;"
       " const pop = document.getElementById('nkbPop'); if (!pop) return {open: false};"
       " const form = $('nkbForm'), rows = [...form.children].map(x => x.id);"
       " return {open: pop.classList.contains('on'), title: $('nkbT').innerHTML, rows, makeLab: $('nkbMakeLab').textContent, lab: $('nkbLab').textContent,"
       " libWay: vis($('nkbLibWay')), libB: $('nkbLibB').textContent, dropB: $('nkbDropB').textContent, folder: vis($('nkbPickFolder')), files: vis($('nkbPickFiles')),"
       " go: $('nkbGo').textContent, goOff: $('nkbGo').disabled, back: vis($('nkbBack')), backText: $('nkbBack').textContent,"
       " four: vis(document.querySelector('#nkbMakes .nkb-makes.four')), two: vis(document.querySelector('#nkbMakes .nkb-makes.two')),"
       " kinds: [...document.querySelectorAll('#nkbMakes button')].filter(vis).map(b => b.dataset.m), on: [...document.querySelectorAll('#nkbMakes button.on')].map(b => b.dataset.m),"
       " say: $('nkbMakeSay').textContent, hist: !!(history.state && history.state.box), switchOn: vis($('nkbSwitch'))}; })()")


def check_page(s):
    code, _j, raw = s.get("/single-posts")
    page = raw.decode("utf-8", "replace")
    case("GET /single-posts: the page", code == 200 and "<h1" in page, code)
    case("the path at the top: Home › Your post kits › Single posts", "aria-label='Where you are'" in page and ">Home</a> › <a href='/make-posts'>Your post kits</a> › <span aria-current='page'>Single posts</span>" in page, page[page.find("crumbs"):][:300])
    # v42 (Nicole, Dec 15): laid out like Your post kits: the ideas row in place of Your library →, the search and the
    # count shown from the first single post (in a .tools row hidden before it)
    case("+ New single post, and the Your single post ideas row (v42: no Your library →)", "id='new'>+ New single post</button>" in page
         and "id='ideas'" in page and "Your single post ideas" in page and "Open my ideas" in page and "libcard" not in page)
    case("the search is in the page, in a row hidden until there is a single post (v42)", "id='find' type='search'" in page and "<div class='tools' id='tools' hidden>" in page and "FIND_FROM" not in page)
    case("?new=1 opens the box as the page loads (the home page's + New single post lands here)", "new=1" in page and "$('new').click()" in page)
    case("no place on this computer in the page", not any(w in page for w in ("/private/", "/Users/", "/Volumes/")))


def check_browser(c, s):
    c.open(s.url("/single-posts"))
    c.wait_for("!!document.getElementById('new') && !!window.open_new_kit_box", 30)
    case("the page opens with the box's script", c.text("#new") == "+ New single post" and c.text("#ideas .go") == "Open my ideas")
    c.wait_for("!document.getElementById('tools').hidden || !document.getElementById('empty').hidden", 20)    # the list has come in
    case("the search shows once there is a single post, and not before (v42)",
         c.js("document.getElementById('tools').hidden") is (len(posts_of(standing(s))) == 0 if standing(s) else True))
    case("the crumbs read Home › Your post kits › Single posts", c.text("nav.crumbs").replace("\n", " ").split() == ["Home", "›", "Your", "post", "kits", "›", "Single", "posts"], c.text("nav.crumbs"))
    c.click("#new")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on')", 10)
    b = c.js(BOX)
    case("+ New single post opens the box: her title", b["open"] and b["title"] == "New single <em>post</em>", b.get("title"))
    case("her two steps in her order: 1 · What do you want to make? then 2 · Add your photos and videos", b["rows"].index("nkbMakeRow") < b["rows"].index("nkbTwo".replace("nkbTwo", "")) if False else
         (b["makeLab"] == "1 · What do you want to make?" and b["lab"] == "2 · Add your photos and videos" and b["rows"][0] == "nkbMakeRow"), (b["rows"], b["makeLab"], b["lab"]))
    case("Your own photos and videos (v37: no dragging) beside Choose from your library; no folder picker; Choose photos stays", b["dropB"] == "Your own photos and videos" and b["libWay"] and b["libB"] == "Choose from your library" and not b["folder"] and b["files"], (b["dropB"], b["libWay"], b["folder"]))
    case("the button reads Make it, off until a kind and something to make it from", b["go"] == "Make it" and b["goOff"], (b["go"], b["goOff"]))
    case("all six kinds offered; nothing picked; no Back (no page asked for one); no switch to a post kit", b["four"] and b["two"] and len(b["kinds"]) == 6 and b["on"] == [] and not b["back"] and not b["switchOn"], (b["kinds"], b["on"], b["back"]))
    case("the box put its own entry in the history", b["hist"] is True)
    c.wait_for("document.getElementById('nkbLibWay') && !document.getElementById('nkbPickFiles').disabled", 20)
    c.click("#nkbLibWay")
    time.sleep(0.4)
    case("Choose from your library with no kind picked: our line, nothing made", c.js("document.getElementById('nkbMakeSay').textContent") == "Pick what you want to make first." and c.js("location.pathname") == "/single-posts")
    # the browser's Back closes the box and nothing else
    c.js("history.back()")
    c.wait_for("!document.getElementById('nkbPop').classList.contains('on')", 10)
    case("the browser's Back closes the box and stays on the page", c.js("location.pathname") == "/single-posts" and c.js("!(history.state && history.state.box)"))
    # a kind, then Choose from your library with nothing dragged in: an empty post of that kind, its page with library=1
    before = posts_of(standing(s)) if standing(s) else []
    c.click("#new")
    c.wait_for("document.getElementById('nkbPop').classList.contains('on') && !document.getElementById('nkbPickFiles').disabled", 20)
    c.click("#nkbMakes button[data-m='carousel']")
    b = c.js(BOX)
    case("a kind pressed is marked pressed; Make it still off with nothing to make it from", b["on"] == ["carousel"] and b["goOff"], b)
    c.click("#nkbLibWay")
    # the empty carousel is made and its designer opens (design._waits_for_library); the same for stories
    c.wait_for("location.pathname === '/design.html'", 60)
    href = c.js("(performance.getEntriesByType('navigation')[0] || {}).name || location.href")   # the address the box opened (the designer tidies library=1 away once it starts)
    case("Choose from your library on a carousel: a new empty carousel post, its designer", "library=1" in href and "kind=stories" not in href, href)
    c.wait_for("window.Designer && Designer.st && Designer.S", 40)
    case("... the carousel designer is open on no photo, with From your library under the tray",
         c.count(".libtray-mount") == 1 and c.count("#thumbs .th") == 0, (c.count(".libtray-mount"), c.count("#thumbs .th")))
    for kind in ("stories",):
        c.open(s.url("/single-posts"))
        c.wait_for("!!document.getElementById('new') && !!window.open_new_kit_box", 30)
        c.click("#new")
        c.wait_for("document.getElementById('nkbPop').classList.contains('on') && !document.getElementById('nkbPickFiles').disabled", 20)
        c.click("#nkbMakes button[data-m='%s']" % kind)
        c.click("#nkbLibWay")
        c.wait_for("location.pathname === '/design.html'", 60)
        href = c.js("(performance.getEntriesByType('navigation')[0] || {}).name || location.href")   # the address the box opened (the designer tidies library=1 away once it starts)
        c.wait_for("window.Designer && Designer.st && Designer.S", 40)
        case("Choose from your library on stories: a new empty stories post, the stories designer, From your library under the tray",
             "library=1" in href and "kind=stories" in href and c.count(".libtray-mount") == 1 and c.count("#thumbs .th") == 0, href)
    posts = posts_of(standing(s))
    case("... both in single-posts.json with no photos and a design of their own", len(posts) == len(before) + 2
         and [p["kind"] for p in posts[-2:]] == ["carousel", "stories"] and all(p["photos"] == [] and p.get("design") for p in posts[-2:]), posts[-2:])
    before = posts
    c.open(s.url("/single-posts"))
    c.wait_for("!!document.getElementById('new') && !!window.open_new_kit_box", 30)
    c.click("#new")
    c.wait_for("document.getElementById('nkbPop').classList.contains('on') && !document.getElementById('nkbPickFiles').disabled", 20)
    c.click("#nkbMakes button[data-m='bts']")
    c.click("#nkbLibWay")
    c.wait_for("location.pathname === '/reel.html'", 60)
    url = c.js("location.href")
    case("Choose from your library on a reel kind: a new empty Behind the scenes post, its reel page with library=1", "kind=bts" in url and "library=1" in url and ("kit=Single%20posts" in url or "kit=Single+posts" in url), url)
    # (the join, Dec 2) the reel page settles a post on its own address (&reel=<id>); library=1 must come along, or the
    # library tray never opens on arrival
    try:
        tray = bool(c.wait_for("!!document.querySelector('.libtray-mount')", 30))
    except Exception:  # noqa: BLE001
        tray = False
    case("... the settled address keeps library=1 and names the post's reel, and the page carries the library tray",
         "reel=" in url and "library=1" in url and tray, (url, tray))
    kit = standing(s)
    posts = posts_of(kit) if kit else []
    case("... in single-posts.json, with no files and a reel of its own", kit is not None and len(posts) == len(before) + 1 and posts[-1]["kind"] == "bts" and posts[-1]["photos"] == [] and posts[-1].get("reel"), posts[-1:] if posts else None)
    case("the box's entry was replaced, not kept: the page is not under a box entry", c.js("!(history.state && history.state.box)"))
    c.js("history.back()")
    c.wait_for("location.pathname === '/single-posts'", 30)
    case("Back from the new post's page comes to the Single posts page (not to an open box)", c.js("location.pathname") == "/single-posts")
    c.wait_for("!!document.querySelector('.kit')", 20)
    case("the new post is on the page", c.count(".kit") == len(posts), c.count(".kit"))
    # a box opened for one kind, and for the reels only
    c.js("open_new_kit_box({mode: 'single', kind: 'stories'})")
    c.wait_for("document.getElementById('nkbPop').classList.contains('on')", 10)
    b = c.js(BOX)
    case("a box opened for one kind (stories): only that kind, already picked, the four reel kinds hidden", not b["four"] and b["two"] and b["kinds"] == ["stories"] and b["on"] == ["stories"], (b["kinds"], b["on"]))
    c.js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
    c.wait_for("!document.getElementById('nkbPop').classList.contains('on')", 10)
    case("Escape closes it and takes its history entry off", c.js("!(history.state && history.state.box)") and c.js("location.pathname") == "/single-posts")
    c.js("open_new_kit_box({mode: 'single', only: 'reel', onBack: () => { window.__back = 1; }})")
    c.wait_for("document.getElementById('nkbPop').classList.contains('on')", 10)
    b = c.js(BOX)
    case("a box opened for the reels only: the four reel kinds in her section 2 order (v36 fix round), not carousel or stories, nothing picked yet", b["four"] and not b["two"] and b["kinds"] == ["photos", "bts", "broll", "talking"] and b["on"] == [], (b["kinds"], b["on"]))
    case("Back shows when a page asked for it (← Back)", b["back"] and b["backText"].endswith("Back"), (b["back"], b["backText"]))
    c.click("#nkbBack")
    c.wait_for("!document.getElementById('nkbPop').classList.contains('on')", 10)
    case("← Back closes the box and tells the page", c.js("window.__back") == 1 and c.js("!(history.state && history.state.box)"))
    # ?new=1
    c.open(s.url("/single-posts?new=1"))
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on')", 20)
    case("/single-posts?new=1 opens the box on arrival", c.js(BOX)["open"])
    case("no page error on the way", not c.page_errors(), c.page_errors())


def check_nine(c, s):
    kit = standing(s)
    n = len(posts_of(kit)) if kit else 0
    for _ in range(max(0, 9 - n)):
        s.post("/single-empty", {"kind": "photos"})
    c.open(s.url("/single-posts"))
    c.wait_for("document.querySelectorAll('.kit').length >= 9", 30)
    case("with nine single posts the search shows, and the count (v42)", c.js("document.getElementById('tools').hidden") is False and c.count(".kit") >= 9
         and c.text("#count") == "%d single posts, newest first" % c.count("#grid .kit"), (c.count(".kit"), c.text("#count")))
    c.js("(() => { const f = document.getElementById('find'); f.value = 'zzzz'; f.dispatchEvent(new Event('input', {bubbles: true})); })()")
    time.sleep(0.5)
    case("a search that matches nothing hides every card and says so", c.count(".kit:not([hidden])") == 0 or c.js("[...document.querySelectorAll('.kit')].every(k => k.hidden || getComputedStyle(k).display === 'none')"), c.count(".kit"))


def check_home(c, s):
    c.open(s.url("/home"))
    try:
        c.wait_for("!!document.getElementById('tiles') && !!window.open_new_kit_box", 30)
    except Exception as e:  # noqa: BLE001
        skip("the home page's tiles in this pretend world: " + str(e)[:120])
        return
    # v39 (brought up in the v40 round; the same on main): the first press anywhere on home opens the get-to-know-you
    # pop-up instead of what was pressed. It is closed for this visit first (Escape), then the tiles do what they say.
    if c.js("!!document.getElementById('ayPop')"):
        c.click("#tiles .tl[data-make=carousel]")
        try:
            c.wait_for("!document.getElementById('ayPop').hidden", 5)
            c.key("Escape")
            c.wait_for("document.getElementById('ayPop').hidden", 5)
        except Exception:  # noqa: BLE001  (no pop-up this visit: the press went to the tile)
            c.js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
            time.sleep(0.3)
    c.click("#tiles .tl[data-make=carousel]")
    c.wait_for("!!document.getElementById('mkOne') && !document.getElementById('mkOne').hidden && document.querySelectorAll('#mkL a.mkr').length > 0", 20)
    time.sleep(0.3)                                 # the list is in: nothing moves under the pointer (as new_kit_box_check waits)
    c.click("#mkOne")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on')", 10)
    b = c.js(BOX)
    case("home: Create a carousel › Single post opens the box with carousel the one kind, picked", b["open"] and b["kinds"] == ["carousel"] and b["on"] == ["carousel"] and not b["four"], (b["kinds"], b["on"]))
    c.js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
    c.wait_for("!document.getElementById('nkbPop').classList.contains('on')", 10)
    c.click("#tiles .tl[data-make=reel]")
    c.wait_for("!!document.getElementById('mkOne') && !document.getElementById('mkOne').hidden && document.querySelectorAll('#mkL a.mkr').length > 0", 20)
    time.sleep(0.3)                                 # the list is in: nothing moves under the pointer (as new_kit_box_check waits)
    c.click("#mkOne")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on')", 10)
    b = c.js(BOX)
    case("home: Create a reel › Single post opens the box with the four reel kinds only (home.py passes only: 'reel'), nothing picked",
         b["open"] and b["four"] and not b["two"] and sorted(b["kinds"]) == sorted(["photos", "bts", "talking", "broll"]) and b["on"] == [], (b["kinds"], b["on"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9948)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-singles-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none", PHOTO_WORDS_PRETEND="none")
    s.env.setdefault("STUDIO_SAMPLES_FOR_TESTS", str(run / "no-samples"))
    try:
        group("(two shoots with footage and clips, the library)")
        vr.make_world(s, run)
        os.environ.update(STUDIO_HOME=str(s.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", PHOTO_WORDS_PRETEND="none")
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 20 and s.port not in (8790, 8791, 8792, 8799))
        group("the Single posts page as served")
        check_page(s)
        if a.no_chrome:
            skip("the pages in a browser: --no-chrome")
        elif not chrome_drive.find_chrome():
            skip("the pages in a browser: no Chrome on this computer")
        else:
            with chrome_drive.Chrome(work=str(run), size=(1100, 900), extra_args=vr.LIGHT) as c:
                group("the Single posts page and the box in a hidden Chrome")
                check_browser(c, s)
                group("nine single posts: the search")
                check_nine(c, s)
                group("the home page's Single post row")
                check_home(c, s)
    finally:
        s.stop()
        chrome_drive.stop_all()
    print()
    n_fail = len(vr.core.FAILED)
    print("%d of %d passed%s" % (vr.core.COUNT[0] - n_fail, vr.core.COUNT[0], "" if not n_fail else "; FAILED: %d" % n_fail))
    for f in vr.core.FAILED:
        print("  FAILED:", f)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
