#!/usr/bin/env python3
"""A post kit that POINTS at its photos, on the home page, the post kits page, the posting queue, the recap and the
Canva step: with its drive in, pulled, and back.   # ours (kit points)

    python3 tests/guard.py 800 python3 tests/kit_points_home_queue_check.py [--port 10260] [--work <a folder under /private/tmp to keep>]

On pretend post kits and a pretend drive it makes itself (kit_points_check.World; a scratch STUDIO_HOME, no window,
no Chrome, a pretend curl that only notes it was run: nothing is ever sent). `KIT_POINTS_SCRIPTS_FOR_TESTS` may name
another copy of the plugin's scripts folder (how each guard is seen to fail: a copy with the guard taken out).

  * the counts (the post kits page, the home page, the recap) are the kit's own, the same with the drive pulled;
  * every picture (a card's, a grid tile, the hello's, the tiles', a post's panel) comes from the kit's small copies,
    the same with the drive pulled, and two photos of one name are never taken for each other;
  * a photo they picked for their grid is kept, and a new one can be picked, with the drive pulled, even for a photo
    with no small copy yet;
  * adding the kit to the queue again with the drive pulled changes no tile and no pick;
  * the Canva step, the one that needs the full-size photo, stops with the drive's name and sends nothing;
  * nothing is written in the kit or beside the photos by any of it, and no page is ever given a path;
  * an older kit (its own copies) answers as it always did.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac (the
pretend photos are drawn with the Mac's own sips); anywhere else it says SKIP and exits 0.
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
import threading
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from kit_points_check import SCRIPTS, World, no_path, other_bytes, raw, settled, sha, tree  # noqa: E402
from vault_core_check import COUNT, FAILED, case, group  # noqa: E402

AWAY = "1 of your photos for Rachel Family is on G PAPA. Plug it in to keep going."


class Server:
    def __init__(self, env, port):
        self.env, self.want, self.port, self.proc = env, port, None, None

    def start(self):
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(self.want)],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=self.env)
        line = self.proc.stdout.readline()
        m = re.search(r"127\.0\.0\.1:(\d+)/", line)
        if not m:
            raise RuntimeError("the page server did not start (%r)" % line)
        self.port = int(m.group(1))
        threading.Thread(target=lambda: [None for _ in self.proc.stdout], daemon=True).start()
        for _ in range(60):
            try:
                if self.ask("/post-kits-data")[0] == 200:
                    return
            except OSError:
                pass
            time.sleep(0.25)
        raise RuntimeError("the page server did not answer")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()                       # this test's own server, by its own process
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def ask(self, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": "127.0.0.1:%d" % self.port}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        c.request("GET" if body is None else "POST", path, body=data, headers=h)
        r = c.getresponse()
        got = r.read()
        c.close()
        try:
            return r.status, json.loads(got.decode("utf-8")), got
        except ValueError:
            return r.status, None, got


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--port", type=int, default=10260)
    a = ap.parse_args()
    if 8790 <= a.port <= 8799:
        print("STOP: that port is one a person's own page server uses")
        return 2
    if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
        print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
        return 0
    work = (Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kph-", dir="/private/tmp"))).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = World(work)
    sys.path.insert(0, str(SCRIPTS))

    w.fake("--photos", "12", "--name", "Old beach")
    copied = next(d for d in w.content.iterdir() if d.name.endswith("Old beach"))
    src = w.drive / "Exports" / "Rachel"
    (src / "extra").mkdir(parents=True)
    jpgs = sorted(p for p in (copied / "Photos").iterdir() if p.suffix == ".jpg" and "sideways" not in p.name)[:6]
    for p in jpgs:
        shutil.copy2(p, src / p.name)
    shutil.copy2(jpgs[5], src / "extra" / jpgs[0].name)         # two photos of one name, not the same picture
    old0 = settled(copied)

    import arrange
    import home
    import home_base
    import home_photos
    import kit as K
    import kit_points as KP
    import post_kits
    import posting_queue as pq
    import wrapped

    kit = w.content / "Rachel Family_12-15-26"
    (kit / ".kit").mkdir(parents=True)
    K.save_rec(kit, {"name": "Rachel Family", "date": "2026-12-15", "folder": kit.name, "source": "box", "photos": [], "points": True, "made": "2026-12-15T10:00:00"})
    KP.point(kit, [str(p) for p in sorted(src.rglob("*.jpg"))], run="t1")
    KP.relist(kit)
    KP.warm(kit)
    src0 = tree(src)
    rows = arrange.sheet_rows(kit)
    twins = [r["n"] for r in rows if Path(r["file"]).name == jpgs[0].name]
    order = [twins[1]] + [r["n"] for r in rows if r["n"] not in twins][:3]
    code, out = w.cmd("kit.py", "picks", str(kit), "--reel", ",".join(map(str, order)))
    case("the pretend kit: 7 photos, two of one name, a reel that starts with the second of them",
         len(rows) == 7 and len(twins) == 2 and code == 0, out[-200:])

    card = lambda ks, k: next((x for x in ks if x["folder"] == k.name), {})  # noqa: E731
    thumbs = w.studio / "posting-thumbs"
    clear = lambda: shutil.rmtree(w.studio / "home-thumbs", ignore_errors=True)  # noqa: E731  (the test's own scratch Assistant)

    def look():
        """What every page shows of the two kits right now, drawn afresh."""
        clear()
        f = home.facts()
        return {
            "make posts": [card(home_base.kits(), k).get("photos") for k in (kit, copied)],
            "post kits": [card(post_kits.kits(), k).get("photos") for k in (kit, copied)],
            "card pictures": [len(card(post_kits.kits(), k).get("pics") or []) for k in (kit, copied)],
            "recap count": [card(wrapped._kits(), k).get("photos") for k in (kit, copied)],
            "favorites": card(wrapped._kits(), kit).get("favs"),
            "covers": [sha(p) if p else None for p in (post_kits.kit_cover(kit.name, i) for i in (1, 2, 3))],
            "small covers": [sha(p) if p else None for p in (home_base.kit_thumb(kit.name, i) for i in (1, 2, 3))],
            "home tiles": f["tiles"], "home hello": f["hello_photos"], "home kits": f["kits"], "newest": f["newest"],
        }

    group("the drive in")
    at_first = look()
    case("every count is the kit's own: 7 photos on the post kits page, the Make posts list and the recap; the older kit's is its Photos folder's",
         all(at_first[k] == [7, len(K.photo_list(copied))] for k in ("make posts", "post kits", "recap count")), at_first)
    case("its card has three pictures, and the home page shows its photos",
         at_first["card pictures"][0] == 3 and None not in at_first["covers"] + at_first["small covers"]
         and any(t and t["kit"] == kit.name for t in at_first["home tiles"]), at_first)
    case("nothing of it names a path", no_path(w, at_first))

    with pq.queue_lock():
        p = pq.load()
        pq.add_for_kit(p, kit)
        pq.add_for_kit(p, copied)
        pq.save(p)
    reel = pq.kit_piece(p, kit, "reel")
    rid, oid = reel["id"], pq.kit_piece(p, copied, "reel")["id"]
    rec = K.load_rec(kit)
    by_n = {r["n"]: r for r in rows}

    def same_as(tile, n):
        """Was this tile drawn from photo n (its 1600 copy)?"""
        t = work / "again.jpg"
        K.fit(arrange.earlier_copy(kit, by_n[n], 1600), t, (360, 450))
        return (pq.HOME / tile).is_file() and sha(pq.HOME / tile) == sha(t)

    case("the reel's tile is the reel's first photo (the SECOND of two photos of one name)",
         bool(reel.get("thumb")) and same_as(reel["thumb"], twins[1]) and not same_as(reel["thumb"], twins[0]), reel)
    ready = lambda pid: w.cmd("posting_queue.py", "ready", pid)  # noqa: E731
    case("both reels can be put in line", ready(rid)[0] == 0 and ready(oid)[0] == 0)

    srv = Server(w.env, a.port)
    srv.start()
    try:
        panel = lambda pid: srv.ask("/posting/panel?id=" + quote(pid, safe=""))[1]  # noqa: E731
        pick = lambda pid, rel: srv.ask("/posting", {"action": "cover", "id": pid, "rel": rel})  # noqa: E731
        piece = lambda pid: next(x for x in pq.load()["pieces"] if x["id"] == pid)  # noqa: E731
        pan = panel(rid)
        rels = [c["rel"] for c in pan["choices"]]
        case("a post's panel: all 7 photos, the reel's own first in its order, each named by its NUMBER, so two of one name are two",
             len(rels) == 7 and len(set(rels)) == 7 and rels[:4] == ["Photos/#%d" % n for n in order] and no_path(w, pan), pan)
        case("a photo is never picked by a file name there (two can share it), nor by a number that isn't on the list",
             pq.cover_file(kit, "reel", "Photos/" + jpgs[0].name) is None and pq.cover_file(kit, "reel", "Photos/#99") is None
             and pq.cover_stands(kit, "reel", "Photos/#99", rec) is False and pq.cover_stands(kit, "reel", "Photos/" + jpgs[0].name, rec) is False)
        code, _, _ = pick(rid, "Photos/#%d" % twins[0])
        case("picking the FIRST of the two: the tile is that very photo", code == 200 and piece(rid)["cover"] == "Photos/#%d" % twins[0]
             and same_as(piece(rid)["thumb"], twins[0]) and not same_as(piece(rid)["thumb"], twins[1]), (code, piece(rid)))
        case("the home page's photos know it as a choice of theirs, by its number", home_photos.chosen(kit)[:1] == [twins[0]], home_photos.chosen(kit))
        in_pan = panel(rid)
        in_look = look()

        group("THE DRIVE PULLED: every page as it was, every pick kept")
        kit0 = settled(kit)
        w.unplug()
        time.sleep(2.5)                                 # (which drives are plugged in is remembered for a moment by the page server)
        now_look = look()
        diff = [k for k in in_look if in_look[k] != now_look[k]]
        case("the counts, the cards' pictures, the hello, the four tiles and the recap are exactly what they were", diff == [], {k: (in_look[k], now_look[k]) for k in diff})
        case("the post's panel is exactly what it was (the same photos, the same one in use)", panel(rid) == in_pan, panel(rid))
        was = dict(piece(rid))
        with pq.queue_lock():
            p = pq.load()
            pq.add_for_kit(p, kit)
            pq.save(p)
        now = piece(rid)
        case("the kit added to the queue again: the pick and its tile are kept", now.get("cover") == was["cover"] and now["thumb"] == was["thumb"], now)
        fresh = {"pieces": [], "interval": None, "reminded": {}}
        shutil.move(str(thumbs), str(work / "thumbs-aside"))
        pq.add_for_kit(fresh, kit)
        t = pq.kit_piece(fresh, kit, "reel").get("thumb")
        c = pq.kit_piece(fresh, kit, "carousel").get("thumb")
        case("added for the first time with the drive pulled: the reel's tile is still the reel's first photo, and the carousel's is a photo of the kit",
             bool(t) and same_as(t, twins[1]) and bool(c) and (pq.HOME / c).is_file(), (t, c))
        shutil.rmtree(thumbs)
        shutil.move(str(work / "thumbs-aside"), str(thumbs))
        code, _, _ = pick(rid, "Photos/#%d" % order[2])
        case("another photo can be picked for the grid with the drive pulled: only a small copy is needed",
             code == 200 and piece(rid)["cover"] == "Photos/#%d" % order[2] and same_as(piece(rid)["thumb"], order[2]), (code, piece(rid)))

        # a photo with no small copy at all (one that was only in iCloud when it was added, say), its drive out
        aside = work / "copies-aside"
        aside.mkdir()
        prev = kit / ".kit" / "previews"
        gone_n, was_tile = order[2], piece(rid)["thumb"]
        for f in [f for f in prev.iterdir() if f.name.startswith("%04d-" % gone_n)]:
            shutil.move(str(f), str(aside / f.name))
        with pq.queue_lock():
            p = pq.load()
            pq.add_for_kit(p, kit)
            pq.save(p)
        case("a picked photo with no small copy and its drive out is never called gone: the pick and its tile stay",
             len(list(aside.iterdir())) == 2 and pq.cover_file(kit, "reel", "Photos/#%d" % gone_n) is None
             and piece(rid).get("cover") == "Photos/#%d" % gone_n and piece(rid)["thumb"] == was_tile, piece(rid))
        before = raw(pq.PFILE)
        code, ans, _ = pick(rid, "Photos/#%d" % gone_n)
        case("... picking it now is refused, with no path, and the queue isn't touched", code != 200 and raw(pq.PFILE) == before and no_path(w, ans), (code, ans))
        day = {"shoots": [{"name": kit.name, "favs": [gone_n]}], "top": kit.name}
        starts = []
        real, arrange.start_previews = arrange.start_previews, lambda k: starts.append(k)
        try:
            ok = wrapped._photos_ready(day)
        finally:
            arrange.start_previews = real
        case("the recap never waits for a small copy that can't be made while the drive is out", ok is True and starts == [], (ok, starts))
        for f in list(aside.iterdir()):
            shutil.move(str(f), str(prev / f.name))

        sheet, hid = kit / ".kit" / "sheet.json", work / "sheet.aside"
        shutil.copy2(sheet, hid)
        t0 = sheet.stat()
        sheet.write_text("{ damaged")
        case("the numbered list can't be read for a moment: the pick still stands, and the count is still 7",
             pq.cover_stands(kit, "reel", "Photos/#%d" % gone_n, rec) and card(home_base.kits(), kit).get("photos") == 7)
        shutil.copy2(hid, sheet)
        os.utime(sheet, ns=(t0.st_atime_ns, t0.st_mtime_ns))

        pages = {}
        for path in ("/home", "/make-posts", "/post-kits-data", "/home-data", "/wrapped.html", "/wrapped-data?y=2026", "/calendar?view=grid"):
            code, _, got = srv.ask(path)
            pages[path] = (code, str(w.work).encode() in got or b"/private/" in got)
        case("every page opens with the drive pulled, and none is given a path", all(v == (200, False) for v in pages.values()), pages)
        clear()
        got = [srv.ask("/kit-cover?kit=%s&i=%d" % (quote(kit.name), i))[0] for i in (1, 2, 3)] + [srv.ask("/kit-thumb?kit=%s&i=%d" % (quote(kit.name), i))[0] for i in (1, 2, 3)]
        case("... and the server hands out every card picture", got == [200] * 6, got)

        # Canva: the one step here that needs the full-size photo. The pretend curl notes that it was run
        bin_ = work / "bin"
        bin_.mkdir()
        note = work / "curl-ran"
        (bin_ / "curl").write_text("#!/bin/sh\necho ran >> '%s'\ncat > '%s'\nprintf '{\"mediaId\": \"M1\"}\\n200'\n" % (note, work / "sent"))
        (bin_ / "curl").chmod(0o755)
        env = {"PATH": "%s:/usr/bin:/bin" % bin_}
        canva = lambda *args: w.cmd("canva_kit.py", "upload", *args, "--url", "http://127.0.0.1:1/none", env=env)  # noqa: E731
        code, out = canva(str(kit), "--photo", str(order[1]))
        case("Canva: the photo is on a drive that is out: it stops with the drive's name, no path, and nothing is sent",
             code == 2 and AWAY in out and "Nothing was sent" in out
             and not note.exists() and no_path(w, out), out)
        one_name = Path(by_n[order[1]]["file"]).name
        code, out = canva(str(kit / "Photos" / one_name))
        case("... asked for by the Photos folder such a kit doesn't have: the same plain stop", code == 2 and "G PAPA" in out and not note.exists() and no_path(w, out), out)
        kit1 = tree(kit)
        diff = sorted(k for k in set(kit0) | set(kit1) if kit0.get(k) != kit1.get(k))
        case("nothing was written in the post kit by any of it", diff == [], diff[:8])

        group("the drive back")
        w.replug()
        time.sleep(2.5)
        back = look()
        diff = [k for k in in_look if k not in ("home tiles", "home hello", "newest") and in_look[k] != back[k]]
        case("everything is as it was", diff == [] and len(panel(rid)["choices"]) == 7, diff)
        code, out = canva(str(kit), "--photo", str(twins[1]))
        case("Canva: the very file photo n points at is sent (the second of the two of one name)",
             code == 0 and note.exists() and sha(work / "sent") == sha(KP.file_of(kit, n=twins[1])["path"])
             and sha(work / "sent") != sha(KP.file_of(kit, n=twins[0])["path"]), out)
        note.unlink()
        code, out = canva(str(kit / "Photos" / jpgs[0].name))
        case("... by a name two photos share: it asks which, by number, and sends nothing", code == 2 and "--photo" in out and str(twins[0]) in out and not note.exists(), out)
        code, out = canva(str(kit / "Photos" / one_name))
        case("... by a name only one has: that photo is sent", code == 0 and sha(work / "sent") == sha(KP.file_of(kit, n=order[1])["path"]), out)
        note.unlink()
        code, out = canva(str(kit), "--photo", "99")
        case("... a number that isn't in the kit: said, nothing sent", code == 2 and "99" in out and not note.exists() and no_path(w, out), out)

        group("a photo saved again, and a photo that is gone")
        f = KP.file_of(kit, n=order[2])["path"]
        bytes0, st0 = raw(f), f.stat()
        other_bytes(f, f, b"edited")
        w.forget()
        was = dict(piece(rid))
        with pq.queue_lock():
            p = pq.load()
            pq.add_for_kit(p, kit)
            pq.save(p)
        code, out = canva(str(kit), "--photo", str(order[2]))
        case("saved again: the pick, its tile and the counts stay; Canva stops and says it was saved again",
             piece(rid).get("cover") == was["cover"] and piece(rid)["thumb"] == was["thumb"] and card(home_base.kits(), kit)["photos"] == 7
             and code == 2 and "saved again" in out and not note.exists(), out)
        f.write_bytes(bytes0)
        os.utime(f, ns=(st0.st_atime_ns, st0.st_mtime_ns))
        f.rename(f.with_name("moved away.jpg"))
        w.forget()
        code, out = canva(str(kit), "--photo", str(order[2]))
        case("moved away: the pick stays, and Canva's line says Find my photos", pq.cover_stands(kit, "reel", was["cover"], rec)
             and code == 2 and "Find my photos" in out and not note.exists(), out)
        f.with_name("moved away.jpg").rename(f)
        w.forget()
        case("the photos on the drive are byte for byte what they were, and nothing is beside them", tree(src) == src0)

        group("an older kit, as it always was")
        orel = [c["rel"] for c in panel(oid)["choices"]]
        names = {Path(r["file"]).name for r in arrange.sheet_rows(copied)}
        case("its panel names each photo by its file name", len(orel) > 0 and all(r.startswith("Photos/") and r[7:] in names for r in orel), [r for r in orel if r[7:] not in names])
        code, _, _ = pick(oid, orel[2])
        case("a pick is kept by that name, its tile drawn from the photo itself",
             code == 200 and piece(oid)["cover"] == orel[2] and pq.cover_file(copied, "reel", orel[2]) == copied / "Photos" / orel[2][7:])
        case("a pick whose photo is not there any more does not stand, as ever", pq.cover_stands(copied, "reel", "Photos/gone.jpg") is False
             and pq.cover_stands(copied, "reel", "Photos/#1") is False)
        code, out = canva(str(copied / "Photos" / orel[0][7:]))
        case("Canva takes a file by its place, as ever", code == 0 and sha(work / "sent") == sha(copied / "Photos" / orel[0][7:]), out)
        code, out = canva(str(copied / "Photos" / "not there.jpg"))
        case("... and a place with no file is the line it always was", code == 2 and "isn't a file I can see" in out, out)
    finally:
        srv.stop()
    now_old = settled(copied)
    diff = sorted(k for k in set(old0) | set(now_old) if old0.get(k) != now_old.get(k))
    case("the older kit's folder is byte for byte what it was", diff == [], diff[:8])

    print(f"\n{COUNT[0] - len(FAILED)} of {COUNT[0]} passed." + (f" FAILED: {len(FAILED)}" if FAILED else ""))
    if not a.work and not FAILED:
        shutil.rmtree(work, ignore_errors=True)         # the test's own scratch folder
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
