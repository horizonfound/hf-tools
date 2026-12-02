#!/usr/bin/env python3
"""Version 11 as ONE thing: what Nicole's v32, v33 and v34 do TOGETHER, where each was built by a builder of its own.

    /usr/bin/lockf -t 5400 <the chrome.lock> python3 tests/guard.py 3000 python3 tests/v34_whole_check.py [--port 10200] [--work <a folder to keep>] [--no-chrome]

Each lane has its own test (home_photos_check, kit_ready_check, bring_older_designs_check, talking_v34_check,
one_video_check). This one holds only what CROSSES them, on the pretend Assistant tests/home_v28_check.py builds
(two pretend kits drawn with sips, a scratch STUDIO_HOME, a COPY of her starter photos, the pretend transcriber, the
file window answered by STUDIO_PICK_FILE_FOR_TESTS; nothing of the real ~/.studio, no real kit, no /Volumes, no
CapCut, no window on the screen):

  * a brand-new Assistant (no post kit): her first hello in two lines, four tiles with Post kits fourth and no
    Captions, no button under them, her five starter photos where she put them and framed as she framed them; the
    Reels tile still opens the Create box with + A new shoot AND Just one video; Carousels has no Just one video;
    Post kits goes to the post kits screen and asks nothing;
  * Just one video from that brand-new home: a single post, landing on the talking page with no photo and no
    numbered photo; a single post is not a shoot, so the home page is still the brand-new one (her starter photos,
    her first hello); every page of the single post answers, and the ones that work from photos say the single
    post's own line, never "isn't ready", never her line about a shoot's Photos folder, never a waiting page;
  * the talking reel ON that single post: Edit my video cuts it by rule with nobody asked and closes the pauses by
    the sound; the same video added as a clip is then placed over kept words from the chat, in a circle;
  * a post kit with no numbered list (one from the older pages): every page opens after making the list itself,
    none says "isn't ready"; and the home page and the Create box still list that kit meanwhile;
  * old carousels and stories brought over INTO a kit that had no numbered list: the command makes the list the one
    way, the designs come under their own names, and both designers open on them (by request, and in a browser);
  * with post kits there, the home page shows their photos (her starter photos gone), still four tiles with Post
    kits fourth; the Create box lists the shoots and, under Single posts, the single post.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac
(the pretend kits are drawn with sips, and the talking reel's job is a Mac's).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import html as html_mod
from pathlib import Path
from urllib.parse import quote, urlsplit, parse_qs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SKILLS = ROOT / "plugins" / "the-engine" / "skills"
SCRIPTS = SKILLS / "studio-manager" / "scripts"
TALK_CLIP = HERE / "fixtures" / "loud-tone-3s.mp4"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402
import home_v30_check as v30  # noqa: E402

TODAY = v28.TODAY
A, B = v28.A, v28.B
OLD_LINE = "isn't ready for this yet"
HELLO_BIG = "Hi! I’m your Assistant."
HELLO_SMALL = "I’m so glad you’re here. I can’t wait to get started with you."
NOTE = "Sample photos. Yours show up here after your first shoot."
SAID = "Testing testing. Um this this is it."


def skip(line):
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def names(w):
    return sorted(p.name for p in w.content.iterdir() if not p.name.startswith("."))


def own(w):
    return {"Content-Type": "application/json", "Origin": "http://127.0.0.1:%d" % w.port, "Sec-Fetch-Site": "same-origin"}


def post(w, path, body):
    code, raw = w.http("POST", path, raw=json.dumps(body).encode("utf-8"), headers=own(w))
    try:
        return code, json.loads(raw.decode("utf-8"))
    except ValueError:
        return code, None


def page(w, path, tries=40):
    """A page by request, asked again while it is the waiting page (her "Getting your photos ready…"). Returns
    (code, text, how many times the waiting page came first, every body seen)."""
    waited, seen = 0, []
    for _ in range(tries):
        code, raw = w.http("GET", path)
        text = html_mod.unescape(raw.decode("utf-8", "replace"))
        seen.append(text)
        if "kitReadyLine" not in text and "kitReady:" not in text:
            return code, text, waited, seen
        waited += 1
        time.sleep(0.5)
    return code, text, waited, seen


def cli(w, script, *args, **env):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], env=dict(w.env, **env), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)


def copy_hers(to):
    """A COPY of the plugin's own samples folder (her five starter photos and her samples.json): the page server
    reads the copy, so the plugin's folder is only ever read."""
    to.mkdir(parents=True)
    src = SKILLS / "studio-manager" / "samples"
    for p in sorted(src.iterdir()):
        if p.is_file():
            shutil.copy(str(p), str(to / p.name))
    return src


# ---------- what needs no page ----------

def check_names():
    import arrange
    import design
    import kit_ready
    import reel_page
    import talking_page
    gone = [m.__name__ for m in (arrange, design, reel_page, talking_page) if hasattr(m, "NOT_READY")]
    case("no page module carries the old \"isn't ready\" line any more (lane B), after lane E's merge brought its own copy of it back",
         not gone and OLD_LINE not in (SCRIPTS / "arrange.py").read_text(encoding="utf-8").split("def single_without_photos")[1], gone)
    case("the single post's own line (lane E) is still there, and never sends anyone to the chat",
         "single post" in arrange.SINGLE_NO_PHOTOS and "Assistant" not in arrange.SINGLE_NO_PHOTOS and "say" not in arrange.SINGLE_NO_PHOTOS.lower())
    case("the words for a kit with no list are kit_ready's wherever they are asked for (one place decides)",
         arrange.not_ready_words.__doc__ and "kit_ready" in arrange.not_ready_words.__doc__ and callable(kit_ready.words))
    import home
    case("the home page's words: Post kits is one word in the list, Captions and the old button are gone",
         home.WORDS.get("t_kits") == "Post kits" and "t_captions" not in home.WORDS and "s3_see" not in home.WORDS and "s3_create" not in home.WORDS
         and home.WORDS.get("s3_p") == "Turn your shoot into reels, carousels, and stories.", {k: home.WORDS.get(k) for k in ("t_kits", "s3_p")})


