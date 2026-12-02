#!/usr/bin/env python3
"""The home page as Nicole's v36 (Dec 1) has it: the tiles' order, the Create window's two buttons, its words, the
search that is always there, the six post kits worked on last, Back, and the magnifying glass in every search box.

    python3 tests/home_v36_check.py [--port 9990] [--work <a folder to keep the run in>] [--no-chrome]

On a pretend Assistant (tests/home_v28_check.py's World: two pretend kits drawn with the Mac's own sips; eight more
small ones made here with their own "worked on" times), a scratch STUDIO_HOME, never the real ~/.studio:
  * the tiles: Post kits, Reels, Carousels, Stories (section 16), three of them opening the Create window;
  * the window: "Build a new post kit" and "Create a single post" on top (sections 14 and 16), "Start something
    new, or pick a post kit." under the title, "Search your post kits" there whenever there is a post kit,
    "Your most recent post kits" = the six worked on last (by the newest change in each kit's hidden folder, not by
    the shoot's date), "Search to find any of your N post kits." under them, the search looking through every
    post kit and hiding the label; no My vault row and no Single posts row;
  * create_dialog.worked() and /make-list's "worked";
  * Back (section 18): the window has one history entry; the browser's Back closes it; Back inside a step goes
    to the list first; × drops the entry; the box is opened with onBack, only and kind (the contract with Lane L);
  * the glass (section 17): look.SEARCH_MAG in look.BASE and in home.HOME_LOOK, drawn on the window's search box,
    not on a box marked data-nomag; no page names an internet address for it.

The page server and the hidden Chrome are this test's own and are stopped at the end. Every line says PASS, FAIL
or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only, a Mac (the pretend kits need sips).
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402
import create_dialog_check as cd  # noqa: E402

A, B, TODAY = v28.A, v28.B, v28.TODAY
SUB = "Start something new, or pick a post kit."
NEW = "Build a new post kit"
SINGLE = "Create a single post"
LABEL = "Your most recent post kits"
FIND = "Search your post kits"
EXTRA = ["2026-10-0%d Extra %d" % (i, i) for i in range(1, 9)]       # eight more: ten post kits in all


def skip(line):
    print("SKIP  " + line, flush=True)


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def age(w, kit, days):
    """Everything in a kit's hidden folder (and one folder down) dated `days` back."""
    old = time.time() - days * 86400
    top = w.content / kit / ".kit"
    for p in [top] + list(top.iterdir()) + [q for p in top.iterdir() if p.is_dir() for q in p.iterdir()]:
        try:
            os.utime(str(p), (old, old))
        except OSError:
            pass


def make_extra(w):
    """Eight small post kits, each "worked on" at its own moment: Extra 8 the most recently, then 7, ... Extra 1
    the longest ago (older than Hannah's and Katie's), so the six worked on last are Extra 8..3 whatever the
    shoots' dates (Extra 1 has the NEWEST date and must still be left out)."""
    now = time.time()
    # Hannah's and Katie's hidden folders were touched a moment ago (their small copies): set them 60 days back, so
    # the eight made here decide the order
    for kit in (A, B):
        age(w, kit, 60)
    for i, name in enumerate(EXTRA, 1):
        k = w.content / name
        (k / "Photos").mkdir(parents=True)
        (k / ".kit").mkdir()
        date = "2026-11-30" if i == 1 else "2026-10-0%d" % i
        w.put(k / ".kit" / "kit.json", {"name": "Extra %d" % i, "date": date, "folder": k.name})
        t = now - (20 - i) * 3600 if i > 1 else now - 40 * 86400
        for f in (k / ".kit" / "kit.json", k / ".kit"):
            os.utime(str(f), (t, t))


# ---------- 1. without a browser ----------

