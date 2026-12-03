#!/usr/bin/env python3
"""The v36 fix round (Dec 2): every fix of the joined build's reviews, held by one check each.

    python3 tests/guard.py 3000 python3 tests/v36_fix_check.py [--port 9700] [--work <folder under /private/tmp>] [--no-chrome]

What it holds (each fix was taken out once in a scratch copy and its check seen to fail):
  before         `reel_page.py from-library --which` with no Single posts kit yet answers NONE, exit 0;
                 `photo_words.py status "My vault"` with no Assistant folder says there is nothing to describe, exit 0;
                 the post kits page draws a Your library card with nothing in it; POST /vault-open makes the
                 Assistant folder first
  id clash       a reel brought from the old My vault (home = the vault, reel v1) and the standing kit's own first
                 reel (also v1): own_post, scope and a library add from the chat land on the NEW post only
  two clips      two clips of one video, picked from the library in the chat, are both in the post's reel, and the
                 line counts both; the library finds a clip whose video is a bare name in its shoot's Footage
  unreadable     the bring-over never says "done" while a vault reel record can't be read
  vault pages    the old vault's reel, talking and designer pages answer 303 to /library, except a piece that is a
                 single post; the designers' shoot menu leaves out the vault and the Single posts kit;
                 `design.py open "Single posts"` with no --design stops
  design post    "Pick from my library" for a carousel single post: --which says design, --post names it, and the
                 photos go into that post's design
  find --all     the whole library listed with no words
  talking        a talking single post's page names the post (title, the lines to copy) and talking_rec.py photos
                 lists only that post's photos, never kit.py sheet
  small          the box's reel kinds in her order; the Create window's line with no post kit; her sample photos on
                 the tiles they are named for; page_for names the post's reel
  back (Chrome)  the browser's Back closes the designer's Add slides window and the Back up a card box, and leaves
                 the page where it is; × closes them with no Back press wasted

Pretend shoots under /private/tmp (tests/vault_reel_check.py's world), a scratch STUDIO_HOME,
STUDIO_NO_WINDOWS_FOR_TESTS; never the real ~/.studio, a drive, CapCut, Calendar, Finder or ports 8790 to 8792 and
8799. Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with sips); elsewhere SKIP, exit 0.
"""
import argparse
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import vault_reel_check as vr  # noqa: E402
from vault_core_check import A, case, group  # noqa: E402
from library_check import skip, wait, standing, posts_of  # noqa: E402


def cli(s, *args, env=None):
    r = subprocess.run([sys.executable, str(SCRIPTS / args[0]), *args[1:]], env=env or s.env, capture_output=True,
                       text=True, encoding="utf-8", timeout=300)
    return r.returncode, r.stdout + r.stderr


def where(s, path):
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
    c.request("GET", path, headers={"Host": "127.0.0.1:%d" % s.port})
    r = c.getresponse()
    r.read()
    loc = r.getheader("Location")
    c.close()
    return r.status, loc


def modules(s):
    os.environ.update(s.env)
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import single_posts
    import reel_page
    return single_posts, reel_page


def make(s, kind, ids):
    code, j = s.post("/library-make", {"kind": kind, "ids": ids})
    if not (code == 200 and j and j.get("ok") and j.get("tray")):
        return None
    tid = j["tray"]
    return wait(lambda: (lambda x: x if x and x.get("state") in ("done", "stopped", "taken", "none") else None)(
        s.get("/box-status?tray=" + quote(tid))[1]), 180)


def check_before(s, run):
    """Before anything exists: a brand-new photographer's answers."""
    code, out = cli(s, "reel_page.py", "from-library", "Single posts", "--which", "--for", "moms laughing")
    case("--which with no Single posts kit yet answers NONE, exit 0 (was STOP, exit 2)", code == 0 and out.startswith("NONE"), (code, out[-300:]))
    empty = run / "empty-home"
    (empty / "home").mkdir(parents=True, exist_ok=True)
    env = dict(s.env, HOME=str(empty / "home"), STUDIO_HOME=str(empty / "studio"))
    code, out = cli(s, "photo_words.py", "status", "My vault", env=env)
    case("photo_words.py status \"My vault\" with no Assistant folder: nothing to describe, exit 0", code == 0 and "Nothing to describe" in out and "the The" not in out, (code, out[-300:]))
    r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import post_kits; print(json.dumps(post_kits.vault_row()))", str(SCRIPTS)],
                       env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        row = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        row = None
    case("the post kits page's Your library card is there with nothing in it for someone brand new", row == {"photos": 0, "made": False, "pics": []}, (row, r.stderr[-300:]))
    src = (SCRIPTS / "post_kits.py").read_text(encoding="utf-8")
    case("... and the page hides the card only when there is no row", "$('vault').hidden = !v;" in src, None)
    vp = (SCRIPTS / "vault_page.py").read_text(encoding="utf-8")
    case("POST /vault-open makes the Assistant folder first when there is none (new_shoot.ensure_home)", "new_shoot.ensure_home()" in vp.split('if path == "/vault-open":', 1)[1][:900])


