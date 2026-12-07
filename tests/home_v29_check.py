#!/usr/bin/env python3
"""The home page after Nicole's v29 (her pages/home-preview.html, section 1.2): posts first.

(Since her v30, Nov 21, the layout is her new look: the hello, Turn your shoots into posts with four tiles and the
button, then My posting queue beside Back up a card and My editing queue. This test holds posts first in that shape;
tests/home_v30_check.py holds the rest of v30.)

    python3 tests/guard.py 3000 python3 tests/home_v29_check.py [--port 9930] [--work <a folder to keep>] [--no-chrome]

What it holds, on the pretend Assistant tests/home_v28_check.py builds (two pretend kits from fake_kit.py, a scratch
STUDIO_HOME, pretend records, a card that "is in" by a test switch; nothing of the real ~/.studio, no real kit, no
/Volumes, no window on the screen):
  * the order, top to bottom: the hello, the big Turn your shoots into posts card, My posting queue full width,
    the heading Also in your Assistant, Back up a card and My editing queue side by side, the monthly recap card
    (since v38: Back up a card and My editing queue stacked on the left, My posting queue on the right, then the
    Your posting calendar bar; the recap card is off home);
  * the big card's one button: "See all my post kits →" with post kits, "Create your post kits →" with none, a
    plain link to the post kits screen either way; the box beside it ("Newest: ..." / "No post kits yet");
  * no list of post kits on the home page: the big card holds its title, its line, its button and the one Newest
    box and nothing else, and no other kit's name or link is anywhere on the cards;
  * what went: the step numbers, "Your workflow", "Start wherever you are...", the three old button labels, and
    the "Step 1 of your workflow" eyebrow on the Back up a card screen;
  * her words compared with her own page, both ways, when her handoff is on this computer (reference-private/,
    never pushed); a SKIP line where it is not;
  * in a HIDDEN Chrome: the sections where they should be (the big card and the posting queue full width, the two
    small cards side by side and smaller), each card going where it went before with its press recorded for the
    chat (home.py pending), the big card itself not a press, the page with no post kits, and phone width with no
    sideways scroll.

The page server and the hidden Chrome are this test's own and are stopped at the end. Every line says PASS, FAIL
or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac (the pretend kits are drawn
with sips).
"""
import argparse
import html as html_mod
import json
import os
import re
import shutil
import subprocess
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
import home_v28_check as v28  # noqa: E402  (its pretend Assistant: World, at, text_of, box_words)
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/nicole_nov22.py
import nicole_nov22  # noqa: E402  Nicole, Nov 22: everything is the Assistant

TODAY = v28.TODAY
A, B = v28.A, v28.B
# (also_h: gone in her v30. s3_p, s3_create and s3_see: her v34, Nov 30, changed the line under the heading to
# "Turn your shoot into reels, carousels, and stories." and took the button under the tiles away, so those three are
# no longer compared with her v29 page; V34_LINE and V34_GONE hold what her v34 says instead.)
# (s4_n, s4_p and s4_go: her v39, Dec 7, calls the posting queue's card Your grid; V39_GRID holds what it says.)
V39_GRID = ["Your grid", "A quick look at your feed, and what's coming next.", "See your grid →"]
LAYOUT_KEYS = ("s3_n", "s1_n", "s1_p", "s2_n", "s2_p")
V34_LINE = "Turn your shoot into reels, carousels, and stories."
V34_TILES = ["Post kits", "Reels", "Carousels", "Stories"]   # v36 section 16 (Nicole, Dec 1): Post kits first
V34_GONE = ("See all my post kits", "Create your post kits", "captions.")
GONE_KEYS = ("wf_h", "wf_say", "s1_go", "s2_go", "s3_go")
GONE_LINES = ("Your workflow", "Start wherever you are", "Back up →", "Open my editing queue →", "Make posts →")

