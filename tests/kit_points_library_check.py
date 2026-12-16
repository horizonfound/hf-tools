#!/usr/bin/env python3
"""Your library with a post kit that POINTS at its photos and videos (kit_points.py).   # ours (kit points)

    python3 tests/guard.py 800 python3 tests/kit_points_library_check.py [--work <a folder under /private/tmp to keep>] [--no-video] [--chrome] [--port 9962]

On pretend post kits and a pretend drive it makes itself (kit_points_check.World: under /private/tmp, a scratch
STUDIO_HOME, STUDIO_DRIVES_FOR_TESTS; no window is shown, never the real ~/.studio or /Volumes).
`KIT_POINTS_SCRIPTS_FOR_TESTS` may name another copy of the plugin's scripts folder (how each guard is seen to fail).

  * the library lists the shoot's photos, finds each where it is, and counts its videos from its record; nothing is
    copied, nothing is written into the shoot beyond its own hidden folder;
  * a photo the library points at and the shoot points at too is there once, and stays once with the drive out; a
    file a post kit points at is never added to the library a second time, at its place or as the same bytes;
  * THE DRIVE PULLED: no number and no count changes; every photo and clip is listed, each saying which drive; a
    reel, a carousel and a single post stop BEFORE anything is written, with the drive's name and never a path;
    nothing is "not in your library anymore"; what is on the computer still works; small pictures are still served;
  * gone, saved again, in iCloud and a record that can't be read each say their own thing;
  * a single post's cover is the same with its drive out, and is not given up on;
  * plugged back in, everything is what it was;
  * a post kit that holds copies reads as it did;
  * with --chrome (hidden; alone, under /private/tmp/hf-chrome.lock and guard.py 3000): Your library and From your
    library on a single post's page with the drive pulled, and the same open pages once it is back.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with the Mac's own sips); anywhere else it says SKIP and exits 0.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from kit_points_check import SCRIPTS, SKIPS, World, case, group, no_path, other_bytes, raw, skip, tree  # noqa: E402
from vault_core_check import COUNT, FAILED  # noqa: E402

AWAY = "This one's on G PAPA. Plug it in to use it."


def pages(w, port, num, SP):
    """The two pages, in a hidden Chrome."""
    import subprocess
    import chrome_drive
    group("the pages, in a hidden Chrome")
    if not chrome_drive.find_chrome():
        return skip("the pages in a browser: no Chrome on this computer")
    before = {p["id"] for p in SP.load_posts(SP.standing_kit())["posts"]}   # v41 (sweep): the carousel made above already holds a photo
    single = SP.make_empty("photos")

    def mine():                                             # only the single post this page part made is looked at
        return [p for p in SP.load_posts(SP.standing_kit())["posts"] if p["id"] not in before]
    n = num["R_2.jpg"]
    tile = ".t.ph[data-n='%d']" % n
    srv = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(port)], env=w.env,
                           stdout=open(w.work / "server.txt", "w"), stderr=subprocess.STDOUT)
    try:
        f = w.studio / "posting-url.txt"
        chrome_drive.wait_until(lambda: f.exists() and f.read_text(encoding="utf-8").strip(), 30, every=0.1, what="the page server's address")
        base = "/".join(f.read_text(encoding="utf-8").strip().split("/")[:3])
        with chrome_drive.Chrome(work=str(w.work), size=(1100, 900)) as c:
            w.unplug()
            c.open(base + "/library")
            c.wait_for("!!document.querySelector('#grid .t')", 20)
            c.js("(document.querySelector(\"%s\") || document.getElementById('tPhotos')).click()" % tile) if not c.js("!!document.querySelector(\"%s\")" % tile) else None
            c.wait_for("!!document.querySelector(\"%s\")" % tile, 20)
            case("Your library, the drive pulled: the photo is there, dimmed, with the drive's name on it",
                 c.js("(function(){var t=document.querySelector(\"%s\");return t.classList.contains('vaway')&&t.querySelector('.atl').textContent})()" % tile) == "On G PAPA")
            c.js("document.querySelector(\"%s\").click()" % tile)
            c.wait_for("!document.getElementById('view').hidden", 10)
            got = c.js("[document.getElementById('vnote').textContent, document.getElementById('vmake').disabled]")
            case("opened: her line, and Make a single post can't be pressed", got == [AWAY, True], got)
            c.wait_for("document.querySelector('#vmedia img').naturalWidth > 0", 15)
            case("... with its picture still shown", True)
            w.replug()
            import time
            time.sleep(2.3)                                 # which drives are plugged in is remembered for two seconds
            c.js("closeView && closeView()") if c.js("typeof closeView") == "function" else c.js("document.getElementById('vx').click()")
            c.js("(function(){var t=document.querySelector(\"%s\"); if(!t){document.getElementById('tPhotos').click(); t=document.querySelector(\"%s\");} t.click()})()" % (tile, tile))
            c.wait_for("!document.getElementById('vmake').disabled && !document.getElementById('view').hidden", 15)
            case("plugged in and opened again on the same page: it can be used, with no reload", c.js("document.getElementById('vnote').textContent") != AWAY)
            w.unplug()
            time.sleep(2.3)
            c.open(base + single)
            c.wait_for("!!document.querySelector('.ltray details')", 30)
            c.js("[].forEach.call(document.querySelectorAll('.ltray details'), function(d){ d.open = true; })")
            c.wait_for("!!document.querySelector('.ltray .lt.laway')", 15)
            said = c.js("(function(){var b=document.querySelector('.ltray .lt.laway'); b.click(); return [b.querySelector('.lat').textContent, b.closest('.ltray').querySelector('.lsay').textContent, b.classList.contains('on')]})()")
            case("From your library on a single post: a press says the drive, and nothing is chosen", said == ["On G PAPA", AWAY, False], said)
            time.sleep(1.5)
            case("... nothing went into the post", len(mine()) == 1 and not any(p.get("photos") for p in mine()), mine())
            w.replug()
            time.sleep(2.3)
            c.js("document.querySelector('.ltray .lt.laway').click()")
            end = time.time() + 40
            while time.time() < end and not any(p.get("photos") for p in mine()):
                time.sleep(0.5)
            case("plugged back in, the same press on the same page puts it in the post", any(len(p.get("photos") or []) == 1 for p in mine()), mine())
    finally:
        srv.terminate()                                     # the server this test started, by its own handle
        srv.wait(10)
        chrome_drive.stop_all()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--chrome", action="store_true")
    ap.add_argument("--port", type=int, default=9962)
    a = ap.parse_args()
    if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
        print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
        return 0
    work = (Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kpl-", dir="/private/tmp"))).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = World(work)
    sys.path.insert(0, str(SCRIPTS))
    sys.path.insert(0, str(SCRIPTS.parent.parent / "assistant-make-a-reel" / "scripts"))

    w.fake("--photos", "12", "--name", "Old beach")
    copied = next(d for d in w.content.iterdir() if d.name.endswith("Old beach"))
    jpgs = sorted(p for p in (copied / "Photos").iterdir() if p.suffix == ".jpg" and "sideways" not in p.name)[:6]
    src = w.drive / "Exports" / "Rachel"
    for i, p in enumerate(jpgs[:4]):
        other_bytes(p, src / ("R_%d.jpg" % i), b"rachel %d" % i)
    here = w.work / "On the computer"
    other_bytes(jpgs[4], here / "local.jpg", b"local")
    lone = w.drive / "Loose"
    other_bytes(jpgs[5], lone / "lone.jpg", b"lone")

    import arrange
    import kit as K
    import kit_points as KP
    import library_page as L
    import single_posts as SP
    import vault as V
    import vault_page as VP
    import vault_points as P

    def new_kit(name, files, role="footage"):
        k = w.content / name
        (k / ".kit").mkdir(parents=True)
        K.save_rec(k, {"name": name, "date": "2026-12-15", "folder": k.name, "source": "box", "photos": [], "points": True, "made": "2026-12-15T10:00:00"})
        KP.point(k, [str(f) for f in files], role=role, run="t")
        KP.relist(k)
        KP.warm(k)
        return k

    vids = {}
    if a.no_video:
        skip("videos: not asked for")
    else:
        try:
            import reel_footage_check as RF
            vids = RF.make_clips(w.drive / "Video")
        except Exception as e:  # noqa: BLE001
            skip(f"videos: the tiny test clips could not be made here ({e.__class__.__name__}: {str(e)[:120]})")
    film = vids.get("clip.mov")
    if film is None:
        film = w.drive / "Video" / "clip.mov"
        film.parent.mkdir(parents=True, exist_ok=True)
        film.write_bytes(b"a pretend film" * 500)
    kit = new_kit("Rachel", sorted(src.iterdir()) + [here / "local.jpg", film])
    if vids:
        KP.warm(kit, background=True)
    talk = w.drive / "Video" / "talk only.mov"
    talk.write_bytes(b"talk" * 900)
    KP.point(kit, [str(talk)], role="talking", run="t2")
    pts = KP.load(kit)
    n_local = next(p["n"] for p in pts.values() if p["name"] == "local.jpg")
    (kit / ".kit" / "reel-page.json").write_text(json.dumps({"moments": [
        {"id": "m1-aaaaaa", "video": "Footage/clip.mov", "start": 0.2, "end": 1.4, "label": "The wave", "by": "you", "named": True},
        {"id": "m2-bbbbbb", "video": "Footage/never there.mov", "start": 0.2, "end": 1.4, "label": "Lost", "by": "you", "named": True}]}))
    originals = tree(w.drive)

    def fresh():
        w.forget()
        for m in (V._REC, V._POINTING, V._BY_N, KP._CACHE, P._ROOTS):
            m.clear()

    def rows(v):
        return V._rows(v / ".kit" / "sheet.json")

    group("the library lists the shoot, where its files are")
    v = Path(V.ensure()[0])
    V.relist(v, quick=True)
    mine = [x for x in rows(v) if x.get("kit") == "Rachel"]
    by_src = {x["src"]: x for x in mine}
    case("all five photos of the shoot are on the library's list", sorted(by_src) == [1, 2, 3, 4, 5], mine)
    case("each is found where it really is", all(V.row_file(v, by_src[p["n"]]) == Path(p["place"]) for p in pts.values() if p["what"] == "photo"))
    case("an older kit's photos are found in its own folder as before",
         all(V.row_file(v, x) == copied / "Photos" / Path(x["file"]).name for x in rows(v) if x.get("kit") == copied.name))
    n_clips = V.clip_count(v)
    case("its footage video counts (from its record), its talking-only video does not", n_clips == 1, n_clips)
    r = V.relist(v, quick=True)
    case("asked again, nothing changed", r["same"] is True and not V.changed(v)["changed"], r)
    other = dict(by_src[1], file=str(Path(by_src[1]["file"]).with_name("another.jpg")))
    case("a row whose number is another photo in that shoot now is not found, never shown as the wrong one", V.row_file(v, other) is None)
    cat = V.catalog(v)
    case("the page's list: nothing says it can't be used", not [x for x in cat["photos"] if x.get("at")] and not [x for x in cat["clips"] if x.get("at") and x["id"] == "m1-aaaaaa"], cat["clips"])
    lost = next(x for x in cat["clips"] if x["id"] == "m2-bbbbbb")
    case("a clip whose video the shoot doesn't hold says it isn't where it was", lost.get("at", {}).get("s") == "gone", lost)
    num = {p["name"]: by_src[p["n"]]["n"] for p in pts.values() if p["what"] == "photo"}
    ids = ["p%d" % num["R_0.jpg"], "p%d" % num["R_1.jpg"]]
    clip = "c:Rachel:m1-aaaaaa"
    items, left = L.resolve(ids + [clip])
    case("picked for a single post: the real files, the clip with its start and end",
         left == 0 and [Path(x["src"]).name for x in items] == ["R_0.jpg", "R_1.jpg", "clip.mov"] and items[2]["clip"]["start"] == 0.2, items)
    use = V.use(v, [num["R_0.jpg"], num["local.jpg"]])
    case("used in a reel: ready, and nothing is copied", use["ok"] and not use["copied"] and not (v / "Photos" / "R_0.jpg").exists(), use)

    group("one photo, once")
    res = P.point([str(p) for p in sorted(src.iterdir())], v)
    case("the very files a post kit points at: already in, nothing added", not P.load(v) and res["there"] >= 4, res)
    P.point([str(film)], v)
    case("... a video of that shoot's footage the same", not P.load(v), P.load(v))
    cp = w.work / "copies" / "R_2.jpg"
    cp.parent.mkdir()
    shutil.copy2(src / "R_2.jpg", cp)
    P.point([str(cp)], v)
    case("a copy of one somewhere else, the same bytes: already in", not P.load(v), P.load(v))
    P.point([str(lone / "lone.jpg")], v)
    V.relist(v, quick=True)
    n_lone = next(x["n"] for x in rows(v) if isinstance(x.get("pt"), str))
    new_kit("Later", [lone / "lone.jpg", src / "R_3.jpg"])
    V.relist(v, quick=True)
    got = [Path(x["file"]).name for x in rows(v) if x.get("kit") == "Later"]
    case("a photo the library pointed at first, then a new post kit points at it too: still once", got == ["R_3.jpg"], got)

    def facts():
        return {"rows": [(x["n"], x.get("kit"), x.get("src"), Path(x["file"]).name) for x in rows(v)], "clips": V.clip_count(v),
                "cards": VP.card_facts(), "ids": [p["id"] for p in L.data()["photos"]], "cids": [c["id"] for c in L.data()["clips"]]}
    before = facts()

    # single posts made while the drive is in
    group("a single post from the library")
    sp = Path(SP.standing_kit())
    linked = L.link_into(sp.name, [ids[0]], "Photos")
    case("link_into: the photo's file comes into the single posts' own folder", len(linked) == 1 and (sp / "Photos" / linked[0]["name"]).is_file(), linked)
    if vids:
        post = {"id": "s1", "kind": "broll"}
        d = sp / ".kit" / "reel-page.json"
        d.write_text(json.dumps({"moments": [{"id": "m9-cccccc", "video": "Footage/clip.mov", "start": 0.2, "end": 1.4, "label": "x", "by": "you"}]}))
        source = ("clip", v, "Footage/Rachel/clip.mov", 0.2, 1.4)
        cover = SP._video_cover_bytes(sp, post, source)
        case("a cover from a clip of that shoot is made", bool(cover) and cover[:2] == b"\xff\xd8")
        cold = dict(post, id="s2")

    V.relist(v, quick=True)
    sheet0, vj0 = raw(v / ".kit" / "sheet.json"), raw(v / ".kit" / "vault.json")

    group("THE DRIVE PULLED")
    w.unplug()
    fresh()
    V.relist(v, quick=True)
    now = facts()
    case("no number, no row, no count, no id changes", now == before, {k: (before[k], now[k]) for k in now if now[k] != before[k]})
    case("... and the library's own records are the very bytes they were", raw(v / ".kit" / "sheet.json") == sheet0 and raw(v / ".kit" / "vault.json") == vj0, [(json.loads(x).get("from"), json.loads(y).get("from")) for x, y in ((sheet0, raw(v / ".kit" / "sheet.json")), (vj0, raw(v / ".kit" / "vault.json"))) if x != y])
    case("... and made again in full (the list re-read from every shoot): still the same", (V.relist(v, quick=True), facts())[1] == before)
    d = L.data()
    ph = {p["n"]: p for p in d["photos"]}
    case("a photo on the drive says so, by the drive's name", ph[num["R_0.jpg"]].get("away") and ph[num["R_0.jpg"]]["at"]["w"] == AWAY and ph[num["R_0.jpg"]]["at"]["l"] == "On G PAPA", ph[num["R_0.jpg"]])
    case("the one on the computer does not", not ph[num["local.jpg"]].get("away"), ph[num["local.jpg"]])
    c1 = next(c for c in d["clips"] if c["id"] == clip)
    case("the clip says so too", c1.get("away") and c1["at"]["w"] == AWAY, c1)
    case("no path on the page", no_path(w, d), json.dumps(d)[:300])
    case("the small pictures are still served", all(arrange.copy_to_serve(v, K.load_rec(v), x, s) is not None for x in rows(v) if x.get("kit") == "Rachel" for s in (520, 1600)), [(x["src"], s) for x in rows(v) if x.get("kit") == "Rachel" for s in (520, 1600) if arrange.copy_to_serve(v, K.load_rec(v), x, s) is None])
    case("with_files never hands out a place that isn't the photo", all("not-usable" in str(x["file"]) for x in V.with_files(v, rows(v)) if x.get("kit") == "Rachel" and x["src"] != n_local))
    held = []
    items, left = L.resolve(ids + [clip, "p%d" % num["local.jpg"], "p99999"], held)
    case("picked: what is here comes, what is away is named as away, what was never there counts as gone",
         [x["id"] for x in items] == ["p%d" % num["local.jpg"]] and left == 4 and [x["id"] for x in held] == ids + [clip] and all(x["at"]["s"] == "away" for x in held), (items, held, left))

    quiet = {k: x for k, x in tree(w.content).items() if "previews" not in k and "photo-words" not in k}
    boxes = tree(w.studio / "box") if (w.studio / "box").is_dir() else {}
    logf = w.target / "The Assistant" / ".studio" / "box-adds.json"
    log0 = raw(logf)
    code, j = L.make("photos", ids)
    case("a single post of them: stopped before anything, both named in one line", code == 200 and not j["ok"] and j["words"] == "2 of these are on G PAPA. Plug it in to use them.", j)
    code, j2 = L.make("broll", [clip])
    case("... a clip the same", not j2["ok"] and j2["words"] == AWAY, j2)
    code, j3 = L.make("carousel", ["p%d" % num["local.jpg"], clip])
    case("... but a clip a carousel would leave out anyway stops nothing", j3["ok"], j3)
    if j3.get("tray"):
        import new_kit_box as B
        import time
        end = time.time() + 60
        while time.time() < end and B.job(j3["tray"]).get("state") == "working":
            time.sleep(0.3)
        quiet = {k: x for k, x in tree(w.content).items() if "previews" not in k and "photo-words" not in k}
        boxes = tree(w.studio / "box") if (w.studio / "box").is_dir() else {}
        log0 = raw(logf)
    try:
        L.link_into(sp.name, [ids[1], "p%d" % num["local.jpg"]], "Photos")
        said = ""
    except Exception as e:  # noqa: BLE001
        said = str(e)
    case("link_into stops with the drive's name, and not even the one on the computer is put in", said == AWAY, said)
    import talking_rec as TR
    for what, asked in (("all of them away", ids), ("some of them away", ["p%d" % num["local.jpg"]] + ids)):
        was = raw(sp / ".kit" / "sheet.json")
        try:
            TR.library_into_post(sp, asked)
            said = ""
        except TR.Stop as e:
            said = str(e)
        case(f"library photos into a talking post, {what}: the drive is named, never 'not in your library', none dropped in silence, nothing comes in",
             said == "2 of these are on G PAPA. Plug it in to use them." and raw(sp / ".kit" / "sheet.json") == was, said)
    u = V.use(v, [num["local.jpg"], num["R_0.jpg"], n_lone])
    case("a reel with one of them: stopped, the drive named", not u["ok"] and "G PAPA" in u["words"] and not u["copied"] and any(x["n"] == num["R_0.jpg"] for x in u["stuck"]), u)
    case("... one with only what is on the computer goes ahead", V.use(v, [num["local.jpg"]])["ok"])
    code, j = P.ask_from_page(v, {"n": num["R_0.jpg"]})
    case("a press on a dimmed one asks again and says the drive", code == 200 and not j["ok"] and j["words"] == AWAY, j)
    k_ = V.keep(v, number=num["R_0.jpg"])
    case("Keep a copy on a shoot's photo says whose it is, and copies nothing", not k_.get("ok") and "Rachel" in k_["words"], k_)
    now_tree = {k: x for k, x in tree(w.content).items() if "previews" not in k and "photo-words" not in k}
    case("after all of that: nothing in Your Content was written, no box was started, nothing is in the box's log",
         now_tree == quiet and (tree(w.studio / "box") if (w.studio / "box").is_dir() else {}) == boxes and raw(logf) == log0,
         [k for k in set(now_tree) | set(quiet) if now_tree.get(k) != quiet.get(k)])
    P.point([str(here / "local.jpg")], v)
    case("a file a post kit points at is still not added twice with another drive out", all(p["name"] != "local.jpg" for p in P.load(v).values()))
    code, out = w.cmd("library_page.py", "find", "--photos", "R_0")
    code, out = w.cmd("vault.py", "find", "wave", "--clips")
    case("the chat's find says a clip can't be used right now, and why", AWAY in out and str(w.work) not in out, out[-400:])
    got = VP.clip_for_page(v, "Rachel:m1-aaaaaa")
    case("a tap on the clip: played from its small copy when there is one, else the drive's name", (got["ok"] and got.get("play")) if vids else got.get("words") == AWAY, got)
    if vids:
        case("the clip's cover is still the one that was made, the same picture", SP._video_cover_bytes(sp, post, source) == cover)
        sigs = SP._clip_sig(v, source[2])
        cold_pic = SP._video_cover_bytes(sp, cold, source)
        case("... a cover never made before is made from the small copy that shoot keeps", bool(cold_pic), SP._COVER_TRIED)
        shutil.rmtree(kit / ".kit" / "footage", ignore_errors=True)
        got = VP.clip_for_page(v, "Rachel:m1-aaaaaa")
        case("... with no small copy, a tap on the clip says the drive, never only that it can't be played", not got["ok"] and got.get("words") == AWAY, got)
        bare = SP._video_cover_bytes(sp, dict(post, id="s3"), source)
        case("... and a cover waits, and is not marked as tried", bare is None and not [k for k in SP._COVER_TRIED if k[0] == "s3"], SP._COVER_TRIED)

    group("plugged back in")
    w.replug()
    fresh()
    V.relist(v, quick=True)
    case("every row, number, count and id is what it was", facts() == before)
    case("nothing says it can't be used", not [p for p in L.data()["photos"] if p.get("away")])
    items, left = L.resolve(ids + [clip])
    case("the same picks go through now", left == 0 and len(items) == 3, (items, left))
    case("link_into puts the second photo in now", len(L.link_into(sp.name, [ids[1]], "Photos")) == 1)
    if vids:
        case("the cover that waited is made now", bool(SP._video_cover_bytes(sp, dict(post, id="s3"), source)))
        case("... and the first one is the same picture still", SP._video_cover_bytes(sp, post, source) == cover and SP._clip_sig(v, source[2]) == sigs)
    moved = {k: x for k, x in tree(w.drive).items()}
    case("their own files are byte for byte what they were", moved == originals, [k for k in set(moved) | set(originals) if moved.get(k) != originals.get(k)])

    group("gone, saved again, in iCloud, a record that can't be read")
    f0 = src / "R_0.jpg"
    keep0, st0 = f0.read_bytes(), f0.stat()
    f0.write_bytes(jpgs[0].read_bytes() + b"\nsaved again with more in it")
    fresh()
    at = V.member_at(v, by_src[next(p["n"] for p in pts.values() if p["name"] == "R_0.jpg")])
    case("saved again: it says so, and is never used as it is", at and at["s"] == "changed" and "saved again" in at["w"] and not V.use(v, [num["R_0.jpg"]])["ok"], at)
    f0.write_bytes(keep0)
    os.utime(f0, (st0.st_atime, st0.st_mtime))
    f1 = src / "R_1.jpg"
    f1.rename(w.work / "R_1.jpg")
    fresh()
    at = V.member_at(v, by_src[next(p["n"] for p in pts.values() if p["name"] == "R_1.jpg")])
    case("moved away: it says what to press", at and at["s"] == "gone" and "Find my photos" in at["w"], at)
    (w.work / "R_1.jpg").rename(f1)
    w.cloud([f1])
    fresh()
    at = V.member_at(v, by_src[next(p["n"] for p in pts.values() if p["name"] == "R_1.jpg")])
    case("only in iCloud: it says iCloud, and is not read", at and at["s"] == "cloud" and "iCloud" in at["w"] and at["l"] == "In iCloud", at)
    w.cloud([])
    fresh()
    pf = kit / ".kit" / "kit-points.json"
    os.chmod(pf, 0)
    fresh()
    try:
        V.relist(v, quick=True)
        ats = [p.get("at") for p in V.catalog(v)["photos"] if p["kit"] == "Rachel"]
        case("the shoot's record can't be read: no row goes, and none is called gone", [x["n"] for x in rows(v)] == [r_[0] for r_ in before["rows"]] and ats and all(x and x["s"] == "unreadable" for x in ats), ats[:1])
    finally:
        os.chmod(pf, 0o644)
    fresh()
    V.relist(v, quick=True)
    case("... readable again: as it was", facts() == before)

    group("a post kit that holds copies")
    case("no 'at' for its photos, its Photos folder is its folder, and it doesn't point",
         not V.points_at(copied) and V._member_photos(copied) == copied / "Photos" and all(V.member_at(v, x) is None for x in rows(v) if x.get("kit") == copied.name))
    sig = V._signature(v)["kits"]
    case("what the library watches of it is the two numbers it always was; the one that points has two more", len(sig[copied.name]) == 2 and len(sig["Rachel"]) == 4, sig)

    if a.chrome:
        pages(w, a.port, num, SP)

    print(f"\n{COUNT[0]} checks, {len(FAILED)} failed" + (f", {len(SKIPS)} skipped" if SKIPS else ""))
    if not a.work and not FAILED:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