# ---------- a brand-new Assistant ----------

def check_new_by_request(w, hers):
    code, raw = w.http("GET", "/home")
    text = raw.decode("utf-8", "replace")
    tiles = re.findall(r"class='tl[^']*'[^>]*", text) or re.findall(r'class="tl[^"]*"[^>]*', text)
    makes = re.findall(r"data-make=['\"]([a-z]*)['\"]", text.split("id='tiles'")[1].split("</section>")[0] if "id='tiles'" in text else text)
    case("the brand-new home page answers, with three making tiles (reel, carousel, stories) and no captions tile",
         code == 200 and [m for m in makes if m][:3] == ["reel", "carousel", "stories"] and "captions" not in makes, (code, makes, len(tiles)))
    case("... Post kits is on it, and the button under the tiles is not", "Post kits" in html_mod.unescape(text) and "id='kitsBtn'" not in text and 'id="kitsBtn"' not in text
         and "See all my post kits" not in html_mod.unescape(text) and "Create your post kits" not in html_mod.unescape(text))
    case("... her new line under the heading, whole", "Turn your shoot into reels, carousels, and stories." in html_mod.unescape(text))
    js = read(hers / "samples.json")
    for name in js["hello"] + [t[0] for t in js["tiles"]]:
        code, raw = w.http("GET", "/home-sample?name=" + quote(name))
        if not (code == 200 and hashlib.sha256(raw).hexdigest() == sha(hers / name)):
            case("her starter photo %s is served, byte for byte the plugin's" % name, False, code)
            break
    else:
        case("her five starter photos are served, each byte for byte the plugin's own", True)
    r = cli(w, "hello_lines.py", "pick", "--dry-run")
    case("the hello the Assistant would say there is hers, in two lines", HELLO_BIG in r.stdout and HELLO_SMALL in r.stdout, r.stdout[-400:] + r.stderr[-200:])


HOME_STATE = ("(() => { const t = document.querySelector('.hello .tx'), on = document.querySelector('.hello .bgs img.on'), n = document.getElementById('sampleNote');"
              " const tl = [...document.querySelectorAll('#tiles .tl')];"
              " return {h: t.querySelector('h2').textContent.trim(), p: (t.querySelector('p') || {}).textContent || '', hello: on ? on.getAttribute('src') : '',"
              " helloPos: on ? on.style.objectPosition : '', helloT: on ? on.style.transform : '',"
              " makes: tl.map(x => x.dataset.make || ''), labels: tl.map(x => (x.querySelector('b, span, .nm') || x).textContent.trim()),"
              " words: tl.map(x => x.innerText.replace(/\\s+/g, ' ').trim()),"
              " imgs: tl.map(x => { const i = x.querySelector('img'); return i ? {src: i.getAttribute('src'), pos: i.style.objectPosition, org: i.style.transformOrigin, t: i.style.transform} : null; }),"
              " note: n && !n.hidden ? n.textContent : '', btn: document.querySelectorAll('#kitsBtn').length,"
              " kitsTag: (document.getElementById('kitsTile') || {}).tagName || '', kitsHref: (document.getElementById('kitsTile') || {getAttribute(){return ''}}).getAttribute('href') || ''}; })()")


def home_ready(c, samples):
    want = "/home-sample" if samples else "/kit-photo"
    c.wait_for("!!document.getElementById('tiles') && !!document.getElementById('mk') && document.querySelectorAll('.hello .bgs img.on').length === 1 "
               "&& [...document.querySelectorAll('#tiles img[src]')].length >= 4 && [...document.querySelectorAll('#tiles img[src]')].every(i => i.complete && i.naturalWidth > 0) "
               "&& [...document.querySelectorAll('#tiles img[src]')].every(i => i.getAttribute('src').startsWith('%s'))" % want, 30)
    time.sleep(0.4)


def near(css, want, tol=0.06):
    got = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", css or "")]
    return len(got) >= len(want) and all(abs(g - x) <= tol for g, x in zip(got, want))


