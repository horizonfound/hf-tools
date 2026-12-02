#!/usr/bin/env python3
"""Nicole's v36, Lane R: the reel page (sections 1, 2, 9, 12 and 13's reel-page hooks) and the talking video from
the library.

    /usr/bin/lockf -t 5400 <lock> python3 tests/guard.py 3000 python3 tests/reel_v36_check.py [--port 9960] [--no-chrome]

What it holds:
  the order     her four cards in her order (Just photos, Behind the scenes, B-roll, Talking to camera) on a post
                kit's chooser, the vault's, the standing Single posts kit's, and a single post with no photo (B-roll,
                Talking to camera)
  the kind      the card she presses wins: a kind's address opens the shoot's reel of that kind (the open one when
                it is that kind, else the first of that kind) or starts a new one, by a 303 to its own address; never
                a reel turned into another kind; a shoot with one reel of that kind is byte for byte what it was; a
                reel with no kind yet is drawn as the address asks with nothing written
  use=          the chooser after Use it in a reel on the vault: all four cards, Behind the scenes and B-roll (and
                Talking to camera) carrying the clip, Just photos not, her line; a kind's address with use= starts a
                NEW reel with the clip under Your clips (add_from), the footage player opening on that clip's video
  the group     with nothing added straight to the vault no "Added to my vault" group is drawn, only her small line
                with + Add clips (and + Add photos on the photos step)
  single posts  the path at the top says the post (Home › Single posts › <its name>), never "Single posts post kit";
                the From your library section (the stand-in for Lane L's library_page) in the footage step of a
                bts or B-roll post and the photos step of a bts or Just photos post, on no other kit; the `bare` line
                (the standing kit with no photo shows all four cards); a card for another kind than the post's
                starts no reel of nobody's; "Let the Assistant choose" says "Pick from my library: …"
  the chat      reel_page.py from-library: a library photo and clip into a single post (the stand-in's link_into:
                the very same file under a second name), the list made again with every number kept, the files on
                the post, the clip a clip of its reel, the photos the Assistant's pick; twice adds nothing twice
  talking       a vault clip of the photographer talking as the talking video (/talking.html?use=): the shoot's
                video pointed at (a hard link, never a copy) in the vault's Talking folder, the open talking reel on
                it; a talking single post whose video is a link in the Single posts kit's Talking folder opens on it,
                with the post's name on the path

Lane L's library_page.py is written at the same time; a STAND-IN with the contract's three pieces (section_html,
link_into, is_standing) lives in the test's scratch folder and is put on the page server's path. Nothing here touches
the real ~/.studio, a real kit, CapCut, Calendar, Finder or a visible window. Python 3.9, standard library only.
"""
import argparse
import html as html_mod
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote, unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
import vault_core_check as core  # noqa: E402
from vault_core_check import A, B, case, group  # noqa: E402
import vault_reel_check as vrc  # noqa: E402
from words_page_check import TINY  # noqa: E402

STANDIN = '''"""A STAND-IN for Lane L's library_page.py, for this test only (never installed): section_html, link_into,
is_standing. Ids map to files through LIB_STANDIN_MAP (a JSON file {id: path})."""
import json
import os
from pathlib import Path

MARK = "FROM-YOUR-LIBRARY-STANDIN"


def _map():
    try:
        return json.loads(Path(os.environ["LIB_STANDIN_MAP"]).read_text(encoding="utf-8"))
    except (KeyError, OSError, ValueError):
        return {}


def is_standing(kit_folder):
    import single_posts
    return single_posts.is_standing_name(kit_folder)


def section_html(kit_folder, piece, kind):
    return ("<div class='fromlib' id='fromlib-" + piece + "' data-piece='" + piece + "' data-kind='" + kind + "'>"
            + MARK + " " + piece + "</div>")


def link_into(kit_folder, ids, sub):
    import arrange
    kit = arrange.kit_by_name(kit_folder)
    out, files = [], _map()
    d = kit / sub
    d.mkdir(exist_ok=True)
    for i in ids:
        src = files.get(i)
        if not src or not Path(src).is_file():
            continue
        src = Path(src)
        want, same = src.stat(), None
        for n in os.listdir(d):
            if n.startswith("."):
                continue
            st = (d / n).stat()
            if (st.st_ino, st.st_dev) == (want.st_ino, want.st_dev):
                same = n
                break
        if same:
            out.append({"name": same, "linked": True, "from_id": i})
            continue
        name, k = src.name, 2
        while (d / name).exists():
            name = "%s %d%s" % (src.stem, k, src.suffix)
            k += 1
        try:
            os.link(str(src), str(d / name))
            out.append({"name": name, "linked": True, "from_id": i})
        except OSError:
            (d / name).write_bytes(src.read_bytes())
            out.append({"name": name, "linked": False, "from_id": i})
    return out
'''
MARK = "FROM-YOUR-LIBRARY-STANDIN"
SINGLE = "Single posts"
SQ = quote(SINGLE, safe="")
VQ = "My%20vault"
HER_ORDER = ["kPhotos", "kBts", "kBroll", "kTalk"]
USE_SAY = "Pick the kind of reel. Behind the scenes and B-roll open with your clip already in, and everything else in your vault there to add."
EMPTY_CLIPS = "Have a clip that isn’t in a post kit? Add it to your vault."
EMPTY_PHOTOS = "Have photos that aren’t in a post kit? Add them to your vault."