# Lines of her preview page that are NOT on ours, on purpose, and why.
HERS_NOT_OURS = {
    "Home preview": "her preview page's title",
    "Preview of a new layout: making posts first, everything else supporting it. Nothing else is changed.": "her preview banner (test-only)",
    "Trying ideas:": "test-only (the link to her samples page)",
    "animation samples": "test-only",
    "·": "the dot before her samples link",
    # her v30 (Nov 21, pages/home-new-look.html) took these off: the hello's corner link, the heading (hers hides
    # it), Watch's arrow, and the Newest box beside the button
    "↻ Another hello": "gone in her v30",
    "Also in your Assistant": "gone in her v30 (hers hides the heading)",
    "▶ Watch": "her v30 reads Watch",
    # her v34 (Nov 30): Captions is off the home page, and the button under the tiles went (the Post kits tile does its job)
    "Turn your shoot into reels, carousels, stories, and captions.": "her v34 reads: Turn your shoot into reels, carousels, and stories.",
    # her v39 (Dec 7, one set of dates): the posting queue's card is Your grid
    "My posting queue": "her v39 reads Your grid",
    "Your posts ready to go, and how your grid will look.": "her v39 reads: A quick look at your feed, and what's coming next.",
    "Open my posting queue →": "her v39 reads See your grid",
    "Create your post kits →": "gone in her v34 (the Post kits tile opens the post kits screen)",
}


def skip(line):
    print("SKIP  " + line, flush=True)


def her_page():
    for r in (ROOT / "reference-private", ROOT.parent / "hf-tools" / "reference-private"):
        for f in sorted(r.glob("nicole-handoff-v29-*/unpacked/Carousel designer and reel picker/pages/home-preview.html")):
            return f
        for f in sorted(r.glob("nicole-handoff-v29-*/Carousel designer and reel picker/pages/home-preview.html")):
            return f
    return None


def flat(markup):
    return [t.strip() for t in html_mod.unescape(re.sub(r"<[^>]+>", "¦", re.sub(r"</?em>", "", markup))).split("¦") if t.strip()]


def part(page, start, end):
    return page.split(start, 1)[1].split(end, 1)[0]


class Kits:
    """The pretend kits put away for a moment (moved inside the test's own folder, then moved back)."""
    def __init__(self, w):
        self.w, self.away = w, w.work / "kits-away"

    def __enter__(self):
        self.away.mkdir(exist_ok=True)
        for k in (A, B):
            (self.w.content / k).rename(self.away / k)

    def __exit__(self, *a):
        for k in (A, B):
            (self.away / k).rename(self.w.content / k)