def check_new_browser(c, w, hers):
    js = read(hers / "samples.json")
    fr = js["framing"]
    c.open(w.url("/home"))
    home_ready(c, True)
    g = c.js(HOME_STATE)
    case("a brand-new Assistant, in the page: her first hello in two lines (a heading and a line under it)", g["h"] == HELLO_BIG and g["p"] == HELLO_SMALL, (g["h"], g["p"]))
    # (v36, Dec 1: "post kits should be the first square": Post kits, Reels, Carousels, Stories)
    case("... four tiles: Post kits first and makes nothing; Reels, Carousels, Stories make something; no Captions; no button under them",
         g["makes"] == ["", "reel", "carousel", "stories"] and [x.split(" ")[0] for x in g["words"][1:]] == ["Reels", "Carousels", "Stories"]
         and g["words"][0].startswith("Post kits") and not any("Caption" in x for x in g["words"]) and g["btn"] == 0, (g["makes"], g["words"]))
    # her file lists the tiles in her v34 order (Reels, Carousels, Stories, Post kits); v36 draws Post kits first,
    # and each photo goes on the tile it is named for (samples._in_page_order), so the page's order is hers, last first
    page_tiles = js["tiles"][3:] + js["tiles"][:3]
    want_tiles = ["/home-sample?name=" + quote(t[0]) for t in page_tiles]
    case("... her starter photos where she put them: 01 header on the hello, 02 to 05 on the four tiles in her order, and her line",
         g["hello"] == "/home-sample?name=" + quote(js["hello"][0]) and [i and i["src"] for i in g["imgs"]] == want_tiles and g["note"] == NOTE, (g["hello"], g["imgs"], g["note"]))
    ok = []
    for i, t in zip(g["imgs"], page_tiles):
        f = fr[t[0]]
        ok.append(bool(i) and near(i["pos"], [f["x"], f["y"]]) and near(i["org"], [f["x"], f["y"]]) and near(i["t"], [f["z"]], 0.006))
    h = fr[js["hello"][0]]
    case("... each framed as SHE framed it (her x% y% and her zoom from that same point), the Post kits tile too, never the faces guess",
         all(ok) and near(g["helloPos"], [h["x"], h["y"]]) and near(g["helloT"], [h["z"]], 0.006), (ok, g["imgs"], g["helloPos"], g["helloT"]))
    # the Create box after lane A's change to the tiles: Reels has + A new shoot AND Just one video (lane E)
    c.click("#tiles .tl[data-make=reel]")
    c.wait_for("!document.getElementById('mk').hidden", 15)
    time.sleep(0.3)
    s = c.js("(() => { const v = e => !!e && !e.hidden && e.getBoundingClientRect().height > 0; return {title: document.getElementById('mkT').textContent, "
             "neu: v(document.getElementById('mkNew')), newText: (document.getElementById('mkNew') || {}).innerText || '', one: v(document.getElementById('mkOne')), "
             "oneText: (document.getElementById('mkOne') || {}).innerText || '', rows: document.querySelectorAll('#mkL a.mkr').length}; })()")
    case("the Reels tile still opens Create a reel, with + Build a new post kit (v36's name for + A new shoot) and, under it, Just one video; no shoot to list yet",
         "reel" in s["title"] and s["neu"] and "Build a new post kit" in s["newText"] and s["one"] and "Just one video" in s["oneText"] and s["rows"] == 0, s)
    c.click("#mkX")
    c.wait_for("document.getElementById('mk').hidden", 10)
    c.click("#tiles .tl[data-make=carousel]")
    c.wait_for("!document.getElementById('mk').hidden", 15)
    time.sleep(0.3)
    s = c.js("(() => { const v = e => !!e && !e.hidden && e.getBoundingClientRect().height > 0; return {title: document.getElementById('mkT').textContent, "
             "neu: v(document.getElementById('mkNew')), one: v(document.getElementById('mkOne'))}; })()")
    case("the Carousels tile opens Create a carousel with + A new shoot and no Just one video", "carousel" in s["title"] and s["neu"] and not s["one"], s)
    c.click("#mkX")
    c.wait_for("document.getElementById('mk').hidden", 10)
    c.click("#kitsTile")
    try:
        c.wait_for("location.pathname === '/make-posts'", 15)
        went = True
    except chrome_drive.Timeout:
        went = False
    case("the Post kits tile goes straight to the post kits screen: no box, no question", went and c.js("!document.getElementById('mk')"), c.js("location.href"))
    case("... nothing broken on the way, nothing from the internet", not c.page_errors() and not c.outside_requests(), (c.page_errors(), c.outside_requests()))


def check_one_video_browser(c, w, talk, names0):
    c.open(w.url("/home"))
    home_ready(c, True)
    c.click("#tiles .tl[data-make=reel]")
    c.wait_for("!document.getElementById('mk').hidden && !document.getElementById('mkOne').hidden", 15)
    time.sleep(0.3)
    c.click("#mkOne")
    c.wait_for("!document.getElementById('mkOneAsk').hidden", 10)
    c.click("#mkOT")
    c.wait_for("location.pathname === '/talking.html'", 120)
    made = [n for n in names(w) if n not in names0]
    u = urlsplit(c.js("location.href"))
    case("Just one video, from a brand-new home: one single post, no name asked, landing on its talking page",
         len(made) == 1 and parse_qs(u.query) == {"kit": [made[0]]}, (c.js("location.href"), made))
    try:
        c.wait_for("document.body.innerText.includes(%s)" % json.dumps(talk.name), 60)
        shown = True
    except chrome_drive.Timeout:
        shown = False
    body = c.js("document.body.innerText")
    case("... the talking page opens with no photo and no numbered photo: its video is offered, no \"isn't ready\", no waiting line, no line about a Photos folder",
         shown and OLD_LINE not in body and "Getting your photos ready" not in body and "Photos folder" not in body, body[:300])
    return made[0] if made else None


def make_single(w, talk, names0):
    """Without a browser: the same single post, through the page's own route."""
    code, d = post(w, "/make-single", {"as": "talking"})
    end = time.time() + 90
    j = {}
    while time.time() < end:
        _, j = w.get_json("/make-single-status")
        if (j or {}).get("state") in ("done", "stopped"):
            break
        time.sleep(0.3)
    made = [n for n in names(w) if n not in names0]
    case("Just one video by the page's own route: one single post, the page to land on is its talking page",
         code == 200 and (j or {}).get("state") == "done" and len(made) == 1 and j["go"]["talking"] == "/talking.html?kit=" + quote(made[0]), (code, d, j, made))
    return made[0] if made else None