def skip(line):
    print("SKIP  " + line, flush=True)


def cards_of(page):
    """[(id, href, bold)] of the chooser's cards, in page order."""
    return [(m.group(1), html_mod.unescape(m.group(2)), html_mod.unescape(m.group(3)))
            for m in re.finditer(r"<a class='kind' id='(k[A-Za-z]+)' href='([^']*)'><b>(.*?)</b>", page)]


def say_of(page):
    m = re.search(r"<p class='say'(?: id='[a-zA-Z]+')?>(.*?)</p>", page)
    return html_mod.unescape(m.group(1)) if m else ""


def crumbs_of(page):
    m = re.search(r"<nav[^>]*>(.*?)</nav>", page, flags=re.S)
    return re.sub(r"<[^>]+>", "|", m.group(1)) if m else ""


def inode(p):
    st = Path(p).stat()
    return (st.st_ino, st.st_dev)


class World(vrc.World):
    def __init__(self, work, port, standin):
        super().__init__(work, port)
        self.env["PYTHONPATH"] = str(standin)
        self.env["LIB_STANDIN_MAP"] = str(self.work / "lib-map.json")

    def page(self, kit, kind=None, more=""):
        code, _j, raw = self.get("/reel.html?kit=" + quote(kit, safe="") + ("&kind=" + kind if kind else "") + more)
        return code, raw.decode("utf-8", "replace")

    def location(self, kit, kind, more=""):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        c.request("GET", "/reel.html?kit=" + quote(kit, safe="") + "&kind=" + kind + more, headers={"Host": "127.0.0.1:%d" % self.port})
        r = c.getresponse()
        r.read()
        loc = r.getheader("Location")
        c.close()
        return r.status, loc

    def rstate(self, kit):
        return self.get("/reel-state?kit=" + quote(kit, safe=""))[1]

    def rec_of(self, kit):
        return (self.content / kit / ".kit" / "reel-page.json").read_bytes()

    def ver(self, kit, **ask):
        return self.post("/reel-version", dict(ask, kit=kit))


def modules(s):
    """reel_page, single_posts, kit, talking_rec in this process on the scratch home."""
    for k in ("STUDIO_HOME", "STUDIO_NO_WINDOWS_FOR_TESTS", "HOME", "ASSISTANT_TEST_OPEN", "ASSISTANT_TEST_CAPCUT", "LIB_STANDIN_MAP"):
        os.environ[k] = s.env[k]
    for p in (str(SCRIPTS), s.env["PYTHONPATH"]):
        if p not in sys.path:
            sys.path.insert(0, p)
    import kit as kit_mod
    import reel_page
    import single_posts
    import talking_rec
    return reel_page, single_posts, kit_mod, talking_rec


# ---------- 1. the order of the cards, everywhere ----------