def check_words(w):
    import home
    import look
    import create_dialog
    page = home.page_html()
    tiles = [(t, home.WORDS[k]) for t, k in home.TILES]
    case("the tiles' order (section 16): Post kits, Reels, Carousels, Stories", tiles == [("", "Post kits"), ("reel", "Reels"), ("carousel", "Carousels"), ("stories", "Stories")], tiles)
    case("...drawn in that order on the page", page.find("id='kitsTile'") < page.find("data-make='reel'") < page.find("data-make='carousel'") < page.find("data-make='stories'"))
    case("her words (sections 14, 16): the two buttons' names, the line under the title, the label, the search's words",
         home.WORDS["mk_new"] == NEW and home.OUR_WORDS["mk_single_post"] == SINGLE and home.WORDS["mk_sub"] == SUB and home.WORDS["mk_shoots"] == LABEL
         and home.WORDS["mk_find"] == FIND and home.WORDS["mk_more"] == "Search to find any of your {n} post kits.",
         {k: home.WORDS.get(k) for k in ("mk_new", "mk_sub", "mk_shoots", "mk_find", "mk_more")})
    case("...in the page as text", (">%s<" % NEW) in page and (">%s<" % SUB) in page and (">%s<" % LABEL) in page and ("placeholder='%s'" % FIND) in page
         and ">A new shoot<" not in page and "Which shoot do you want to make it from" not in page and "Search your shoots" not in page)
    case("the window's script shows six post kits at most (RECENT = 6) and the line under them", "const RECENT = 6;" in page and "W.mk_more" in page)
    case("no My vault row and no Single posts row drawn by the script (section 16)", "mkVault" not in page and "toVault(" not in page.split("function toVault", 1)[0]
         and "W.mk_vault_small" not in page)
    # the glass
    case("section 17: look.SEARCH_MAG is one rule for every search box but one marked data-nomag, in look.BASE and in home.HOME_LOOK",
         look.SEARCH_MAG.startswith("input[type=search]:not([data-nomag])") and look.SEARCH_MAG in look.BASE and look.SEARCH_MAG in home.HOME_LOOK
         and "padding-left:36px" in look.SEARCH_MAG and "background-size:16px 16px" in look.SEARCH_MAG)
    case("...the glass is a picture inside the rule (a data address), and names no internet address", "data:image/png;base64," in look.SEARCH_MAG
         and "http://" not in look.SEARCH_MAG and "https://" not in look.SEARCH_MAG and "http://" not in look.BASE)
    case("...and the home page carries it (in the shared look, and in its own), with no http:// anywhere", page.count(look.SEARCH_MAG) >= 1 and "http://" not in page and "https://" not in page)
    # worked()
    k = w.content / B
    age(w, B, 5)                              # its small copies were made a moment ago
    newest = k / ".kit" / "reel-page.json"               # a save of the reel page: real work
    had_reel = newest.exists()
    if not had_reel:
        newest.write_text("{}", encoding="utf-8")
    t1 = time.time() - 3600
    os.utime(str(newest), (t1, t1))
    (k / ".kit" / "designs").mkdir(exist_ok=True)
    deep = k / ".kit" / "designs" / "zz-test.json"        # a design's record, one folder down, counts too: older here
    deep.write_text("{}", encoding="utf-8")
    t2 = time.time() - 2 * 86400
    os.utime(str(deep), (t2, t2))
    got = create_dialog.worked(B)          # by the kit folder's NAME, as /make-list calls it
    case("create_dialog.worked(): the newest change to the kit's saved records (a reel page, a design one folder down), as whole seconds",
         isinstance(got, int) and abs(got - int(t1)) <= 1, (got, int(t1)))
    # fix round, Dec 2: what merely OPENING a kit writes doesn't count (the small copies, the search tags and their job,
    # the reel page's watch step, the picker's bookkeeping, the photo list, a design's preview picture, a lock)
    opened = [k / ".kit" / "photo-words-job.lock", k / ".kit" / "photo-words.json", k / ".kit" / "arrange.json",
              k / ".kit" / "sheet.json", k / ".kit" / "design.lock", k / ".kit" / "designs" / "zz-test.preview.jpg"]
    made_dirs = [k / ".kit" / "previews", k / ".kit" / "reel-preview"]
    kept = {}
    for d in made_dirs:
        d.mkdir(exist_ok=True)
        f = d / "zz-opened.jpg"
        f.write_bytes(b"x")
        opened.append(f)
    for f in opened:
        if f.exists() and f.name not in ("zz-opened.jpg", "zz-test.preview.jpg"):
            kept[f] = f.read_bytes()
        else:
            f.write_bytes(b"{}")
    now = time.time()
    for f in opened + made_dirs:
        os.utime(str(f), (now, now))
    got2 = create_dialog.worked(B)
    case("...a kit only OPENED (small copies, search tags and their job, the watch step, the picker's bookkeeping, the photo list, a design preview, a lock) doesn't move up",
         abs(got2 - int(t1)) <= 1, (got2, int(t1), int(now)))
    case("...a name that is no post kit, or a path: 0, never an error", create_dialog.worked("Nowhere Land") == 0 and create_dialog.worked(str(w.work / "Exports")) == 0)
    for f in opened:
        if f in kept:
            f.write_bytes(kept[f])
        elif f.exists():
            f.unlink()
    if not had_reel:
        newest.unlink()
    deep.unlink()
    lst = create_dialog.listing()
    kits = {x["folder"]: x for x in lst["kits"]}
    case("/make-list's kits each carry \"worked\" (an int), and no path", all(isinstance(x.get("worked"), int) for x in lst["kits"])
         and str(w.work) not in json.dumps(lst) and B in kits and A in kits, [x.get("worked") for x in lst["kits"]])


