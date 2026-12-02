#!/usr/bin/env python3
"""Nicole's v36, the join (Dec 2): the five lanes against each other's real files, never a stand-in.

    python3 tests/guard.py 3000 python3 tests/v36_join_check.py [--port 9690] [--work <folder under /private/tmp>]

What it holds (each a rehearsal the lanes asked the join for):
  the four reels   Your library's "Make a single post with this" for each of the four reels (Just photos from photos,
                   Behind the scenes and B-roll from a clip, Talking to camera from a clip): the box's job finishes,
                   its page opens on that post's own kind, a clip is under the post's own reel with its shoot's start,
                   end and name, and the files are the shoot's own (a hard link, never a second copy)
  talking          the talking video from a library clip: the post's talking reel is on a file in the Single posts
                   kit's Talking folder that IS the shoot's video (the same inode)
  empty designs    POST /single-empty for a carousel and for stories: the designer opens on no photo, with From your
                   library under the tray, and its path says Single posts (linked to the Single posts page)
  the old vault    the My vault post kit page's address answers 303 to /library (posting_queue.to_library, the server
                   side, since the join); /vault.html answers 302 to /library
  bring-vault      a reel started on the vault after the first bring-over becomes a single post the next time the post
                   kits page opens (Lane R's ask), and a page opened again with nothing new brings nothing
  the queue name   the home page's My editing queue names a renamed shoot as the queue shows it (edit_queue.shown_name)

Pretend shoots under /private/tmp (tests/vault_reel_check.py's world), a scratch STUDIO_HOME,
STUDIO_NO_WINDOWS_FOR_TESTS; never the real ~/.studio, a drive, CapCut, Calendar, Finder or ports 8790 to 8792 and
8799. Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with sips and the clips with the Mac's video tools); elsewhere SKIP, exit 0.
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
from vault_core_check import A, B, case, group  # noqa: E402
from library_check import skip, wait, standing, posts_of, source_of  # noqa: E402

LIB_MARK = "class='libtray-mount' data-piece='photos'"


def where(s, path):
    """(status, Location) of a GET, not followed."""
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
    c.request("GET", path, headers={"Host": "127.0.0.1:%d" % s.port})
    r = c.getresponse()
    r.read()
    loc = r.getheader("Location")
    c.close()
    return r.status, loc


def page(s, path):
    """The page at `path`, 303s followed (a single post's page settles on its own address)."""
    for _ in range(4):
        code, loc = where(s, path)
        if code not in (301, 302, 303) or not loc:
            break
        path = loc
    code, _j, raw = s.get(path)
    return code, path, raw.decode("utf-8", "replace")


def inode(p):
    st = os.stat(p)
    return (st.st_ino, st.st_dev)


def make(s, kind, ids):
    """Make a single post with these from Your library; the box's last answer."""
    code, j = s.post("/library-make", {"kind": kind, "ids": ids})
    if not (code == 200 and j and j.get("ok") and j.get("tray")):
        return None, (code, j)
    tid = j["tray"]
    st = wait(lambda: (lambda x: x if x and x.get("state") in ("done", "stopped", "taken", "none") else None)(
        s.get("/box-status?tray=" + quote(tid))[1]), 180)
    return st, tid


def modules(s):
    os.environ.update(STUDIO_HOME=str(s.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1")
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import reel_page
    import single_posts
    import talking_rec
    return reel_page, single_posts, talking_rec


def check_four_reels(s, d):
    reel_page, SP, TR = modules(s)
    pa, pb = [p["id"] for p in d["photos"] if p["key"] == A][:2]
    cid = "c:%s:m1-aaaaaa" % A                    # "Laughing on the way back from the water", 1.0 to 4.0
    clip_src = s.content / A / "Footage" / "IMG_1234.MOV"
    asks = (("photos", [pa, pb]), ("bts", [cid, pa]), ("broll", [cid]), ("talking", [cid]))
    for kind, ids in asks:
        before = {p["id"] for p in posts_of(standing(s))} if standing(s) else set()
        st, tid = make(s, kind, ids)
        ok = bool(st) and st.get("state") == "done" and bool(st.get("go"))
        case("%s from the library: the box's job finishes and hands back the post's page" % kind, ok, (st, tid))
        if not ok:
            continue
        kit = standing(s)
        post = next((p for p in posts_of(kit) if p["id"] not in before), None)
        case("%s: one new single post of that kind" % kind, post is not None and post.get("kind") == kind, post)
        if post is None:
            continue
        code, landed, pg = page(s, st["go"])
        if kind == "talking":
            case("talking: its page is the talking page (200)", code == 200 and landed.startswith("/talking.html?kit="), (code, landed))
            rec = json.loads((kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
            ref = post.get("talk")
            v = None
            for x in [rec] + list(rec.get("versions") or []):
                if isinstance(x, dict) and (x.get("id") == ref or ref is None) and x.get("video"):
                    v = x["video"]
                    break
            v = v or rec.get("video")
            f = (kit / TR.TALKING / v) if v else None
            case("talking: the post's talking video is in the Single posts kit's Talking folder and IS the shoot's video (same inode)",
                 bool(f) and f.is_file() and inode(f) == inode(clip_src), (v, post))
            continue
        case("%s: its page is the reel page on its own kind (200)" % kind, code == 200 and landed.startswith("/reel.html?kit=") and ("kind=" + kind) in landed, (code, landed))
        stt = reel_page.state(kit, post["reel"])
        if kind in ("bts", "broll"):
            moms = [m for m in stt["moments"] if m.get("label") == "Laughing on the way back from the water"]
            case("%s: the clip is under the post's own reel with its shoot's start and end" % kind,
                 len(moms) == 1 and moms[0].get("start") == 1.0 and moms[0].get("end") == 4.0, stt["moments"])
            vids = [n for n in post.get("videos") or [] if (kit / "Footage" / n).is_file() and inode(kit / "Footage" / n) == inode(clip_src)]
            case("%s: the post's video is the shoot's own file (a hard link)" % kind, len(vids) == 1, post.get("videos"))
        if kind in ("photos", "bts"):
            files = [kit / "Photos" / n for n in post.get("photos") or []]
            srcs = {inode(source_of(s, d, i)) for i in ids if i.startswith("p")}
            case("%s: the post's photos are the shoot's own files (hard links)" % kind,
                 files and {inode(f) for f in files} == srcs, (post.get("photos"), len(srcs)))
            case("%s: the page carries From your library in its photos step" % kind, LIB_MARK in pg)


def check_empty_designs(s):
    for kind in ("carousel", "stories"):
        code, j = s.post("/single-empty", {"kind": kind})
        ok = code == 200 and j and j.get("ok") and "/design.html?kit=" in (j.get("url") or "")
        case("POST /single-empty %s: a new empty post and its designer's address" % kind, ok, (code, j))
        if not ok:
            continue
        code, landed, pg = page(s, j["url"])
        case("%s: the designer opens on no photo (200), From your library under the tray" % kind,
             code == 200 and "id='strip'" in pg and LIB_MARK in pg and pg.index("id='thumbs'") < pg.index(LIB_MARK), (code, landed))
        crumbs = re.search(r"<nav[^>]*>(.*?)</nav>", pg, flags=re.S)
        crumbs = crumbs.group(1) if crumbs else ""
        case("%s: the designer's path says Single posts, linked to the Single posts page, never a post kit" % kind,
             "href='/single-posts'" in crumbs and "Single posts" in crumbs and "post kit" not in crumbs, crumbs[:300])


def check_old_vault(s):
    v = s.vault()
    code, loc = where(s, "/content/" + quote(v.name, safe="") + "/Post%20kit.html")
    case("the old My vault post kit page answers 303 to /library (the server's own redirect)", code == 303 and loc == "/library", (code, loc))
    code, loc = where(s, "/vault.html")
    case("/vault.html answers 302 to /library", code == 302 and loc == "/library", (code, loc))
    code, _landed, pg = page(s, "/library")
    case("... and /library is the library page (200)", code == 200 and "<title>" in pg, code)
    other = s.content / A
    code, _loc = where(s, "/content/" + quote(other.name, safe="") + "/Post%20kit.html")
    case("a plain post kit's page is not sent anywhere (200)", code == 200, code)


def check_bring_again(s):
    reel_page, SP, _TR = modules(s)
    code, _j, _r = s.get("/post-kits-data")
    case("the post kits page's data (it runs the bring-over)", code == 200, code)
    v = s.vault()
    log = json.loads((v / ".kit" / SP.BRING_LOG).read_text(encoding="utf-8")) if (v / ".kit" / SP.BRING_LOG).is_file() else {}
    n0 = len(posts_of(standing(s)))
    # the old door: Use it in a reel on a vault clip starts a NEW B-roll reel on the vault with the clip in it
    code, loc = where(s, "/reel.html?kit=" + quote(v.name, safe="") + "&kind=broll&use=" + quote(A + ":m1-aaaaaa", safe=""))
    case("a reel started on the vault through its old door (Use it in a reel), after the bring-over", code == 303 and loc, (code, loc))
    code, _j, _r = s.get("/post-kits-data")
    posts = posts_of(standing(s))
    new = [p for p in posts[n0:] if p.get("from_vault")]
    case("the post kits page opened again brings it over as a single post (Lane R's ask at the join)", len(new) == 1 and new[0].get("kind") == "broll",
         ([(p.get("id"), p.get("kind")) for p in posts[n0:]], log.get("done")))
    snap = (standing(s) / ".kit" / "single-posts.json").read_bytes()
    code, _j, _r = s.get("/post-kits-data")
    case("... and opened once more with nothing new, nothing is written", (standing(s) / ".kit" / "single-posts.json").read_bytes() == snap)


def check_queue_name(s):
    env = dict(s.env)
    for args in (("add-manual", "--name", "Join shoot"), ("rename", "join shoot", "--to", "The Join Shown")):
        subprocess.run([sys.executable, str(SCRIPTS / "edit_queue.py"), *args], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import home; print(json.dumps(home.facts()['queue']))", str(SCRIPTS)],
                       env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        names = [x.get("name") for x in json.loads(r.stdout.strip().splitlines()[-1])]
    except (ValueError, IndexError):
        names = None
    case("the home page's My editing queue names a renamed shoot as the queue shows it", names is not None and "The Join Shown" in names and "Join shoot" not in names, (names, r.stderr[-200:]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9690)
    ap.add_argument("--work")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-v36-join-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none")
    try:
        group("(two shoots with footage and clips, a third, the library's store)")
        vr.make_world(s, run)
        os.environ.update(STUDIO_HOME=str(s.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1")
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 20 and s.port not in (8790, 8791, 8792, 8799))
        code, d, _raw = s.get("/library-data")
        case("the library's data", code == 200 and d and d.get("ok") and d.get("photos"), code)
        if not (d and d.get("photos")):
            return 1
        group("the old vault's doors lead to Your library")
        check_old_vault(s)
        group("Make a single post with this: the four reels, and the talking video from a clip")
        check_four_reels(s, d)
        group("an empty carousel and an empty stories post open their designers")
        check_empty_designs(s)
        group("bring-vault runs again for a vault reel made after it")
        check_bring_again(s)
        group("the home page's queue name")
        check_queue_name(s)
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