def check_order(s, mods):
    reel_page, SP, kit_mod, _TR = mods
    code, pg = s.page(A)
    case("a post kit's chooser opens", code == 200 and "id='chooser'" in pg)
    case("her order on a post kit's chooser: Just photos, Behind the scenes, B-roll, Talking to camera", [c[0] for c in cards_of(pg)] == HER_ORDER, cards_of(pg))
    code, pg = s.page("My vault")
    case("her order on the vault's chooser", code == 200 and [c[0] for c in cards_of(pg)] == HER_ORDER, cards_of(pg))
    case("the vault's chooser without use= says her usual line", say_of(pg) == reel_page.VAULT_KIND_WORDS["chooser_say"], say_of(pg))
    # a single post with no photo (v33: one video, no photos): only the kinds it can be, in her order
    bare = s.content / "2026-11-03 Bare clip"
    (bare / ".kit").mkdir(parents=True)
    (bare / "Footage").mkdir()
    shutil.copyfile(str(s.content / A / "Footage" / "SAME.MOV"), str(bare / "Footage" / "talk.mov"))
    (bare / ".kit" / "kit.json").write_text(json.dumps({"name": "Bare clip", "date": "2026-11-03", "folder": bare.name, "single": True}), encoding="utf-8")
    (bare / ".kit" / "sheet.json").write_text(json.dumps({"single": True, "folder": str(bare / "Photos"), "photos": [], "retired": []}), encoding="utf-8")
    code, pg = s.page(bare.name)
    case("a single post with no photo shows only B-roll and Talking to camera, in that order", code == 200 and [c[0] for c in cards_of(pg)] == ["kBroll", "kTalk"], cards_of(pg))
    code, pg = s.page(bare.name, "photos")
    case("its Just photos address leads back to the chooser", code == 200 and "id='chooser'" in pg)
    # the standing Single posts kit with nothing in it yet is never "bare" (her section 13, third round)
    kit = SP.standing_kit("photos")
    case("the standing Single posts kit is made", kit.is_dir() and SP.is_standing_kit(kit), str(kit))
    code, pg = s.page(kit.name)
    case("the standing kit's chooser shows all four cards, in her order (the bare line)", code == 200 and [c[0] for c in cards_of(pg)] == HER_ORDER, (code, cards_of(pg)))
    case("the standing kit's chooser path says Single posts › Reels, never a post kit", "Single posts" in crumbs_of(pg) and "post kit" not in crumbs_of(pg), crumbs_of(pg))
    return kit


# ---------- 2. the card she presses wins ----------

def check_kind_wins(s, mods):
    reel_page, _SP, _kit, _TR = mods
    before = s.rec_of(A)
    code, pg = s.page(A, "bts")
    case("a reel with no kind yet is drawn as the address asks (bts), nothing written", code == 200 and "behind the scenes" in pg and s.rec_of(A) == before)
    code, pg = s.page(A, "photos")
    case("... and as photos, still nothing written", code == 200 and s.rec_of(A) == before)
    code, j = s.ver(A, op="new", kind="bts")
    case("a bts reel is started (as the page's + Start a new reel does)", code == 200 and j.get("kind") == "bts", j)
    st = s.rstate(A)
    v_bts = st["current"]
    n0 = len(st["versions"])
    code, loc = s.location(A, "photos")
    case("Just photos pressed with a bts reel open: a 303 to its own address", code == 303 and loc == "/reel.html?kit=" + quote(A) + "&kind=photos", (code, loc))
    st = s.rstate(A)
    v_photos = st["current"]
    kinds = {v["id"]: v["kind"] for v in st["versions"]}
    case("a NEW Just photos reel is open; the bts reel is still bts", kinds.get(v_photos) == "photos" and kinds.get(v_bts) == "bts" and len(st["versions"]) == n0 + 1, kinds)
    code, pg = s.page(A, "photos")
    case("the page after the 303 is the Just photos page", code == 200 and "<title>" in pg and " reel</title>" in pg, re.search(r"<title>(.*?)</title>", pg).group(1) if "<title>" in pg else pg[:80])
    before = s.rec_of(A)
    code, pg = s.page(A, "photos")
    case("pressed again: the same reel, byte for byte", code == 200 and s.rec_of(A) == before)
    code, loc = s.location(A, "bts")
    st = s.rstate(A)
    case("Behind the scenes pressed: the shoot's bts reel is opened, no third reel", code == 303 and st["current"] == v_bts and len(st["versions"]) == n0 + 1, (code, st["current"], len(st["versions"])))
    before = s.rec_of(A)
    code, pg = s.page(A, "bts")
    case("the bts reel's own page, byte for byte", code == 200 and "behind the scenes" in pg and s.rec_of(A) == before)
    code, loc = s.location(A, "broll")
    st = s.rstate(A)
    kinds = {v["id"]: v["kind"] for v in st["versions"]}
    case("B-roll pressed: a new B-roll reel (the shoot had none); nothing turned into B-roll", code == 303 and kinds.get(st["current"]) == "broll"
         and kinds.get(v_bts) == "bts" and kinds.get(v_photos) == "photos" and len(st["versions"]) == n0 + 2, kinds)
    code, pg = s.page(A, "nope")
    case("an unknown kind is the chooser", code == 200 and "id='chooser'" in pg)
    # the open reel's kind no longer wins: three shoots' addresses, each its own page
    titles = {}
    for kind in ("photos", "bts", "broll"):
        s.location(A, kind)
        code, pg = s.page(A, kind)
        m = re.search(r"<title>(.*?)</title>", pg)
        titles[kind] = m.group(1) if m else ""
    case("each kind's address lands on that kind's page, whatever was open", titles["photos"].endswith(" reel") and titles["bts"].endswith("behind the scenes") and titles["broll"].endswith("B-roll"), titles)