def check_single_everywhere(w, single, talk, hers):
    kit = w.content / single
    rec = read(kit / ".kit" / "kit.json")
    case("the single post: marked single, its video in Talking byte for byte, the original untouched, a numbered list with no photo on it",
         rec.get("single") is True and sha(kit / "Talking" / talk.name) == sha(talk) and read(kit / ".kit" / "sheet.json").get("photos") == [], rec)
    # a single post is not a shoot: the home page is still the brand-new one
    code, raw = w.http("GET", "/home")
    text = raw.decode("utf-8", "replace")
    r = cli(w, "hello_lines.py", "pick", "--dry-run")
    js = read(hers / "samples.json")
    case("a single post is not a shoot: the home page is still the brand-new one (her starter photos and her line on it), and it answers",
         code == 200 and "id='sampleNote'" in text and js["hello"][0] in html_mod.unescape(text) and single not in html_mod.unescape(text), code)
    case("... and the hello is still her first one", HELLO_BIG in r.stdout and HELLO_SMALL in r.stdout, r.stdout[-300:])
    _, lst = w.get_json("/make-list")
    case("... the Create box lists it under Single posts and among no shoots",
         isinstance(lst, dict) and lst.get("kits") == [] and [x.get("folder") for x in lst.get("singles") or []] == [single], lst)
    import arrange
    import kit_ready
    q = quote(single)
    opens = {"the reel chooser": "/reel.html?kit=" + q, "the reel page's B-roll": "/reel.html?kit=%s&kind=broll" % q, "the talking page": "/talking.html?kit=" + q,
             "its post kit page": "/content/%s/Post%%20kit.html" % q}
    for what, path in opens.items():
        code, text, waited, seen = page(w, path)
        case("the single post, %s: opens, with no photo; never \"isn't ready\", never a waiting page, never her line about a shoot's Photos folder" % what,
             code == 200 and waited == 0 and OLD_LINE not in text and kit_ready.NO_PHOTOS not in text and arrange.CANT_FIND not in text, (code, waited, text[:200]))
    # (the review of the joined build) its own pages speak of one video, never of a shoot with photos
    code, text, _, _ = page(w, opens["its post kit page"])
    case("the single post's Reels card: \"Make a reel from this one video\", nothing about this shoot's four kinds or picking reel photos",
         "Make a reel from this one video: talking to camera, or B-roll." in text and "Create as many reels as you like" not in text
         and "picked the reel photos yet" not in text, code)
    code, text, _, _ = page(w, opens["the reel chooser"])
    code2, text2, _, _ = page(w, "/reel.html?kit=%s&kind=photos" % q)
    case("... its reel chooser offers Talking to camera and B-roll only, with a line saying why; the Just photos address leads back to it",
         "id='singleSay'" in text and "id='kTalk'" in text and "id='kBroll'" in text and "id='kPhotos'" not in text and "id='kBts'" not in text
         and "id='singleSay'" in text2 and "Put your photos in order" not in text2, (code, code2))
    from_photos = {"the carousel designer": "/design.html?kit=" + q, "the stories designer": "/design.html?kit=%s&kind=stories" % q,
                   "the carousel picker": "/arrange.html?kit=%s&piece=carousel" % q, "the reel picker": "/arrange.html?kit=%s&piece=reel" % q}
    for what, path in from_photos.items():
        code, text, waited, seen = page(w, path)
        case("the single post, %s (a page that works from photos): the single post's own line, whole; never \"isn't ready\", never a waiting page, never \"add your finished photos\"" % what,
             code == 200 and waited == 0 and arrange.SINGLE_NO_PHOTOS in text and OLD_LINE not in text and kit_ready.NO_PHOTOS not in text, (code, waited, text[-400:]))
    code, d = w.get_json("/arrange-state?page=ready&kit=" + q)
    case("... the waiting page's own look says the same of it: nothing to wait for, and the single post's line",
         code == 200 and d == {"ok": True, "ready": "none", "words": arrange.SINGLE_NO_PHOTOS}, d)
    code, d = w.get_json("/design-state?kit=" + q)
    case("... the designer's state route too (asked the way an open page asks)", code == 404 and (d or {}).get("words") == arrange.SINGLE_NO_PHOTOS, (code, d))
    case("... and none of that asking wrote a photo, a list or a design into it",
         read(kit / ".kit" / "sheet.json").get("photos") == [] and not list((kit / "Photos").iterdir()) and not (kit / ".kit" / "designs").exists(),
         sorted(p.name for p in (kit / ".kit").iterdir()))