def check_layout(w, home):
    v28.at(TODAY, "EOS_DIGITAL:233")
    f = home.facts()
    page = home.page_html()
    marks = ["<section class='hello'", "id='s3'", "id='tiles'", "id='kitsTile'", "class='also'", "id='s1'", "id='s2'", "id='s4'", "id='pcal'"]
    order = [page.find(m) for m in marks]
    case("top to bottom (her v30, v34, v38): the hello, Turn your shoots into posts, the tiles (Post kits the first of them since v36), Back up a card and My editing queue, then My posting queue (v38), the Your posting calendar bar (v38: in place of the recap card)",
         -1 not in order and order == sorted(order), dict(zip(marks, order)))
    case("each of those is on the page once", all(page.count(m) == 1 for m in marks), [m for m in marks if page.count(m) != 1])
    case("two pretend post kits are there, the newer one is Katie's", f["kits"] == 2 and f["newest"]["short"] == "Katie Austin Maternity", (f["kits"], f["newest"]))
    big = part(page, "<section id='s3'>", "</section>")
    case("Turn your shoots into posts: its title, her v34 line, the four tiles (no Captions; Post kits first since v36); nothing else (no Newest box: her v30; no button: her v34)",
         flat(big) == ["Turn your shoots into posts", V34_LINE] + V34_TILES, flat(big))
    case("... Post kits is a plain link to the post kits screen (where the button went), and a press on it is recorded as posts",
         "<a class='tl' id='kitsTile' href='/make-posts' data-go='kits' data-item='posts'" in big and "<button" not in big and "kitsBtn" not in page
         and not any(g in page.split("<div class='mk'", 1)[0] for g in V34_GONE))
    case("... the section itself is not a link or a button (only its tiles and its button are presses)", "data-item" not in page.split("id='s3'", 1)[0].rsplit("<", 1)[1])
    cards = page.split("id='s3'", 1)[1].split("id='pcal'", 1)[0]     # v38: the calendar bar follows the cards (the recap card is off home)
    case("no list of post kits on the home page: the other kit's name is on no card, and nothing links to a post kit",
         "Hannah" not in part(page, "id='s3'", "id='s4'") and "/content/" not in cards and "Post kit.html" not in cards and "Newest:" not in cards
         and sorted(set(re.findall(r"href='([^']*)'", cards))) == ["/backups", "/calendar?view=grid", "/make-posts"], re.findall(r"href='([^']*)'", cards))
    post = part(page, "<a class='pq' id='s4'", "</a>")
    case("Your grid (v39: the posting queue's card), with her words, its box, its label and the little row of their grid",
         flat("<" + post)[:2] == V39_GRID[:2]
         and V39_GRID[2] in flat("<" + post) and flat("<" + post)[-1] == "Your grid, newest first"
         and "data-item='posting' href='/calendar?view=grid'" in post and "id='n4'" in post, flat("<" + post))
    also = part(page, "<div class='also'>", "</button></div>")
    words = flat(also)
    case("Back up a card and My editing queue with their same words and boxes (no heading over them: hers hides it)",
         "Also in your Assistant" not in page
         and words[0:2] == ["Back up a card", "Copies your card to your drive, checks every photo, and sorts it into shoots."]
         and words[2] == "See all my backups"            # the link to the list, on the card (Nicole's v31)
         and words[3:5] == ["A card is in", "EOS_DIGITAL · about 233 files"]
         and words[6:8] == ["My editing queue", "The shoots you need to edit and when they're due."]
         and "id='n1'" in also and "id='n2'" in also, words)
    case("Back up a card opens its box on this page (her v31: a button, with See all my backups as the link to the list) and the editing queue as before (a button), recorded as backup and queue",
         "<div class='row live' id='s1' data-item='backup' role='button' tabindex='0' aria-haspopup='dialog'>" in also and "<a class='seeall' id='seeAll' href='/backups'>See all my backups</a>" in also
         and "<button class='row' id='s2' data-item='queue' type='button'>" in also
         and "<span id='editingWords' hidden></span>" in also and "$('s2').onclick = () => assistant('/queue-url', $('editingWords'), W.opening_queue);" in page)
    case("what went: the step numbers, Your workflow, Start wherever you are, and the three old button labels",
         not any(g in page for g in GONE_LINES) and "class='k'" not in page and "flow4" not in page and not any(k in home.WORDS for k in GONE_KEYS), [g for g in GONE_LINES if g in page])
    case("her v34 words are kept with her words: the line under the heading, and Post kits as one word in the list (the button's two labels are gone)",
         home.WORDS.get("s3_p") == V34_LINE and home.WORDS.get("t_kits") == "Post kits" and not any(k in home.WORDS or k in home.OUR_WORDS for k in ("s3_create", "s3_see", "t_captions")))
    case("no serif, no em dash, never Claude, nothing from the internet", "serif" not in page.replace("sans-serif", "") and "Fraunces" not in page and "—" not in page and "claude" not in page.lower()
         and "https://" not in page and "http://" not in page)
    case("her accent words are in the page's own font, her one accent colour, not italic", "h1.big em{font:inherit;font-style:normal;color:var(--accent)}" in page)
    case("now_boxes still gives the boxes in the order backup, editing queue, (none for posts since v30), posting queue",
         [v28.box_words(page, n)[0][:6] for n in (1, 2, 4)] == ["A card", "2 shoo", "Next u"] and "id='n3'" not in page, [v28.box_words(page, n) for n in (1, 2, 4)])
    # no post kits
    with Kits(w):
        f0 = home.facts()
        page0 = home.page_html()
    big0 = part(page0, "<section id='s3'>", "</section>")
    case("with no post kits the section is the same (her v34: no Create your post kits button; Post kits is the same plain link to the screen that says how to make one), and the tiles have no photos to show",
         f0["kits"] == 0 and f0["newest"] is None and f0["tiles"] == [] and f0["hello_photos"] == []
         and flat(big0) == ["Turn your shoots into posts", V34_LINE] + V34_TILES
         and "<a class='tl' id='kitsTile' href='/make-posts' data-go='kits' data-item='posts'" in big0 and "Create your post kits" not in page0, flat(big0))
    case("... and the kits are back afterwards", home.facts()["kits"] == 2)
    # a card that is not in
    v28.at(TODAY)
    case("no card in: Back up a card is not marked live", "<div class='row' id='s1' data-item='backup' role='button'" in home.page_html())
    # the stale eyebrow
    import home_base
    bk = home_base.backups_html()
    case("the backups screen (Your backups. since her v31) no longer says Step 1 of your workflow, and has no empty eyebrow",
         "Step 1 of your workflow" not in bk and "of your workflow" not in part(bk, "<body", "<script") and "b_eyebrow" not in home_base.WORDS and "eyebrow" not in part(bk, "<div class='head'>", "<div class='where'") and "<h1>Your <em>backups</em></h1>" in bk)   # (her v35 heading and markup)
    stale = []
    for p in sorted(SCRIPTS.glob("*.py")):
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if "of your workflow" in line and "m_eyebrow" not in line and not line.lstrip().startswith("#"):
                stale.append("%s:%d" % (p.name, n))
    case("no other screen says Step N of your workflow (the Make posts screen's is left for the stage that reworks it)", not stale, stale)