# ---------- 3. use= on the vault ----------

def check_use(s, mods):
    reel_page, _SP, _kit, _TR = mods
    use = A + ":m1-aaaaaa"
    code, pg = s.page("My vault", more="&use=" + quote(use, safe=""))
    cards = cards_of(pg)
    case("the chooser after Use it in a reel shows all four cards, in her order", code == 200 and [c[0] for c in cards] == HER_ORDER, cards)
    hrefs = {c[0]: c[1] for c in cards}
    case("Behind the scenes and B-roll carry the clip", all("use=" + quote(use, safe="") in hrefs[k] for k in ("kBts", "kBroll")), hrefs)
    case("Just photos opens as it always does (no clip in its address)", "use=" not in hrefs["kPhotos"], hrefs["kPhotos"])
    case("Talking to camera carries the clip to the talking page", hrefs["kTalk"].startswith("/talking.html?kit=") and "use=" + quote(use, safe="") in hrefs["kTalk"], hrefs["kTalk"])
    case("her line under the heading", say_of(pg) == USE_SAY, say_of(pg))
    case("her line is in the words table, whole", reel_page.USE_WORDS["use_say"] == USE_SAY)
    st = s.rstate("My vault")
    n0 = len(st["versions"])
    code, loc = s.location("My vault", "bts", "&use=" + quote(use, safe=""))
    case("Behind the scenes with the clip: a 303 to the bts address, the clip no longer in it", code == 303 and loc == "/reel.html?kit=My%20vault&kind=bts", (code, loc))
    st = s.rstate("My vault")
    kinds = {v["id"]: v["kind"] for v in st["versions"]}
    case("a NEW bts reel is open", len(st["versions"]) == n0 + 1 and kinds.get(st["current"]) == "bts", kinds)
    mine = [m for m in st["moments"] if m.get("by") == "you"]
    case("the clip is under Your clips for this reel, from the shoot's record (its label, start and end)",
         len(mine) == 1 and mine[0].get("label") == "Laughing on the way back from the water" and mine[0]["start"] == 1.0 and mine[0]["end"] == 4.0, mine)
    v_bts = st["current"]
    code, loc = s.location("My vault", "broll", "&use=" + quote(use, safe=""))
    st = s.rstate("My vault")
    kinds = {v["id"]: v["kind"] for v in st["versions"]}
    case("B-roll with the clip: another NEW reel, the bts one untouched", code == 303 and len(st["versions"]) == n0 + 2 and kinds.get(st["current"]) == "broll" and kinds.get(v_bts) == "bts", kinds)
    case("... with the clip in it too", any(m.get("by") == "you" for m in st["moments"]))
    n1 = len(st["versions"])
    had_photos = any(v["kind"] == "photos" for v in st["versions"])
    code, loc = s.location("My vault", "photos", "&use=" + quote(use, safe=""))
    st = s.rstate("My vault")
    case("Just photos with use= in its address: opened as always (the shoot's photos reel, or a new one), no clip", code == 303 and not any(m.get("by") == "you" for m in st["moments"])
         and len(st["versions"]) == n1 + (0 if had_photos else 1), (code, [m.get("label") for m in st["moments"]], len(st["versions"]) - n1))
    code, loc = s.location("My vault", "photos", "&use=" + quote(use, safe=""))
    st2 = s.rstate("My vault")
    case("...and again, with that photos reel open: the page itself (200), no new reel: the clip in the address is ignored for Just photos",
         code == 200 and len(st2["versions"]) == len(st["versions"]) and st2["current"] == st["current"], (code, len(st2["versions"]) - len(st["versions"])))
    code, loc = s.location("My vault", "bts", "&use=" + quote("Nowhere:m1-aaaaaa", safe=""))
    st2 = s.rstate("My vault")
    case("a clip of a shoot that isn't there: the reel opens, empty, and the page still says bts", code == 303 and {v["id"]: v["kind"] for v in st2["versions"]}[st2["current"]] == "bts")
    return v_bts