# ---------- 2. in a browser ----------

def check_window(c, w):
    c.open(w.url("/home"))
    cd.ready(c)
    tiles = c.js("[...document.querySelectorAll('#tiles .tl')].map(t => t.dataset.make || '')")
    words = c.js("[...document.querySelectorAll('#tiles .tl')].map(t => t.textContent.trim())")
    case("on the page: Post kits first, then Reels, Carousels, Stories (section 16)", tiles == ["", "reel", "carousel", "stories"] and words == ["Post kits", "Reels", "Carousels", "Stories"], (tiles, words))
    case("...and Post kits is the leftmost tile", c.rect("#kitsTile")["x"] < c.rect("#tiles .tl[data-make=reel]")["x"])
    case("the page is in the box's mode (Lane L's box is on the page: open_new_kit_box)", c.js("document.body.dataset.box === '1' && typeof window.open_new_kit_box === 'function'") is True)
    cd.open_box(c, "reel")
    # (a slow machine: the label can show a moment before the two rows and the search box are drawn; wait for them)
    try:
        c.wait_for("document.querySelectorAll('#mkL .mkr').length >= 2 && !document.getElementById('mkF').hidden", 15)
    except Exception:  # noqa: BLE001  (the cases below then say what was missing)
        pass
    s = cd.box_state(c)
    case("Create a reel: \"%s\" under the title (section 16)" % SUB, s["sub"] == SUB, s["sub"])
    case("...\"+ Build a new post kit\" and \"+ Create a single post\" on top, in that order, with their small lines (sections 14, 16)",
         [t.split("  ")[0] for t in s["top"]] == ["+ %s Add the finished photos and videos from your shoot. One, ten or all of them. →" % NEW,
                                                   "+ %s When you just want to make one post, not a whole post kit →" % SINGLE], s["top"])
    case("...the search box is there (two post kits are enough), \"%s\", with the glass drawn in it" % FIND,
         s["find"] and c.js("document.getElementById('mkF').placeholder") == FIND
         and c.js("getComputedStyle(document.getElementById('mkF')).backgroundImage").startswith('url("data:image/png;base64,')
         and c.js("getComputedStyle(document.getElementById('mkF')).paddingLeft") == "36px", s["find"])
    case("...\"%s\" over the list, every post kit (two here), no My vault row, no Single posts row" % LABEL,
         s["lab"] and s["labText"] == LABEL and sorted(r["b"] for r in s["rows"]) == ["Hannah", "Katie Austin Maternity"] and c.count("#mkVault") == 0
         and c.count("#mkSingles") == 0 and c.count("#mkMore") == 0, (s["labText"], [r["b"] for r in s["rows"]]))
    case("a search box marked data-nomag gets no glass (a page that draws its own)",
         c.js("(() => { const i = document.createElement('input'); i.type = 'search'; i.setAttribute('data-nomag', ''); document.body.append(i);"
              " const g = getComputedStyle(i).backgroundImage; i.remove(); return g; })()") == "none")
    c.key("Escape")
    c.wait_for("document.getElementById('mk').hidden", 5)
    for make, title in (("carousel", "Create a carousel"), ("stories", "Create your stories")):
        cd.open_box(c, make)
        s = cd.box_state(c)
        case("%s: the same two buttons on top and the same line" % title, s["title"] == title and s["sub"] == SUB and len(s["top"]) == 2
             and s["top"][0].startswith("+ " + NEW) and s["top"][1].startswith("+ " + SINGLE), s["top"])
        c.key("Escape")
        c.wait_for("document.getElementById('mk').hidden", 5)
    case("no page errors, nothing asked of the internet", not c.page_errors() and not c.outside_requests(), (c.page_errors()[:2], c.outside_requests()[:2]))