def check_her_words(w, home):
    hers = her_page()
    if not hers:
        skip("her words compared with her own page, both ways: her v29 handoff is not on this computer")
        return
    v28.at(TODAY, "EOS_DIGITAL:233")
    page = home.page_html()
    raw = nicole_nov22.read(hers)   # Nicole, Nov 22: everything is the Assistant
    body = raw.split("</style>", 1)[1].split("<script", 1)[0]
    theirs = flat("<title>" + raw.split("<title>", 1)[1].split("</title>", 1)[0] + "</title>" + body)
    ours = "¦" + "¦".join(flat(page.split("<script", 1)[0]) + flat("¦".join(home.WORDS.values()))) + "¦"
    gone, left = [], set()
    for t in theirs:
        if t in HERS_NOT_OURS:
            left.add(t)
        elif re.fullmatch(r"[\d\W]+", t) or ("¦" + t + "¦") in ours or ("¦" + t.replace("Your ,", "Your {year},") + "¦") in ours or t in ("Your", ", wrapped.", "wrapped."):
            continue
        else:
            gone.append(t)
    case("every line her preview page shows is on ours, whole, but for the ones left out on purpose (%d lines of hers)" % len(theirs), not gone, gone[:6])
    case("... and those are exactly her test-only lines", left == set(HERS_NOT_OURS), sorted(set(HERS_NOT_OURS) - left))
    hers_all = "¦" + "¦".join(theirs) + "¦" + raw
    lost = [k for k in LAYOUT_KEYS if ("¦" + re.sub(r"</?em>", "", home.WORDS[k]) + "¦") not in hers_all and html_mod.escape(re.sub(r"</?em>", "", home.WORDS[k])).replace("→", "&rarr;") not in raw]
    case("every line of the new layout on ours is on her page, word for word (%d lines of ours)" % len(LAYOUT_KEYS), not lost, lost)
    case("... her v29 page still had the button (Create with none, See all my post kits once there are some); her v34 took it away, and ours has none",
         ">Create your post kits &rarr;</a>" in raw and "if (kits.length) $('kitsBtn').innerHTML = 'See all my post kits &rarr;';" in raw and "kitsBtn" not in page)
    hers_order = [raw.find(x) for x in ('id="hello"', 'id="s3"', 'id="s4"', "Also in your Assistant", 'id="s1"', 'id="s2"', 'id="rc"')]
    case("... and her page's order is the order ours is held to", -1 not in hers_order and hers_order == sorted(hers_order), hers_order)
    case("her small cards have no button label, as ours", 'class="go"' not in part(raw, '<div class="also">', "</div>\n  </div>"))