def check_talking_on_single(w, single, talk):
    """Lane D's cut and placing, on lane E's single post, through the page's own routes and the chat's commands."""
    kit = w.content / single
    words = [{"w": x, "start": round(0.1 + i * 0.3, 3), "end": round(0.1 + i * 0.3 + 0.2, 3), "conf": 0.9} for i, x in enumerate(SAID.split())]
    Path(w.env["TALKING_PRETEND"]).write_text(json.dumps({"words": words, "ondevice": True}), encoding="utf-8")
    code, st = w.get_json("/talking-state?kit=" + quote(single))
    vids = {v["name"]: v["key"] for v in (st or {}).get("videos") or []}
    case("the single post's talking page lists its one video", code == 200 and list(vids) == [talk.name], (code, vids))
    if talk.name not in vids:
        return
    code, ans = post(w, "/talking-start", {"kit": single, "video": vids[talk.name]})
    case("Edit my video starts on a single post (no photos needed)", code == 200 and (ans or {}).get("ok") is True, (code, ans))
    end = time.time() + 150
    rec = {}
    while time.time() < end:
        _, st = w.get_json("/talking-state?kit=" + quote(single))
        rec = (st or {}).get("rec") or {}
        if rec.get("status") in ("ready", "problem") and not (st or {}).get("job"):
            break
        time.sleep(0.4)
    case("the script comes back ALREADY CUT, by rule, with nobody asked and no line to copy: the warm-up, the filler word and the doubled word are out",
         rec.get("status") == "ready" and rec.get("cut") == [[0, 3]] and rec.get("cut_by") == "rule", (rec.get("status"), rec.get("problem"), rec.get("cut"), rec.get("cut_by")))
    case("... the pauses are closed by the sound (the reel is tight), and every word is still there to bring back",
         (st or {}).get("tight") is True and len(rec.get("words") or []) == len(SAID.split()), ((st or {}).get("tight"), len(rec.get("words") or [])))
    # the same video as a clip: the same single post gets it in Footage, and the chat can place it
    n0 = names(w)
    r = cli(w, "one_video.py", "make", str(talk), "--as", "clip")
    case("the same video added as a clip: the SAME single post gets it in Footage (no second single post), the talking copy and its cut left as they were",
         r.returncode == 0 and names(w) == n0 and sha(kit / "Footage" / talk.name) == sha(talk) and read(kit / ".kit" / "talking.json").get("cut") == [[0, 3]], r.stdout[-300:] + r.stderr[-200:])
    r = cli(w, "talking_rec.py", "photos", single)
    m = re.search(r"^\s*([0-9a-f]{8,})\s+[\d.]+\s+" + re.escape(talk.name) + r"\s*$", r.stdout, flags=re.M)
    case("`photos` for the single post lists its Footage video with a key (and no photo, since it has none)", r.returncode == 0 and m is not None, r.stdout[-500:] + r.stderr[-200:])
    case("... it prints no sheet command (kit.py sheet stops on a post with no photos): it says to place videos only",
         'kit.py" sheet' not in r.stdout and "This post has no photos" in r.stdout, r.stdout[-400:])
    _, st = w.get_json("/talking-state?kit=" + quote(single))
    case("... and the page is told a Footage video is there (so \"The Assistant places them\" is offered, for videos), with no photo",
         (st or {}).get("footage") == 1 and (st or {}).get("photos") == [], ((st or {}).get("footage"), (st or {}).get("photos")))
    _, text, _, _ = page(w, "/content/%s/Post%%20kit.html" % quote(single))
    case("... its post kit page says its talking reel is cut, never a bare \"Not made yet\"", "Your talking reel is cut and on its page." in text)
    if not m:
        return
    f = w.work / "place.json"
    f.write_text(json.dumps({"shots": [{"a": 4, "b": 6, "v": m.group(1), "from": 0, "spot": "circle"}]}), encoding="utf-8")
    r = cli(w, "talking_rec.py", "place", single, "--file", str(f))
    _, st = w.get_json("/talking-state?kit=" + quote(single))
    shots = (st or {}).get("shots") or []
    case("`place` puts that video over kept words from the chat, them in a circle; the page is handed it by key and name, never a path",
         r.returncode == 0 and "1 video" in r.stdout and len(shots) == 1 and (shots[0].get("v") or {}).get("name") == talk.name and shots[0].get("spot") == "circle"
         and str(w.work) not in json.dumps(st), (r.stdout[-300:] + r.stderr[-200:], shots))
    f.write_text(json.dumps({"shots": [{"a": 0, "b": 2, "v": m.group(1), "spot": "pip"}]}), encoding="utf-8")
    r = cli(w, "talking_rec.py", "place", single, "--file", str(f), "--replace")
    case("... and a video on words the rule cut is refused whole (kept words only), the placed one left as it was",
         r.returncode == 2 and "STOP" in r.stdout and ((w.get_json("/talking-state?kit=" + quote(single))[1] or {}).get("shots") or []) == shots, r.stdout[-300:])
    code, text, waited, _ = page(w, "/talking.html?kit=" + quote(single))
    case("the talking page still opens on it afterwards", code == 200 and waited == 0 and OLD_LINE not in text and "talkData" in text, (code, text[:200]))


# ---------- a post kit with no numbered list ----------

def forget_list(w, kit):
    """A post kit as the older pages left it: photos, and no numbered list (the list and its small copies put
    away inside the test's own folder)."""
    away = w.work / "lists-away" / kit
    away.mkdir(parents=True, exist_ok=True)
    f = w.content / kit / ".kit" / "sheet.json"
    rows = read(f)["photos"]
    f.rename(away / ("sheet-%d.json" % len(list(away.iterdir()))))
    return [(x["n"], Path(x["file"]).name) for x in rows]


def rows_now(w, kit):
    try:
        return [(x["n"], Path(x["file"]).name) for x in read(w.content / kit / ".kit" / "sheet.json")["photos"]]
    except (OSError, ValueError, KeyError):
        return None