def check_recent(c, w):
    make_extra(w)
    try:
        c.open(w.url("/home"))
        cd.ready(c)
        cd.open_box(c, "carousel")
        c.wait_for("!!document.getElementById('mkMore')", 15)
        s = cd.box_state(c)
        names = [r["b"] for r in s["rows"]]
        case("ten post kits: six rows, the ones worked on last (by the newest change in each kit's hidden folder), newest first",
             names == ["Extra 8", "Extra 7", "Extra 6", "Extra 5", "Extra 4", "Extra 3"], names)
        case("...Extra 1, with the newest DATE but worked on 40 days ago, is left out: it is the work that counts, not the shoot's date", "Extra 1" not in names)
        case("...and \"Search to find any of your 10 post kits.\" under them, the label over them, the search there",
             c.text("#mkMore") == "Search to find any of your 10 post kits." and s["lab"] and s["find"], c.text("#mkMore"))
        c.click("#mkF")
        c.type_text("extra 1")
        time.sleep(0.3)
        s = cd.box_state(c)
        case("searching finds through every post kit (Extra 1, outside the six), and the label and the line hide while a search is typed",
             [r["b"] for r in s["rows"]] == ["Extra 1"] and not s["lab"] and c.count("#mkMore") == 0, [r["b"] for r in s["rows"]])
        c.key("Meta+a")
        c.type_text("hannah")
        time.sleep(0.3)
        s = cd.box_state(c)
        case("...Hannah too, by name", [r["b"] for r in s["rows"]] == ["Hannah"], [r["b"] for r in s["rows"]])
        c.key("Meta+a")
        c.key("Backspace")
        time.sleep(0.3)
        s = cd.box_state(c)
        case("the search cleared: the six are back, with the label and the line", len(s["rows"]) == 6 and s["lab"] and c.count("#mkMore") == 1, len(s["rows"]))
        c.key("Escape")
        c.wait_for("document.getElementById('mk').hidden", 5)
    finally:
        for name in EXTRA:
            shutil.rmtree(str(w.content / name), ignore_errors=True)