def pending(w):
    r = subprocess.run([sys.executable, str(SCRIPTS / "home.py"), "pending"], env=w.env, capture_output=True, text=True, timeout=60)
    try:
        return [x["item"] for x in json.loads(r.stdout)]
    except ValueError:
        return ["?" + (r.stdout + r.stderr)[-200:]]


def clicks(w):
    try:
        return [c["item"] for c in json.loads((w.home / "journey.json").read_text(encoding="utf-8"))["clicks"]]
    except (OSError, ValueError, KeyError):
        return []


def check_browser(c, w):
    c.init_script("window.__asked = []; (function(){ const f = window.fetch; window.fetch = function(u, o){ window.__asked.push(String(u)); "
                  "if (String(u).startsWith('/queue-url')) return Promise.resolve(new Response(JSON.stringify({words: 'Pretend: the editing queue would open here.'}), {headers: {'Content-Type': 'application/json'}})); "
                  "return f.apply(this, arguments); }; })();")
    c.cdp("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})

    def home_page(path="/home", photos=True):
        c.open(w.url(path))
        c.wait_for("!!document.getElementById('s3') && " + ("document.querySelectorAll('.hello .bgs img.on').length > 0" if photos else "!!document.querySelector('.hello .tx h2')"), 20)
        time.sleep(0.5)

    home_page()
    R = "(id => { const r = (typeof id === 'string' ? document.querySelector(id) : id).getBoundingClientRect(); return {t: Math.round(r.top + scrollY), l: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height)}; })"
    m = c.js("(() => { const R = %s; return {hello: R('#hello'), s3: R('#s3'), tiles: R('#tiles'), s4: R('#s4'), s1: R('#s1'), s2: R('#s2'), pcal: R('#pcal'), btn: R('#kitsTile')}; })()" % R)
    tops = [m[k]["t"] for k in ("hello", "s3", "tiles", "s1", "pcal")]
    case("on the screen, top to bottom: the hello, Turn your shoots into posts, the tiles, the cards, the Your posting calendar bar (v38; her v34: no button between)", tops == sorted(tops) and len(set(tops)) == len(tops), tops)
    case("... Post kits is the first tile (v36 section 16), in the tiles' row, at the left", m["btn"]["t"] == m["tiles"]["t"] and abs(m["btn"]["l"] - m["tiles"]["l"]) <= 1, (m["btn"], m["tiles"]))
    case("v38: Back up a card and My editing queue stacked on the left, My posting queue on the right (back up, edit, then post)",
         m["s4"]["t"] == m["s1"]["t"] and m["s4"]["l"] >= m["s1"]["l"] + m["s1"]["w"] and m["s2"]["t"] >= m["s1"]["t"] + m["s1"]["h"] and abs(m["s1"]["l"] - m["s2"]["l"]) <= 1, (m["s4"], m["s1"], m["s2"]))
    sizes = c.js("['#s3 h1', '#s4 .n', '#s1 .n', '#s2 .n'].map(s => parseFloat(getComputedStyle(document.querySelector(s)).fontSize))")
    case("the titles: Turn your shoots into posts the biggest, the three cards the same size (v39)", sizes[0] > sizes[1] == sizes[2] == sizes[3], sizes)
    st = c.js("(() => { const b = getComputedStyle(document.querySelector('#kitsTile b')); const e = getComputedStyle(document.querySelector('#s3 h1 em')); return {fg: b.color, text: document.getElementById('kitsTile').textContent, btn: document.querySelectorAll('#kitsBtn, .go-row').length, font: e.fontFamily, style: e.fontStyle, color: e.color, k: document.querySelectorAll('.k').length}; })()")
    case("the fourth tile reads Post kits in white, and there is no button under the tiles (her v34)", st["text"] == "Post kits" and st["fg"] == "rgb(255, 255, 255)" and st["btn"] == 0, st)
    case("the accent words are in Helvetica (her v30), not italic, in her one accent; no numbers on the cards",
         st["font"].startswith('"Helvetica Neue"') and "Fraunces" not in st["font"] and st["style"] == "normal" and st["color"] == "rgb(217, 96, 58)" and st["k"] == 0, st)
    case("a card is in: Back up a card is marked live", c.js("document.getElementById('s1').classList.contains('live')") is True)
    case("no kit is listed: no kit's name in Turn your shoots into posts, and nothing links to a post kit",
         "Katie" not in c.js("document.getElementById('s3').innerText") and "Hannah" not in c.js("document.getElementById('s3').innerText")
         and c.js("document.querySelectorAll(\"a[href*='content/'], a[href*='kit=']\").length") == 0)
    # presses: where each goes, and that the chat hears of it
    before = len(clicks(w))
    c.click("#s3 h1")
    time.sleep(0.4)
    case("a press on the heading itself goes nowhere and records nothing", c.js("location.pathname") == "/home" and len(clicks(w)) == before)
    c.click("#kitsTile")
    c.wait_for("location.pathname === '/make-posts'", 15)
    chrome_drive.wait_until(lambda: clicks(w)[before:] == ["posts"], 10, what="the press recorded")
    case("the Post kits tile opens the post kits screen (no 'which shoot?' box), and the press is recorded as posts", c.js("location.pathname") == "/make-posts" and clicks(w)[before:] == ["posts"], clicks(w)[before:])
    home_page()
    c.click("#s4")
    c.wait_for("location.pathname === '/calendar'", 15)
    chrome_drive.wait_until(lambda: clicks(w)[before:] == ["posts", "posting"], 10, what="the press recorded")
    case("Your grid opens the calendar on its grid (v39), recorded as posting", c.js("location.search") == "?view=grid" and clicks(w)[before:] == ["posts", "posting"], clicks(w)[before:])
    home_page()
    # (the card itself opens the Back up a card box since her v31: tests/backup_popup_check.py presses it, on pretend
    # drives. Here only its link to the list, so this test never looks at the drives that are really plugged in.)
    c.click("#seeAll")
    c.wait_for("location.pathname === '/backups'", 15)
    chrome_drive.wait_until(lambda: clicks(w)[before:] == ["posts", "posting", "backup"], 10, what="the press recorded")
    case("See all my backups, on the Back up a card card, opens the list, recorded as backup", c.js("location.pathname") == "/backups" and clicks(w)[before:] == ["posts", "posting", "backup"], clicks(w)[before:])
    case("... and that screen has no Step 1 of your workflow over its heading", "of your workflow" not in c.js("document.body.innerText") and c.js("document.querySelectorAll('.head .eyebrow').length") == 0
         and c.js("document.querySelector('.head h1').textContent") == "Your backups")       # (her v35 heading: no full stop)
    home_page()
    c.js("window.__asked.length = 0")
    c.click("#s2")
    c.wait_for("!!document.querySelector('#s2 .note') && document.querySelector('#s2 .note').textContent.startsWith('Pretend')", 10)
    chrome_drive.wait_until(lambda: clicks(w)[before:] == ["posts", "posting", "backup", "queue"], 10, what="the press recorded")
    case("My editing queue asks for the queue as before, what comes back shows on the card, recorded as queue",
         "/queue-url" in c.js("window.__asked") and c.js("document.querySelector('#s2 .note').textContent") == "Pretend: the editing queue would open here."
         and c.js("getComputedStyle(document.querySelector('#s2 .note')).display") != "none" and clicks(w)[before:] == ["posts", "posting", "backup", "queue"], clicks(w)[before:])
    # (a press on the Back up a card card is answered by the page since Nov 23: its box starts the backup itself,
    # so it is kept in the record and never handed to the chat, as a tile's press is not)
    case("home.py pending tells the chat the three it still explains, in the order pressed; the backup card's press is the page's own",
         pending(w)[-3:] == ["posts", "posting", "queue"] and "backup" not in pending(w), pending(w))
    # a phone
    c.phone(390, 844)
    home_page()
    time.sleep(0.4)
    p = c.js("(() => { const R = %s; const fits = s => { const r = document.querySelector(s).getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth + 0.5; }; "
             "return {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, cols: getComputedStyle(document.querySelector('.low')).gridTemplateColumns.split(' ').length, "
             "s4: R('#s4'), s1: R('#s1'), s2: R('#s2'), fits: ['#s3', '#tiles', '#kitsTile', '#s4', '#s1', '#s2'].map(fits)}; })()" % R)
    case("at phone width: no sideways scroll, every card and the Post kits tile whole on the screen, the cards one under the other in the same order (v38)",
         p["sw"] <= p["cw"] and all(p["fits"]) and p["cols"] == 1 and p["s2"]["t"] >= p["s1"]["t"] + p["s1"]["h"] and p["s4"]["t"] >= p["s2"]["t"] + p["s2"]["h"], p)
    # no post kits, in the browser (the page reads everything fresh on each load)
    with Kits(w):
        home_page(photos=False)
        q = c.js("({b: document.getElementById('kitsTile').textContent, href: document.getElementById('kitsTile').getAttribute('href'), n3: !!document.getElementById('n3'), "
                 "imgs: document.querySelectorAll('#tiles img[src], .hello img[src]').length, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
    case("with no post kits (phone width): the Post kits tile, the same link, grey tiles with no photo, still no sideways scroll",
         q["b"] == "Post kits" and q["href"] == "/make-posts" and not q["n3"] and q["imgs"] == 0 and q["sw"] <= q["cw"], q)


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards (default: a throwaway one, removed at the end)")
    ap.add_argument("--port", type=int, default=9930)
    ap.add_argument("--no-chrome", action="store_true", help="everything but the page in a browser")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    if os.name == "nt" or not shutil.which("sips"):
        skip("the pretend kits are drawn with the Mac's own sips: nothing here runs on this computer")
        return 0
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="home-v29-check-", dir="/private/tmp")).resolve()
    work = base / time.strftime("run-%H%M%S")
    w = v28.World(work, a.port)
    w.env["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=TODAY, ASSISTANT_TEST_OPEN="front", STUDIO_CARD_FOR_TESTS="none", STUDIO_NO_WINDOWS_FOR_TESTS="1", FACES_PRETEND=str(w.pretend))
    try:
        w.build()
        # home_v28_check's pretend posting record carries a broken piece on purpose (the home page must still come);
        # the posting queue's own page is opened here, so this test's record is a clean one
        w.posting(pieces=[
            {"id": "p1", "shoot_name": "Hannah", "kind": "reel", "status": "posted", "posted_at": "2026-11-14T18:00:00"},
            {"id": "p5", "shoot_name": "Katie Austin Maternity", "kind": "reel", "status": "green", "slot": 1, "date": TODAY, "thumb": "posting-thumbs/p5.jpg"},
            {"id": "p7", "shoot_name": "Hannah", "kind": "carousel", "status": "green", "slot": 2, "date": "2026-11-20"}])
        sys.path.insert(0, str(SCRIPTS))
        import home
        case("the test's own scratch home, never the real one", Path(home.HOME) == w.home and ".studio" not in str(home.HOME))
        group("the layout, posts first", check_layout, w, home)
        group("her words, both ways", check_her_words, w, home)
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            w.start()
            case("the page server is this test's own (port %d)" % w.port, a.port <= w.port < a.port + 20)
            with chrome_drive.Chrome(work=str(work), size=(1280, 1000)) as c:
                group("the page in a browser", check_browser, c, w)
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