def check_no_list(w):
    q = quote(B)
    pages = {"the reel chooser": "/reel.html?kit=" + q, "the reel page (Just photos)": "/reel.html?kit=%s&kind=photos" % q,
             "the carousel designer": "/design.html?kit=" + q, "the stories designer": "/design.html?kit=%s&kind=stories" % q,
             "the talking page": "/talking.html?kit=" + q, "the reel picker": "/arrange.html?kit=%s&piece=reel" % q,
             "the carousel picker": "/arrange.html?kit=%s&piece=carousel" % q}
    was = None
    for what, path in pages.items():
        rows = forget_list(w, B)
        was = was or rows
        # while it has no list: the home page and the Create box still answer and still list the shoot
        code_h, _ = w.http("GET", "/home")
        _, lst = w.get_json("/make-list")
        listed = [k["folder"] for k in (lst or {}).get("kits") or []]
        code, text, waited, seen = page(w, path)
        case("a post kit with no numbered list, %s: the page makes the list itself and opens; no body it ever sent says \"isn't ready\" or \"make posts from this shoot\"" % what,
             code == 200 and not any(OLD_LINE in s or "make posts from this shoot" in s for s in seen) and rows_now(w, B) == was
             and "kitReadyLine" not in text, (code, waited, rows_now(w, B) == was, text[:200]))
        if what == "the reel chooser":
            case("... and while it had none, the home page answered and the Create box still listed the shoot", code_h == 200 and B in listed and A in listed, (code_h, listed))
    case("every photo kept the number it had (seven times the list was made again from nothing)", rows_now(w, B) == was and len(was) == 14, rows_now(w, B))


# ---------- old carousels and stories, into a kit with no list ----------

def P(i, n, x, y, bw, bh, z):
    return {"id": i, "n": n, "x": x, "y": y, "w": bw, "h": bh, "ox": 0.5, "oy": 0.5, "zoom": 1, "z": z}


def T(i, text, x, y, z):
    return {"id": i, "type": "text", "text": text, "font": "Playfair Display", "size": 96, "weight": 400, "italic": False, "upper": False, "al": "center",
            "ls": 0, "lh": 1.15, "color": "#2A2622", "x": x, "y": y, "w": 820, "h": 110.39999999999999, "z": z}


def old_records(w, shoot, photo_names):
    """Hannah's older work, in the shape the older pages saved it (tests/bring_older_designs_check.py has the full
    set of shapes): her photo list in the OLDER order (reversed, so an old number is never our number), one
    carousel design and one set of stories."""
    old = w.assistant / ".studio"
    older = list(reversed(photo_names))
    mark = hashlib.sha1(shoot.encode("utf-8")).hexdigest()[:12]
    v28.World.put(old / "cache" / "photos" / mark / "photos.json",
                  [{"n": i, "src": "/s/x/thumbs/%02d.jpg" % i, "w": 1200, "h": 1800, "file": f, "way": "tall"} for i, f in enumerate(older, 1)])
    v28.World.put(old / "designs" / shoot / "d7xk2m9qa1.json", {"id": "d7xk2m9qa1", "name": "Hannah: the paper boat", "updated": 1794000000.5, "state": {
        "slides": 2, "bg": "#f4efe6", "blocks": [P("b1", 1, 0, 0, 1080, 1350, 1), P("b2", 3, 1080, 0, 1080, 1350, 2), T("b3", "the paper boat", 130, 1100, 3)]}})
    v28.World.put(old / "story-designs" / shoot / "s4hh8w2k0p.json", {"id": "s4hh8w2k0p", "name": "Hannah favorites", "updated": 1794000100.5, "state": {
        "slides": 1, "bg": "#ffffff", "blocks": [P("b1", 2, 0, 0, 1080, 1920, 1)]}})
    return older