def check_back(c, w):
    c.open(w.url("/home"))
    cd.ready(c)
    n0 = c.js("history.length")
    case("before the window opens: no window entry in the history", c.js("!(history.state && history.state.mk)") is True)
    cd.open_box(c, "reel")
    n1 = c.js("history.length")
    case("the window open: ONE history entry of its own ({mk: 1}), the history grown by one at most (an entry the box left is taken over)",
         c.js("history.state && history.state.mk === 1") is True and n0 <= n1 <= n0 + 1, (n0, n1))
    c.js("history.back()")
    c.wait_for("document.getElementById('mk').hidden", 5)
    case("the browser's Back closes the window, and the entry is gone", c.js("document.getElementById('mk').hidden && !(history.state && history.state.mk)") is True)
    cd.open_box(c, "reel")
    case("opened again: one entry again, not two", c.js("history.state && history.state.mk === 1") is True and c.js("history.length") == n1, (n1, c.js("history.length")))
    c.click("#mkX")
    c.wait_for("document.getElementById('mk').hidden", 5)
    time.sleep(0.3)
    case("× closes it and drops its entry too (no dead Back press left behind)", c.js("!(history.state && history.state.mk)") is True)
    cd.open_box(c, "reel")
    c.key("Escape")
    c.wait_for("document.getElementById('mk').hidden", 5)
    time.sleep(0.3)
    case("Escape the same", c.js("!(history.state && history.state.mk)") is True)
    # Back inside a step: the captions question (the box's own code, unused by the tiles since v34) goes back to the list
    c.js("MK.open('captions', null)")
    c.wait_for("!document.getElementById('mk').hidden && document.querySelectorAll('#mkL .mkr').length >= 2", 10)
    c.click("#mkL .mkr[data-kit=%s]" % json.dumps(B))
    c.wait_for("!document.getElementById('mkAsk').hidden", 10)
    c.js("history.back()")
    c.wait_for("document.getElementById('mkAsk').hidden && !document.getElementById('mkL').hidden", 5)
    case("Back inside a step goes back to the list first, the window still open, with its entry back",
         c.js("!document.getElementById('mk').hidden && document.getElementById('mkAsk').hidden") is True and c.js("history.state && history.state.mk === 1") is True)
    c.js("history.back()")
    c.wait_for("document.getElementById('mk').hidden", 5)
    case("...and a second Back closes it", c.js("document.getElementById('mk').hidden") is True)
    # the box (Lane L's) is opened with onBack, only and kind; onBack brings this window back where it was
    c.js("window.__box = null; window.open_new_kit_box = o => { window.__box = o; };")
    for make, button, want in (("reel", "#mkNew", {"mode": "kit", "make": "reel"}), ("reel", "#mkOne", {"mode": "single", "only": "reel"}),
                               ("carousel", "#mkOne", {"mode": "single", "kind": "carousel"}), ("stories", "#mkOne", {"mode": "single", "kind": "stories"}),
                               ("carousel", "#mkNew", {"mode": "kit", "make": "carousel"})):
        cd.open_box(c, make)
        c.click(button)
        c.wait_for("!!window.__box", 5)
        o = c.js("(() => { const o = window.__box; return {mode: o.mode, make: o.make, only: o.only, kind: o.kind, onBack: typeof o.onBack, onClose: typeof o.onClose}; })()")
        got = {k: o[k] for k in ("mode", "make", "only", "kind") if o.get(k) is not None}
        case("Create %s, %s: the box is opened with %s, onBack and onClose (the contract with Lane L)" % (make, "Build a new post kit" if button == "#mkNew" else "Create a single post", json.dumps(want)),
             got == want and o["onBack"] == "function" and o["onClose"] == "function" and c.js("document.getElementById('mk').hidden") is True, o)
        c.js("window.__box.onBack()")
        c.wait_for("!document.getElementById('mk').hidden", 5)
        s = cd.box_state(c)
        case("...the box's Back brings this window back, on Create %s, with its one history entry" % make,
             s["title"] == cd.TITLES[make] and c.js("history.state && history.state.mk === 1") is True and c.js("history.length") <= n1 + 1, (s["title"], c.js("history.length")))
        c.js("window.__box = null")
        c.key("Escape")
        c.wait_for("document.getElementById('mk').hidden", 5)
        time.sleep(0.2)
    # fix round, Dec 2: × on the box (its onClose) with the window still closed drops the window's entry too
    cd.open_box(c, "reel")
    c.click("#mkNew")
    c.wait_for("!!window.__box", 5)
    case("Build a new post kit: the window steps aside and its entry is still there under the box",
         c.js("document.getElementById('mk').hidden && !!(history.state && history.state.mk)") is True)
    c.js("window.__box.onClose()")
    time.sleep(0.5)
    case("...× on the box (onClose): the window's entry goes too, so the next Back leaves home (no dead press)",
         c.js("document.getElementById('mk').hidden && !(history.state && history.state.mk)") is True, c.js("JSON.stringify(history.state)"))
    c.js("window.__box = null")
    # the one test for the box: only NewKitBox.open (version 12's name), no open_new_kit_box
    c.js("window.open_new_kit_box = undefined; window.NewKitBox = {open: o => { window.__box = o; }};")
    cd.open_box(c, "carousel")
    case("with only NewKitBox.open on the page, Create a carousel still offers Create a single post, with the box's words, and no older single-post rows",
         c.js("!document.getElementById('mkOne').hidden && document.querySelector('#mkOne b').textContent === %s && !document.getElementById('mkSingles')" % json.dumps(SINGLE)) is True)
    c.click("#mkOne")
    c.wait_for("!!window.__box", 5)
    case("...and the press opens that box, with kind carousel", c.js("window.__box && window.__box.mode === 'single' && window.__box.kind === 'carousel'") is True)
    c.js("window.__box = null")
    c.js("history.state && history.state.mk && history.back()")
    time.sleep(0.4)
    case("no page errors through all of it", not c.page_errors(), c.page_errors()[:3])