# ---------- 4. single posts ----------

def make_post(s, mods, kind, photos=(), videos=(), pid=None):
    """A single post in the standing kit, as the box's finish would make it."""
    import secrets
    reel_page, SP, kit_mod, _TR = mods
    kit = SP.standing_kit(kind)
    moves = []
    for i, name in enumerate(photos):
        (kit / "Photos").mkdir(exist_ok=True)
        (kit / "Photos" / name).write_bytes(TINY)
        moves.append({"done": True, "into": "Photos", "dst": name})
    for name in videos:
        sub = "Talking" if kind == "talking" else "Footage"
        (kit / sub).mkdir(exist_ok=True)
        if not (kit / sub / name).exists():
            os.link(str(s.content / A / "Footage" / "SAME.MOV"), str(kit / sub / name))
        moves.append({"done": True, "into": sub, "dst": name})
    if photos:
        kit_mod.sheet(kit, quick=True)
    run = {"id": pid or secrets.token_hex(8), "ask": {"kind": kind}, "moves": moves}
    return kit, SP.finish(kit, run), run["id"]


def check_single(s, mods):
    reel_page, SP, kit_mod, TR = mods
    kit, url, pid1 = make_post(s, mods, "photos", photos=("one.jpg", "two.jpg"))
    post1 = next(p for p in SP.load_posts(kit)["posts"] if p["id"] == pid1)
    code, pg = s.page(kit.name, "photos")
    crumbs = crumbs_of(pg)
    case("a single post's page opens on its own kind", code == 200 and " reel</title>" in pg, code)
    case("the path at the top says the post: Home › Single posts › " + post1["name"], "|Single posts|" in crumbs and post1["name"] in crumbs and "post kit" not in crumbs, crumbs)
    case("Single posts on the path links to its page", "href='/single-posts'" in pg)
    case("From your library (the stand-in) is in the photos step of a Just photos post", MARK + " photos" in pg and pg.find("id='step1'") < pg.find(MARK + " photos") < pg.find("</section>", pg.find("id='step1'")))
    case("... and not in its footage step", MARK + " clips" not in pg)
    case("\"Let the Assistant choose\" says the library looks through the whole library", reel_page.OUR_WORDS["lib_claude_words"] in pg)
    s.location(A, "photos")
    code, pg2 = s.page(A, "photos")
    case("a plain post kit's page has no From your library section", code == 200 and MARK not in pg2, code)
    st = s.rstate(kit.name)
    n0 = len(st["versions"])
    code, pg = s.page(kit.name, "broll")
    st = s.rstate(kit.name)
    case("a card for another kind than the post's: a plain page saying so, no reel of nobody's",
         code == 200 and reel_page.OUR_WORDS["single_other_kind"].format(kind="b-roll") in pg and len(st["versions"]) == n0 and st["current"] == post1["reel"], (code, len(st["versions"])))
    kit2, url2, pid2 = make_post(s, mods, "bts", photos=("three.jpg",), videos=("own.mov",))
    post2 = next(p for p in SP.load_posts(kit2)["posts"] if p["id"] == pid2)
    case("a second single post (behind the scenes) in the same standing kit", kit2 == kit and post2.get("reel") and post2["reel"] != post1["reel"], post2)
    code, pg = s.page(kit.name, "bts")
    case("its page: From your library in the footage step (clips) and the photos step (photos)", code == 200 and MARK + " clips" in pg and MARK + " photos" in pg
         and pg.find("id='step0'") < pg.find(MARK + " clips") < pg.find("</section>", pg.find("id='step0'")))
    case("its path says its own name", post2["name"] in crumbs_of(pg) and post1["name"] not in crumbs_of(pg), crumbs_of(pg))
    kit3, url3, pid3 = make_post(s, mods, "broll", videos=("roll.mov",))
    code, pg = s.page(kit.name, "broll")
    case("a B-roll post: From your library in the footage step only", code == 200 and MARK + " clips" in pg and MARK + " photos" not in pg)
    return kit, post1, post2


# ---------- 5. the chat: from-library ----------