def check_id_clash(s):
    SP, RP = modules(s)
    v = s.vault()
    code, out = cli(s, "vault.py", "use-clips", "--reel", "Reel 1", "--clips", "%s:m1-aaaaaa" % A)
    case("a reel on the old vault (Reel 1) with a clip in it", code == 0, out[-300:])
    code, _j, _r = s.get("/post-kits-data")
    kit = standing(s)
    brought = [p for p in posts_of(kit) if p.get("from_vault") and p.get("reel")] if kit else []
    case("the post kits page brings it over as a single post", len(brought) >= 1, [(p.get("id"), p.get("reel")) for p in posts_of(kit)] if kit else None)
    url = SP.make_empty("photos")
    kit = standing(s)
    mine = [p for p in posts_of(kit) if not p.get("home") and p.get("reel")]
    new = mine[-1] if mine else None
    clash = bool(new) and any(p.get("reel") == new.get("reel") for p in brought)
    case("(the clash is set up: the brought post and the new post share a reel id, %s)" % (new or {}).get("reel"), clash, ([p.get("reel") for p in brought], new))
    if not clash:
        return
    case("own_post finds the NEW post for that reel id, never the brought one", (SP.own_post(posts_of(kit), "reel", new["reel"]) or {}).get("id") == new["id"])
    case("page_for names the post's reel in the address (&reel=)", "&reel=" + new["reel"] in SP.page_for(kit, new) and "&reel=" in url, (SP.page_for(kit, new), url))
    b0 = json.dumps(brought[0], sort_keys=True)
    code, out = cli(s, "reel_page.py", "from-library", "Single posts", "--post-id", new["id"], "--for", "", "--ids", "p1", "p2")
    case("a library add from the chat for the new post", code == 0, out[-400:])
    after = {p["id"]: p for p in posts_of(kit)}
    case("... the photos joined the NEW post", len(after[new["id"]].get("photos") or []) == 2, after[new["id"]].get("photos"))
    case("... and the brought post is just as it was", json.dumps(after[brought[0]["id"]], sort_keys=True) == b0, after[brought[0]["id"]])
    sc = SP.scope(kit, "reel", new["reel"]) or {}
    import arrange
    by_name = {Path(x["file"]).name: x["n"] for x in arrange.sheet_rows(kit)}
    want = {by_name.get(n) for n in after[new["id"]].get("photos") or []}
    case("scope() for that reel id is the new post's own photos", set(sc.get("photos") or []) == want and len(want) == 2, (sc, want))
    return new


def check_two_clips(s):
    SP, RP = modules(s)
    SP.make_empty("broll")
    kit = standing(s)
    post = [p for p in posts_of(kit) if not p.get("home") and p.get("kind") == "broll"][-1]
    import library_page
    ids = ["c:%s:m1-aaaaaa" % A, "c:%s:u1-bbbbbb" % A]
    items, left = library_page.resolve(ids)
    found = sorted(x["id"] for x in items if x.get("kind") == "video" and Path(x["src"]).is_file())
    case("the library finds both clips of the shoot's video (its name in the record is a bare name in Footage)", found == sorted(ids) and left == 0, (found, left))
    code, out = cli(s, "reel_page.py", "from-library", "Single posts", "--post-id", post["id"], "--for", "", "--ids", *ids)
    case("two clips of one video, from the chat", code == 0, out[-400:])
    st = RP.state(kit, post["reel"])
    labels = sorted(m.get("label") or "" for m in st["moments"])
    case("... both are clips of the post's reel", len(st["moments"]) == 2, labels)
    case("... and the line counts both", re.search(r"\b2 clips\b", out) is not None, out[-300:])
    code, out2 = cli(s, "reel_page.py", "from-library", "Single posts", "--post-id", post["id"], "--for", "", "--ids", *ids)
    case("... run twice, nothing is added twice", code == 0 and len(RP.state(kit, post["reel"])["moments"]) == 2, out2[-300:])