def check_leave(c, w):
    """Fix round, Dec 2 (section 18): leaving home through a post kit row takes the window's history entry with it,
    so Back from the next page lands on home with the window closed, and the Back after that leaves home."""
    c.open(w.url("/backups"))
    time.sleep(0.5)
    c.open(w.url("/home"))
    cd.ready(c)
    n0 = c.js("history.length")
    cd.open_box(c, "carousel")
    c.wait_for("document.querySelectorAll('#mkL a.mkr').length >= 1", 10)
    href = c.js("document.querySelector('#mkL a.mkr').getAttribute('href')")
    c.click("#mkL a.mkr")
    c.wait_for("location.pathname !== '/home'", 15)
    case("a post kit row opens its page (%s)" % href, c.js("location.pathname + location.search").startswith(href), c.js("location.href"))
    case("...the window's own history entry went before the page was left: one entry more than home had, not two",
         c.js("history.length") == n0 + 1, (n0, c.js("history.length")))
    c.js("history.back()")
    c.wait_for("location.pathname === '/home'", 15)
    time.sleep(0.8)
    case("Back from that page: home, the window closed, no window entry left", c.js("document.getElementById('mk').hidden && !(history.state && history.state.mk)") is True,
         c.js("JSON.stringify(history.state)"))
    c.js("history.back()")
    c.wait_for("location.pathname !== '/home'", 15)
    case("...and the next Back leaves home (no dead press)", c.js("location.pathname") == "/backups", c.js("location.pathname"))
    # coming back to home on a window entry left by some other way out (a page loaded again on it): the entry goes
    c.open(w.url("/home"))
    cd.ready(c)
    c.js("history.pushState({mk: 1}, ''); location.reload()")
    time.sleep(1.5)
    c.wait_for("location.pathname === '/home' && !!document.getElementById('mk')", 15)
    time.sleep(0.8)
    case("home loaded again on a window entry with the window closed: the entry is dropped", c.js("!(history.state && history.state.mk)") is True,
         c.js("JSON.stringify(history.state)"))
    case("no page errors", not c.page_errors(), c.page_errors()[:3])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9990)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    if os.name == "nt" or not shutil.which("sips"):
        skip("the pretend kits are drawn with the Mac's own sips: nothing here runs on this computer")
        return 0
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="home-v36-check-", dir="/private/tmp")).resolve()
    work = base / time.strftime("run-%H%M%S")
    w = v28.World(work, a.port)
    w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none")
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=TODAY, ASSISTANT_TEST_OPEN="front", STUDIO_CARD_FOR_TESTS="none",
                      STUDIO_NO_WINDOWS_FOR_TESTS="1", FACES_PRETEND=str(w.pretend), PHOTO_WORDS_PRETEND="none")
    try:
        w.build()
        for k in (A, B):
            w.previews(k)
        sys.path.insert(0, str(SCRIPTS))
        import home
        case("the test's own scratch home, never the real one", Path(home.HOME) == w.home and ".studio" not in str(home.HOME))
        group("the words, the tiles, worked() and the glass", check_words, w)
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the window in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            w.start()
            with chrome_drive.Chrome(work=str(work), size=(1440, 900)) as c:
                group("the Create window", check_window, c, w)
                group("the six post kits worked on last, and the search", check_recent, c, w)
                group("Back, and the box's onBack, only and kind", check_back, c, w)
                group("Back after leaving through a post kit row", check_leave, c, w)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