def check_from_library(s, mods, kit, post2):
    import subprocess
    reel_page, SP, kit_mod, _TR = mods
    lib_photo = s.content / B / "Photos" / sorted(p.name for p in (s.content / B / "Photos").iterdir() if p.suffix == ".jpg")[0]
    lib_clip = s.content / A / "Footage" / "IMG_1234.MOV"
    Path(s.env["LIB_STANDIN_MAP"]).write_text(json.dumps({"p1": str(lib_photo), "c:" + A + ":m1-aaaaaa": str(lib_clip)}), encoding="utf-8")

    def run(*args):
        r = subprocess.run([sys.executable, str(SCRIPTS / "reel_page.py"), "from-library", kit.name, "--post", post2["name"], "--for", "moms laughing"] + (["--ids", *args] if args else []),
                           capture_output=True, text=True, encoding="utf-8", env=s.env, timeout=300)
        return r.returncode, (r.stdout + r.stderr).strip()
    code, out = run("p1", "c:" + A + ":m1-aaaaaa")
    case("from-library runs", code == 0, out[-400:])
    photo_name, clip_name = lib_photo.name, lib_clip.name
    case("the library's photo is in the Single posts kit's Photos as the very same file (a link)", (kit / "Photos" / photo_name).is_file() and inode(kit / "Photos" / photo_name) == inode(lib_photo))
    case("the library's clip's video is in its Footage as the very same file", (kit / "Footage" / clip_name).is_file() and inode(kit / "Footage" / clip_name) == inode(lib_clip))
    import arrange
    rows = arrange.sheet_rows(kit)
    by = {Path(x["file"]).name: x["n"] for x in rows}
    case("the list was made again, the photo numbered, every earlier number kept", photo_name in by and by.get("one.jpg") == 1 and by.get("two.jpg") == 2 and by.get("three.jpg") == 3, by)
    post = next(p for p in SP.load_posts(kit)["posts"] if p["id"] == post2["id"])
    case("the files joined the post", photo_name in post.get("photos", []) and clip_name in post.get("videos", []), post)
    st = reel_page.state(kit, post2["reel"])          # the post's own reel (another post's may be the open one)
    case("the clip is a clip of the post's reel, with the shoot's start, end and name",
         any(m.get("by") == "you" and m.get("start") == 1.0 and m.get("end") == 4.0 and m.get("label") == "Laughing on the way back from the water" for m in st["moments"]), st["moments"])
    case("the photo is the Assistant's pick for the post", [x["n"] for x in st["claude"]] == [by.get(photo_name)], st["claude"])
    n_moments = len(st["moments"])
    before = s.rec_of(kit.name)
    code, out = run("p1", "c:" + A + ":m1-aaaaaa")
    st = reel_page.state(kit, post2["reel"])
    case("run twice: nothing added twice (no second file, no second clip, the record byte for byte)",
         code == 0 and len(st["moments"]) == n_moments and not (kit / "Footage" / "IMG_1234 2.MOV").exists() and s.rec_of(kit.name) == before, out[-300:])
    code, out = run()
    case("with no ids: a STOP and nothing changed", code != 0 and "STOP" in out and s.rec_of(kit.name) == before)
    before_a = s.rec_of(A)
    r = subprocess.run([sys.executable, str(SCRIPTS / "reel_page.py"), "from-library", A, "--for", "x", "--ids", "p1"], capture_output=True, text=True, encoding="utf-8", env=s.env, timeout=120)
    case("on a plain post kit: refused in plain words, its record and Photos untouched", r.returncode != 0 and reel_page.OUR_WORDS["lib_not_single"] in r.stdout + r.stderr
         and s.rec_of(A) == before_a and not ((s.content / A / "Photos" / lib_photo.name).exists() and inode(s.content / A / "Photos" / lib_photo.name) == inode(lib_photo)), (r.stdout + r.stderr)[-200:])
    env = dict(s.env)
    env.pop("PYTHONPATH", None)
    r = subprocess.run([sys.executable, str(SCRIPTS / "reel_page.py"), "from-library", kit.name, "--post", post2["name"], "--for", "x", "--ids", "p1"], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    case("with no library_page on this computer: said plainly, nothing changed", r.returncode != 0 and reel_page.OUR_WORDS["lib_no_library"] in r.stdout + r.stderr and s.rec_of(kit.name) == before, (r.stdout + r.stderr)[-200:])


# ---------- 6. the talking video from the library ----------

def check_talking(s, mods):
    reel_page, SP, kit_mod, TR = mods
    vault = s.vault()
    use = A + ":m1-aaaaaa"
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=120)
    c.request("GET", "/talking.html?kit=" + VQ + "&use=" + quote(use, safe=""), headers={"Host": "127.0.0.1:%d" % s.port})
    r = c.getresponse()
    r.read()
    loc = r.getheader("Location")
    c.close()
    case("Talking to camera with a vault clip: a 303 to the vault's talking page", r.status == 303 and loc == "/talking.html?kit=" + VQ, (r.status, loc))
    linked = vault / "Talking" / "IMG_1234.MOV"
    case("the shoot's video is in the vault's Talking folder as the very same file (pointed at, never copied)", linked.is_file() and inode(linked) == inode(s.content / A / "Footage" / "IMG_1234.MOV"))
    case("the shoot's own file is untouched", (s.content / A / "Footage" / "IMG_1234.MOV").is_file())
    rec = TR.load(vault)
    case("the open talking reel is on that video", rec.get("video") == "IMG_1234.MOV", rec.get("video"))
    info0 = TR.reel_info(vault)
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=120)
    c.request("GET", "/talking.html?kit=" + VQ + "&use=" + quote(use, safe=""), headers={"Host": "127.0.0.1:%d" % s.port})
    r = c.getresponse()
    r.read()
    c.close()
    info1 = TR.reel_info(vault)
    names = sorted(n for n in os.listdir(vault / "Talking") if not n.startswith("."))
    case("pressed again with a talking reel already on a video: a new talking reel on it, no second file", r.status == 303 and len(info1["versions"]) == len(info0["versions"]) + 1 and names == ["IMG_1234.MOV"], (names, info1))
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=120)
    c.request("GET", "/talking.html?kit=" + VQ + "&use=" + quote("Nowhere:m1-aaaaaa", safe=""), headers={"Host": "127.0.0.1:%d" % s.port})
    r = c.getresponse()
    body = r.read().decode("utf-8", "replace")
    c.close()
    case("a clip of a shoot that isn't there: a plain page with the words, nothing linked", r.status == 200 and reel_page.VAULT_OUR_WORDS["vault_not_in"] in html_mod.unescape(body) and names == sorted(n for n in os.listdir(vault / "Talking") if not n.startswith(".")))
    code, j, raw = s.get("/talking.html?kit=" + VQ)
    case("the vault's talking page opens (no use=)", code == 200 and b"talkData" in raw)
    # a talking single post whose video is a link in the Single posts kit's Talking folder (Lane L's link_into)
    kit, url, pid = make_post(s, mods, "talking", videos=("Talk take.mov",))
    post = next(p for p in SP.load_posts(kit)["posts"] if p["id"] == pid)
    case("a talking single post from a linked video is made, on it", post.get("talk") and TR.load(kit).get("video") == "Talk take.mov", (post, TR.load(kit).get("video")))
    code, j, raw = s.get("/talking.html?kit=" + SQ)
    pg = raw.decode("utf-8", "replace")
    case("its talking page opens", code == 200 and b"talkData" in raw)
    case("its path says the post: Home › Single posts › " + post["name"], post["name"] in crumbs_of(pg) and "post kit" not in crumbs_of(pg), crumbs_of(pg))
    st = s.get("/talking-state?kit=" + SQ)[1]
    vids = [v.get("name") for v in (st or {}).get("videos") or []]
    case("the page lists the linked video as this post's", "Talk take.mov" in vids, vids)