def check_unreadable(s):
    SP, RP = modules(s)
    v = s.vault()
    f = v / ".kit" / "reel-page.json"
    keep = f.read_bytes() if f.is_file() else None
    try:
        f.write_text("{ not json", encoding="utf-8")
        _pieces, whole = SP._vault_pieces(v)
        case("a vault reel record that can't be read is never 'every part was read'", whole is False, whole)
    finally:
        if keep is not None:
            f.write_bytes(keep)


def check_vault_pages(s):
    v = s.vault()
    q = quote(v.name, safe="")
    code, out = cli(s, "reel_page.py", "reels", v.name, "--new", "--kind", "broll")
    case("(a new, blank reel started on the old vault from the chat)", code == 0, out[-200:])
    for page in ("reel", "talking", "design"):
        code, loc = where(s, "/%s.html?kit=%s&kind=broll" % (page, q) if page == "reel" else "/%s.html?kit=%s" % (page, q))
        case("the old vault's %s page leads to Your library (303 /library)" % page, code == 303 and loc == "/library", (code, loc))
    code, loc = where(s, "/design.html?kit=%s&design=nope-nothing" % q)
    case("... a design that is no post leads there too", code == 303 and loc == "/library", (code, loc))
    SP, RP = modules(s)
    kit = standing(s)
    brought = [p for p in posts_of(kit) if p.get("from_vault") and p.get("reel") and p.get("home")]
    if brought:
        code, loc = where(s, "/reel.html?kit=%s&reel=%s" % (q, quote(brought[0]["reel"])))
        case("... but a reel brought over as a single post still opens where it always did", code in (200, 303) and loc != "/library", (code, loc))
    a = quote(A, safe="")
    code, _loc = where(s, "/reel.html?kit=%s" % a)
    case("a shoot's reel page is not sent anywhere", code in (200, 303) and _loc != "/library", (code, _loc))
    import design
    names = [x.get("kit") or x.get("name") for x in design.shoots_for_page()]
    flat = json.dumps(design.shoots_for_page())
    case("the designers' shoot menu leaves out the old vault and the Single posts kit", v.name not in flat and "Single posts" not in flat and A in flat, names)
    code, out = cli(s, "design.py", "open", "Single posts")
    case("design.py open \"Single posts\" with no --design stops, writing nothing", code != 0 and "isn't a shoot" in out, (code, out[-300:]))