def tree(folder):
    return {p.relative_to(folder).as_posix(): sha(p) for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def designs_in(w, kit, kind):
    d = w.content / kit / ".kit" / ("story-designs" if kind == "stories" else "designs")
    out = {}
    if d.is_dir():
        for f in sorted(d.glob("*.json")):
            if not f.name.endswith(".prev.json") and ".preview" not in f.name:
                try:
                    out[f.stem] = read(f)
                except ValueError:
                    pass
    return out


def check_bring(w):
    kit = w.content / A
    photo_names = [f for _, f in rows_now(w, A)]
    was = forget_list(w, A)
    older = old_records(w, A, photo_names)
    old = w.assistant / ".studio"
    t_old, t_kit = tree(old), tree(kit)
    r = cli(w, "bring_older_designs.py", "look")
    case("look, on a kit with NO numbered list: says what would come (the carousel and the set of stories, by name) and writes nothing, not even the list",
         r.returncode == 0 and "Hannah: the paper boat" in r.stdout and "Hannah favorites" in r.stdout and tree(kit) == t_kit and tree(old) == t_old
         and rows_now(w, A) is None, r.stdout[-700:] + r.stderr[-200:])
    r = cli(w, "bring_older_designs.py", "bring")
    car = {k: v for k, v in designs_in(w, A, "carousel").items() if isinstance(v.get("brought_from"), dict)}
    sto = {k: v for k, v in designs_in(w, A, "stories").items() if isinstance(v.get("brought_from"), dict)}
    case("bring: the numbered list is made first, the one way (every photo with the number it had), then one carousel design and one set of stories come, under their own names",
         r.returncode == 0 and rows_now(w, A) == was and [v.get("name") for v in car.values()] == ["Hannah: the paper boat"]
         and [v.get("name") for v in sto.values()] == ["Hannah favorites"], (r.stdout[-700:] + r.stderr[-200:], rows_now(w, A) == was, list(car), list(sto)))
    case("... the older records are exactly as they were", tree(old) == t_old)
    if not car or not sto:
        return None, None
    cid, sid = next(iter(car)), next(iter(sto))
    by_name = {f: n for n, f in was}

    def photo_ns(rec):
        st = rec.get("state") or rec
        return [b.get("n") for b in st.get("blocks") or [] if b.get("type") != "text"]
    case("... photos matched by FILE NAME, never by the old number (her list ran the other way round)",
         photo_ns(car[cid]) == [by_name[older[0]], by_name[older[2]]] and photo_ns(sto[sid]) == [by_name[older[1]]] and photo_ns(car[cid]) != [1, 3],
         (photo_ns(car[cid]), photo_ns(sto[sid])))
    q = quote(A)
    code, d = w.get_json("/design-state?kit=%s&design=%s" % (q, cid))
    dz = (d or {}).get("design") or {}
    case("the carousel designer's state opens ON the brought design: its name, two slides, two photos and her text, word for word; no path in it",
         code == 200 and dz.get("id") == cid and dz.get("name") == "Hannah: the paper boat" and not (d or {}).get("fell_back")
         and "the paper boat" in json.dumps(dz) and str(w.work) not in json.dumps(d), (code, dz.get("name"), (d or {}).get("fell_back")))
    code, d = w.get_json("/design-state?kit=%s&kind=stories&design=%s" % (q, sid))
    dz = (d or {}).get("design") or {}
    case("the stories designer's state opens ON the brought set of stories", code == 200 and dz.get("id") == sid and dz.get("name") == "Hannah favorites"
         and not (d or {}).get("fell_back"), (code, dz.get("name")))
    for what, path in (("the carousel designer", "/design.html?kit=%s&design=%s" % (q, cid)), ("the stories designer", "/design.html?kit=%s&kind=stories&design=%s" % (q, sid))):
        code, text, waited, seen = page(w, path)
        case("%s's page opens for it; never \"isn't ready\"" % what, code == 200 and not any(OLD_LINE in s for s in seen) and "kitReadyLine" not in text, (code, text[:200]))
    r2 = cli(w, "bring_older_designs.py", "bring")
    case("bring again: nothing comes twice", r2.returncode == 0
         and len([v for v in designs_in(w, A, "carousel").values() if isinstance(v.get("brought_from"), dict)]) == 1
         and len([v for v in designs_in(w, A, "stories").values() if isinstance(v.get("brought_from"), dict)]) == 1, r2.stdout[-400:])
    return cid, sid


def check_bring_browser(c, w, cid, sid):
    q = quote(A)
    for what, path, name in (("the carousel designer", "/design.html?kit=%s&design=%s" % (q, cid), "Hannah: the paper boat"),
                             ("the stories designer", "/design.html?kit=%s&kind=stories&design=%s" % (q, sid), "Hannah favorites")):
        c.open(w.url(path))
        try:
            c.wait_for("document.querySelectorAll('img').length > 0 && (document.body.innerText.includes(%s) || [...document.querySelectorAll('input')].some(i => i.value === %s))"
                       % (json.dumps(name), json.dumps(name)), 40)
            shown = True
        except chrome_drive.Timeout:
            shown = False
        time.sleep(0.8)
        body = c.js("document.body.innerText")
        case("in the page, %s opens on the design brought from the older pages, under its own name; nothing broken" % what,
             shown and OLD_LINE not in body and not c.page_errors(), (shown, body[:200], c.page_errors()))


# ---------- with post kits there ----------

def check_home_with_kits(w, single):
    _, lst = w.get_json("/make-list")
    case("with post kits there, the Create box lists both shoots, and the single post under Single posts only",
         sorted(k["folder"] for k in (lst or {}).get("kits") or []) == [A, B] and single in json.dumps((lst or {}).get("singles") or [])
         and single not in json.dumps((lst or {}).get("kits") or []), lst)
    # (the review of the joined build) the screen the Post kits tile lands on: no line to paste in the chat, and
    # the single post is listed there too, under the post kits
    _, d = w.get_json("/home-data")
    code, raw = w.http("GET", "/make-posts")
    mp = html_mod.unescape(raw.decode("utf-8", "replace")).split("<script>", 1)[0]
    case("the post kits screen (where the Post kits tile lands): no \"paste this in the chat\", and the single post is listed for it under Single posts",
         code == 200 and "paste this in the chat" not in mp and "class='paste'" not in mp and "id='single'" in mp
         and [x.get("folder") for x in (d or {}).get("singles") or []] == [single] and single not in json.dumps((d or {}).get("kits") or []), (code, (d or {}).get("singles")))
    code, raw = w.http("GET", "/home")
    text = raw.decode("utf-8", "replace")
    plain = html_mod.unescape(text)
    case("the home page answers with the shoots' own photos (both shoots are on it) and none of her starter photos",
         code == 200 and "id='sampleNote'" not in text and "01 header.jpg" not in plain and (A in plain or B in plain), code)
    case("the home photos are drawn from the shoots only: the single post (no photo in it) is nowhere on the page", single not in plain)


def check_home_with_kits_browser(c, w, single):
    before = len(c.outside_requests())      # (the designer, opened just before, asks Google for her text's font: that is the designer's, by design)
    c.open(w.url("/home"))
    home_ready(c, False)
    g = c.js(HOME_STATE)
    case("in the page, with post kits: four tiles still, Post kits first (v36), every tile a photo of theirs, her starter photos and her line gone, an ordinary hello",
         g["makes"] == ["", "reel", "carousel", "stories"] and g["words"][0].startswith("Post kits") and g["note"] == "" and g["hello"].startswith("/kit-photo")
         and all(i and i["src"].startswith("/kit-photo") and quote(single) not in i["src"] for i in g["imgs"]) and g["h"] != HELLO_BIG
         and not any("Caption" in x for x in g["words"]), g)
    c.click("#tiles .tl[data-make=reel]")
    c.wait_for("!document.getElementById('mk').hidden && document.querySelectorAll('#mkL a.mkr').length >= 3", 15)
    time.sleep(0.3)
    s = c.js("(() => ({shoots: [...document.querySelectorAll('#mkL a.mkr:not([data-single])')].map(r => r.dataset.kit || ''), "
             "singles: [...document.querySelectorAll('#mkL a[data-single]')].map(r => r.getAttribute('href')), "
             "lab: (document.getElementById('mkSingles') || {}).textContent || '', one: !document.getElementById('mkOne').hidden, neu: !document.getElementById('mkNew').hidden}))()")
    case("... Create a reel: + A new shoot, Just one video, both shoots, and the single post under Single posts",
         s["one"] and s["neu"] and sorted(x for x in s["shoots"] if x) == [A, B] and s["lab"] == "Single posts" and len(s["singles"]) == 1 and quote(single) in s["singles"][0], s)
    case("... nothing broken, and the home page asks nothing of the internet", not c.page_errors() and not c.outside_requests()[before:], (c.page_errors(), c.outside_requests()[before:]))


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=10200)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    if os.name == "nt" or not shutil.which("sips"):
        skip("the pretend kits are drawn with the Mac's own sips, and the talking reel's job is a Mac's: nothing here runs on this computer")
        return 0
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="v34-whole-check-", dir="/private/tmp")).resolve()
    work = base / time.strftime("run-%H%M%S")
    w = v28.World(work, a.port)
    # Since Nicole's v35 the home page's "+ A new shoot" and "Just one video" open the one box that adds photos like
    # Lightroom (new_kit_box.py; tests/new_kit_box_check.py holds it). What this test holds is the folder window and
    # the one-video window they opened before, whose routes are still served and still the chat's: this switch (only
    # a test sets it) has the page server draw the Create box as version 11 did, so they keep their checks.
    w.env["STUDIO_HOME_BOX_FOR_TESTS"] = "v34"
    samples = work / "samples"
    extra = dict(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain",
                 STUDIO_FOLDERS_FOR_TESTS=str(work / "folders"), STUDIO_TRASH_FOR_TESTS=str(work / "trash"), STUDIO_SAMPLES_FOR_TESTS=str(samples),
                 TALKING_NO_REAL="1", TALKING_TRANSCRIBER="pretend", TALKING_PRETEND=str(work / "pretend-words.json"),
                 ASSISTANT_TEST_TALKING_STORE=str(work / "capcut-never"))
    w.env.update(extra)
    w.env.pop("STUDIO_PICK_FILE_FOR_TESTS", None)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=TODAY, ASSISTANT_TEST_OPEN="front", FACES_PRETEND=str(w.pretend), **extra)
    os.environ.pop("STUDIO_PICK_FILE_FOR_TESTS", None)
    for k in ("ASSISTANT_NO_AVFOUNDATION", "ASSISTANT_NO_AFCONVERT", "ASSISTANT_TEST_TALK_LIMITS"):
        os.environ.pop(k, None)
        w.env.pop(k, None)
    chrome = not a.no_chrome and bool(chrome_drive.find_chrome())
    c = None
    try:
        w.build()
        w.posting(pieces=[])
        w.queue(shoots=[])
        for k in (A, B):
            w.previews(k)
        v30.pretend_faces(w)
        hers = copy_hers(samples)
        sys.path.insert(0, str(SCRIPTS))
        import home
        case("the test's own scratch home, never the real one", Path(home.HOME) == w.home and ".studio" not in str(home.HOME))
        group("the names the lanes share", check_names)
        (work / "Videos").mkdir()
        talk = work / "Videos" / "My announcement.mp4"
        shutil.copyfile(str(TALK_CLIP), str(talk))
        if chrome:
            c = chrome_drive.Chrome(work=str(work), size=(1440, 900)).__enter__()
        else:
            skip("the pages in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        single = None
        # ---- brand-new: the two pretend kits put away
        with v30.Kits(w):
            names0 = names(w)
            w.start(STUDIO_PICK_FILE_FOR_TESTS=str(talk))
            group("a brand-new Assistant, by request", check_new_by_request, w, samples)
            if c:
                group("a brand-new Assistant, in the page", check_new_browser, c, w, samples)
                single = group("Just one video from the brand-new home", check_one_video_browser, c, w, talk, names0)
            else:
                single = group("Just one video by the page's route", make_single, w, talk, names0)
            if single:
                group("the single post on every page", check_single_everywhere, w, single, talk, samples)
                group("the talking reel on the single post", check_talking_on_single, w, single, talk)
            w.stop()
        # ---- the two kits back
        time.sleep(1.1)
        w.start()
        group("a post kit with no numbered list opens every page", check_no_list, w)
        cid, sid = group("old carousels and stories into a kit with no list", check_bring, w) or (None, None)
        if single:
            group("with post kits there", check_home_with_kits, w, single)
        if c:
            if cid and sid:
                group("the brought designs in the designers", check_bring_browser, c, w, cid, sid)
            if single:
                group("the home page with post kits, in the page", check_home_with_kits_browser, c, w, single)
    finally:
        w.stop()
        if c is not None:
            try:
                c.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