# ---------- 7. the page in a hidden Chrome ----------

def check_page(c, s, mods, v_bts, kit, post1):
    reel_page, _SP, _kit, _TR = mods
    # the vault's bts reel from use=: the empty group, and the footage player on the clip's video
    s.ver("My vault", op="switch", id=v_bts)
    c.open(s.url("/reel.html?kit=" + VQ + "&kind=bts"))
    c.wait_for("window.Reel && window.Reel.state() && document.querySelectorAll('#vcRes details').length > 0", 40)
    case("nothing added straight to the vault: no \"Added to my vault\" group", c.count("#vcRes details.vfold.mine") == 0)
    case("her small line at the bottom, with + Add clips", c.count("#vcRes .addhere.addlast") == 1 and c.text("#vcRes .addhere.addlast span") == EMPTY_CLIPS and c.count("#vcAddClips") == 1, c.text("#vcRes .addhere.addlast span") if c.count("#vcRes .addhere.addlast") else None)
    case("the shoots' folds are still there", c.count("#vcRes details.vfold") >= 2)
    key = reel_page.member_key(A, s.content / A / "Footage" / "IMG_1234.MOV")
    try:
        c.wait_for("(function(){ var v = document.getElementById('edVid'); return !!v && (v.getAttribute('src') || '').indexOf(%s) > -1; })()" % json.dumps(key), 90)
    except Exception:  # noqa: BLE001  (said by the check below)
        pass
    case("the footage player opens on the clip's own video, not the first in the list", c.js("(document.getElementById('edVid').getAttribute('src') || '')").find(key) > -1,
         c.js("(document.getElementById('edVid').getAttribute('src') || '')"))
    # the photos step's empty group
    c.wait_for("document.querySelectorAll('#all details').length > 0", 40)
    case("the photos step: no empty Added to my vault group, her line instead",
         c.count("#all details.vfold.mine.addlast") == 1 and c.js("document.querySelector('#all details.vfold.mine.addlast summary').hidden") and c.text("#all .vfold.addlast .line1") == EMPTY_PHOTOS,
         c.text("#all .vfold.addlast .line1") if c.count("#all .vfold.addlast .line1") else None)
    case("+ Add photos is there", c.count("#vpAdd") == 1)
    # the single post's line to copy
    ok, where = _SP.open_post(post1["id"])          # as the Single posts page opens a post: its reel made the open one
    case("the Single posts page opens the Just photos post on its own page", ok and where.endswith("&kind=photos"), where)
    c.open(s.url(where))
    c.wait_for("window.Reel && window.Reel.state() && document.getElementById('photoPaste').textContent.length > 0", 40)
    line = c.text("#photoPaste")
    case("the line to copy on a single post's page is the library's, with the post's name", line.startswith("Pick from my library for my single post ") and post1["name"] in line, line)
    c.set_value("#photoAskIn", "moms laughing, from any shoot")
    c.js("document.getElementById('photoAskIn').dispatchEvent(new Event('input', {bubbles: true}))")
    case("with a note: \"Pick from my library for my single post <name>: <their words>\"", c.text("#photoPaste") == "Pick from my library for my single post " + post1["name"] + ": moms laughing, from any shoot", c.text("#photoPaste"))
    case("the chooser's cards in her order on the page itself", c.js("Array.from(document.querySelectorAll('#chooser .kind')).map(function(a){ return a.id; })") in ([], HER_ORDER))
    c.open(s.url("/reel.html?kit=" + quote(A, safe="")))
    c.wait_for("document.querySelectorAll('#chooser .kind').length === 4", 20)
    case("a post kit's chooser in a browser: her order", c.js("Array.from(document.querySelectorAll('#chooser .kind')).map(function(a){ return a.id; })") == HER_ORDER)
    case("no page errors", not c.page_errors(), c.page_errors())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9960)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips, and the clips made with its video tools: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-reel-v36-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    standin = run / "standin"
    standin.mkdir()
    (standin / "library_page.py").write_text(STANDIN, encoding="utf-8")
    s = World(run, a.port, standin)
    try:
        group("(making two shoots with footage and named clips, a third without, and the vault)")
        vrc.make_world(s, run)
        mods = modules(s)
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 20 and s.port not in (8790, 8791, 8792, 8799))
        group("her order of the cards, on every chooser")
        check_order(s, mods)
        group("the card she presses wins")
        check_kind_wins(s, mods)
        group("Use it in a reel: the chooser with a clip, a new reel with it in")
        v_bts = check_use(s, mods)
        group("single posts: the path, From your library, the bare line, the line to copy")
        kit, post1, post2 = check_single(s, mods)
        group("the chat: from-library (with the stand-in's link_into)")
        check_from_library(s, mods, kit, post2)
        group("the talking video from the library")
        check_talking(s, mods)
        if a.no_chrome:
            skip("the page in a browser: --no-chrome")
        elif not chrome_drive.find_chrome():
            skip("the page in a browser: no Chrome on this computer")
        else:
            group("the page in a hidden Chrome")
            with chrome_drive.Chrome(run / "chrome", size=(1280, 900), extra_args=vrc.LIGHT) as c:
                check_page(c, s, mods, v_bts, kit, post1)
    finally:
        s.stop()
    print("\n%d checks, %d failed" % (core.COUNT[0], len(core.FAILED)))
    for f in core.FAILED:
        print("  FAILED: " + f)
    if not a.work and not core.FAILED:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print("kept: " + str(run))
    return 1 if core.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