def check_design_post(s):
    SP, RP = modules(s)
    SP.make_empty("carousel")
    kit = standing(s)
    post = [p for p in posts_of(kit) if p.get("kind") == "carousel" and p.get("design")][-1]
    code, out = cli(s, "reel_page.py", "from-library", "Single posts", "--which", "--post", post.get("name") or "")
    ok_which = code == 0 and out.startswith("POST " + post["id"]) and ("design " + post["design"]) in out
    case("--which --post <name> answers the carousel single post, by its design", ok_which, (code, out[-300:], post.get("name")))
    code, out = cli(s, "reel_page.py", "from-library", "Single posts", "--post-id", post["id"], "--for", "", "--ids", "p3", "p4", "p5")
    case("from-library puts the photos in the post's design", code == 0, out[-400:])
    try:
        drec = json.loads((kit / ".kit" / "designs" / (post["design"] + ".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        drec = {}
    nums = [b.get("n") for b in (drec.get("state") or {}).get("blocks") or [] if b.get("n")]
    case("... three photos laid out in that design, filled by the Assistant", len(set(nums)) == 3 and drec.get("filled_by") == "assistant", (nums, drec.get("filled_by")))
    after = {p["id"]: p for p in posts_of(kit)}
    case("... and they joined that post, no other", len(after[post["id"]].get("photos") or []) == 3, after[post["id"]].get("photos"))
    code, out = cli(s, "reel_page.py", "from-library", "Single posts", "--post-id", post["id"], "--for", "", "--ids", "c:%s:m1-aaaaaa" % A)
    case("a clip alone for a carousel post is refused in plain words", code != 0 and "photo" in out.lower(), out[-300:])


def check_find_all(s):
    code, out = cli(s, "library_page.py", "find", "--all")
    case("library_page.py find --all lists the whole library with no words", code == 0 and "Photos in the library: 25" in out and "Clips in the library:" in out, out[:300])
    code, out = cli(s, "library_page.py", "find", "")
    case("... and find with no word says to use --all", "--all" in out, out[-300:])


def check_talking(s):
    st = make(s, "talking", ["c:%s:m1-aaaaaa" % A, "p6"])
    case("a talking single post from the library", bool(st) and st.get("state") == "done", st)
    if not st:
        return
    kit = standing(s)
    post = [p for p in posts_of(kit) if p.get("kind") == "talking"][-1]
    name = post.get("name") or ""
    code, _j, raw = s.get("/talking.html?kit=" + quote(kit.name, safe="") + ("&reel=" + quote(post["talk"]) if post.get("talk") else ""))
    pg = raw.decode("utf-8", "replace")
    title = re.search(r"<title>(.*?)</title>", pg, re.S)
    case("its page's title is the post's name, not the kit's", code == 200 and title and name in title.group(1) and "Single posts talking reel" not in title.group(1), (code, title.group(1) if title else None, name))
    # v37: her lines to copy are kept in the page, hidden and empty (Edit my video does the cut; "go" in the chat the
    # full edit), so the line itself is no longer in the page; what they would be built from still names the post
    m = re.search(r"<script type='application/json' id='talkData'>(.*?)</script>", pg, re.S)
    try:
        short = json.loads(m.group(1)).get("short") if m else None
    except ValueError:
        short = None
    case("its lines to copy would name the post (v37: the page's short name is the post's)", short == "Single posts, " + name, (short, name))
    SP, RP = modules(s)
    import talking_rec
    import arrange
    by_name = {Path(x["file"]).name: x["n"] for x in arrange.sheet_rows(kit)}
    sc = talking_rec.post_scope(kit, name) or {}
    want = {by_name.get(n) for n in post.get("photos") or []}
    others = {by_name.get(n) for p in posts_of(kit) if p["id"] != post["id"] for n in (p.get("photos") or [])} - want
    case("the talking post's photos to place are its own (talking_rec.post_scope), and none of another post's",
         set(sc.get("photos") or []) == want and want and others and not (set(sc.get("photos") or []) & others), (sc, want, others))
    tr = (SCRIPTS / "talking_rec.py").read_text(encoding="utf-8")
    case("... talking_rec.py photos says so and never prints kit.py sheet there; place and its stretches are held to it",
         "say(\"\\n\" + POST_PHOTOS_HERE)" in tr and "_stretches(kit, given, rec, n, eng, scope)" in tr, None)


def check_small(s):
    src = (SCRIPTS / "new_kit_box_js.py").read_text(encoding="utf-8")
    order = [m for m in re.findall(r'data-m="(\w+)"', src.split("nkbMakes", 1)[1]) if m in ("photos", "bts", "broll", "talking")][:4]
    case("the box's reel kinds in her section 2 order: Just photos, Behind the scenes, B-roll, Talking to camera", order == ["photos", "bts", "broll", "talking"], order)
    SP, RP = modules(s)
    import home
    case("the Create window's line with no post kit is \"Start something new.\", in OUR_WORDS", home.OUR_WORDS.get("mk_sub_none") == "Start something new." and "mk_sub_none" not in home.WORDS, None)
    import samples
    page = [k for _, k in home.TILES]
    got = samples._in_page_order([["reel.jpg"], ["car.jpg"], ["st.jpg"], ["kits.jpg"]])
    want = {"t_reel": ["reel.jpg"], "t_carousel": ["car.jpg"], "t_stories": ["st.jpg"], "t_kits": ["kits.jpg"]}
    case("her sample photos land on the tiles they are named for, in the page's order", got == [want[k] for k in page], (page, got))


def check_back(s, run):
    try:
        import chrome_drive
    except ImportError:
        skip("no chrome_drive here")
        return

    def J(c, expr):
        try:
            return c.js(expr)
        except Exception:  # noqa: BLE001  (Back with no entry of the window's own leaves the page: that is the fault)
            return None

    def w(c, cond, secs=15):
        try:
            return c.wait_for(cond, secs)
        except Exception:  # noqa: BLE001
            return None
    url = "http://127.0.0.1:%d/design.html?kit=%s" % (s.port, quote(A, safe=""))
    with chrome_drive.Chrome(run / "chrome") as c:
        c.open(url, 60)
        ok = w(c, "!!(document.getElementById('add-slides') && window.Designer && window.Designer.design)", 60)
        case("the designer opens", bool(ok))
        if ok:
            time.sleep(1)
            n0 = J(c, "history.length")
            addr = J(c, "location.href")
            c.click("#add-slides")
            case("Add slides opens its window", bool(w(c, "!document.getElementById('gallery').hidden")))
            J(c, "history.back()")
            time.sleep(1.2)
            closed = w(c, "document.getElementById('gallery') && document.getElementById('gallery').hidden")
            here = J(c, "location.href")
            case("Back closes it, and the designer stays where it was, on the same design's address", bool(closed) and here == addr, (here, addr))
            if closed and here == addr:
                c.click("#add-slides")
                w(c, "!document.getElementById('gallery').hidden")
                c.key("Escape")
                w(c, "document.getElementById('gallery').hidden")
                time.sleep(0.8)
                st = J(c, "history.state")
                case("Escape closes it and takes its history entry off (no Back press wasted)",
                     J(c, "history.length") <= n0 + 1 and not (st or {}).get("dz") and J(c, "document.getElementById('gallery').hidden"), (J(c, "history.length"), n0, st))
        c.open("http://127.0.0.1:%d/backups" % s.port, 60)
        ok = w(c, "!!document.getElementById('bkOpen') && !!document.getElementById('bk')", 30)
        case("Your backups opens", bool(ok))
        if not ok:
            return
        time.sleep(1)
        OPEN = "(function(){var a=document.getElementById('bkOpen'), b=document.getElementById('firstGo'); (a && a.offsetParent ? a : b).click(); return true;})()"
        J(c, OPEN)
        opened = w(c, "!document.getElementById('bk').hidden")
        case("the Back up a card box opens", bool(opened))
        if not opened:
            return
        J(c, "history.back()")
        time.sleep(1.2)
        closed = w(c, "document.getElementById('bk') && document.getElementById('bk').hidden")
        case("Back closes the box, and Your backups stays", bool(closed) and J(c, "location.pathname") == "/backups", J(c, "location.href"))
        if not closed:
            return
        J(c, OPEN)
        w(c, "!document.getElementById('bk').hidden")
        J(c, "document.getElementById('bkX').click()")
        w(c, "document.getElementById('bk').hidden")
        time.sleep(0.8)
        case("× closes it and takes its history entry off", not (J(c, "history.state") or {}).get("bk") and J(c, "location.pathname") == "/backups", (J(c, "history.length"), J(c, "history.state")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9700)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-v36-fix-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none", PHOTO_WORDS_PRETEND="none")
    s.env.pop("STUDIO_VAULT_PIECES_FOR_TESTS", None)       # this test holds the vault pages' redirect itself
    try:
        group("(two shoots with footage and clips, a third, the library's store)")
        vr.make_world(s, run)
        os.environ.update(s.env)
        os.environ.pop("STUDIO_VAULT_PIECES_FOR_TESTS", None)
        group("before anything is made")
        check_before(s, run)
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 20 and s.port not in (8790, 8791, 8792, 8799))
        group("a brought vault reel and a new post with the same reel id")
        check_id_clash(s)
        group("two clips of one video, from the chat")
        check_two_clips(s)
        group("the bring-over and a record that can't be read")
        check_unreadable(s)
        group("the old vault's pages, the shoot menu and design.py open")
        check_vault_pages(s)
        group("Pick from my library for a carousel single post")
        check_design_post(s)
        group("find --all")
        check_find_all(s)
        group("a talking single post")
        check_talking(s)
        group("small things")
        check_small(s)
        if not a.no_chrome:
            group("Back closes a window (Chrome)")
            check_back(s, run)
    finally:
        s.stop()
    print()
    n_fail = len(vr.core.FAILED)
    print("%d of %d passed%s" % (vr.core.COUNT[0] - n_fail, vr.core.COUNT[0], "" if not n_fail else "; FAILED: %d" % n_fail))
    for f in vr.core.FAILED:
        print("  FAILED:", f)
    if not a.work and not n_fail:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print("kept: " + str(run))
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
