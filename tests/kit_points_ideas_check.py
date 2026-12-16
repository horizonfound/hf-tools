#!/usr/bin/env python3
"""A post kit that points at its photos and videos (kit_points.py), and the ideas: the ideas pages, the drafts, the
closer look, the photo words and the shoot's notes, the ideas for a single post.   # ours (kit points)

    python3 tests/guard.py 800 python3 tests/kit_points_ideas_check.py [--work <a folder under /private/tmp to keep>]

On a pretend post kit whose originals are on a pretend drive ("G PAPA"), with the drive in, pulled and back (the world
of kit_points_check.py; under /private/tmp; a scratch STUDIO_HOME; no window, no Chrome; a small page server of this
test's own on a free port). `KIT_POINTS_SCRIPTS_FOR_TESTS` may name another copy of the plugin's scripts folder (how
each guard is seen to fail).

  * the drive pulled: the ideas page counts the same photos and clips, an idea is saved, its card shows its design (drawn
    from the kit's own small copies, with every photo in it), its draft is made, its clips play from the kit's small
    copy; the chat's look says where the videos are, by the drive's name;
  * a photo with no small copy and its drive out: no card is kept, no sheet, no proof and no "none found" is given;
  * a video added after a draft was made is a new clip by the day it was ADDED, not by its file's date;
  * a record that can't be read: never "this shoot has no clips"; a draft with clips stops before a reel is started;
  * tags, descriptions and notes: the same counts with the drive out; a file whose time alone moved is not "exported
    again"; a drive pulled while the photos are being read leaves nothing marked unreadable;
  * ideas for a single post: saved with the drive out; Make this stops first, in the drive's words, and writes nothing;
  * an older kit (copies): the same answers as before.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with the Mac's own sips); anywhere else it says SKIP and exits 0.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit_points_check as core  # noqa: E402
from kit_points_check import SCRIPTS, World, no_path, raw  # noqa: E402
from vault_core_check import COUNT, FAILED, case, group, tree  # noqa: E402

WHY = "Four soft frames in a row with the light behind them, and it ends on the widest one."


def js(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def put(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj), encoding="utf-8")
    return Path(p)


class Pages:
    """ideas.py's own routes behind a small server in this process."""

    def __init__(self, ideas):
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                u = urlsplit(self.path)
                ideas.handle_get(self, u.path, u.query)

            def log_message(self, *a):
                pass
        self.s = HTTPServer(("127.0.0.1", 0), H)
        self.port = self.s.server_address[1]
        threading.Thread(target=self.s.serve_forever, daemon=True).start()

    def get(self, path):
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}{path}", timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()


def card_of(ideas, kit, idea_id, most=60):
    """The idea as the page's state gives it, once its card has had time to be drawn."""
    end = time.time() + most
    while True:
        x = next(y for y in ideas.kit_state(kit)["ideas"] if y["id"] == idea_id)
        if x.get("dcard") or time.time() > end:
            return x
        time.sleep(.2)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    a = ap.parse_args()
    if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
        print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
        return 0
    work = (Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kpi-", dir="/private/tmp"))).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = World(work)
    w.env["PHOTO_WORDS_PRETEND"] = os.environ["PHOTO_WORDS_PRETEND"] = "none"      # no tags until this test asks for them
    sys.path.insert(0, str(SCRIPTS))
    w.fake("--photos", "20", "--name", "Old beach")
    copied = next(d for d in w.content.iterdir() if d.name.endswith("Old beach"))
    src = w.drive / "Exports" / "Rachel"
    src.mkdir(parents=True)
    for p in sorted(p for p in (copied / "Photos").iterdir() if p.suffix == ".jpg" and "sideways" not in p.name)[:12]:
        shutil.copy2(p, src / p.name)
    films = w.drive / "Video"
    films.mkdir()
    for n in ("behind.mov", "laughing.mp4"):
        (films / n).write_bytes(b"a pretend film " + n.encode())
        os.utime(films / n, (1700000000, 1700000000))                             # filmed long ago

    import arrange
    import ideas
    import kit as K
    import kit_points as KP
    import photo_words as PW
    import look_closer as LC

    kit = w.content / "Rachel Family_12-15-26"
    (kit / ".kit").mkdir(parents=True)
    K.save_rec(kit, {"name": "Rachel Family", "date": "2026-12-15", "folder": kit.name, "source": "box", "photos": [], "points": True, "made": "2026-12-15T10:00:00"})
    KP.point(kit, sorted(src.iterdir()), run="t1")
    KP.point(kit, [films / "behind.mov"], run="t1")
    KP.relist(kit)
    KP.warm(kit, ids=[i for i, p in KP.load(kit).items() if p["what"] == "photo"])
    rows = ideas.kit_rows(kit)
    vkey = KP.video_by_vname(kit, "behind.mov")["key"]
    put(kit / ".kit" / "footage" / "facts.json", {vkey: {"length": 9.0, "w": 1080, "h": 1920, "plays_as_is": True}})
    originals = tree(w.drive)
    pages = Pages(ideas)
    kq = quote(kit.name)

    def idea(title, kind, photos, **more):
        return dict({"kind": kind, "title": title, "why": WHY, "feel": "Soft and slow", "photos": photos}, **more)

    def save(*xs):
        return w.cmd("ideas.py", "save", str(kit), "--file", str(put(work / "ideas.json", {"ideas": list(xs)})))

    def saved(title):
        return next(x for x in js(kit / ".kit" / ideas.RECORD)["ideas"] if x["title"].endswith(title))

    import design as D
    four = next(t for t in ideas._layouts_of("carousel")[0] if t["id"] == "cs-4")
    need = len(ideas._frames(four))
    des = [{"layout": "full", "photos": [1]}, {"layout": "cs-4", "photos": list(range(2, 2 + need))}]
    ph = [1] + list(range(2, 2 + need))
    assert D

    group("the drive in")
    home = pages.get(f"{ideas.IDEAS_PAGE}?kit={kq}")
    case("the ideas page opens, with its 12 photos and 1 clip", home[0] == 200 and b"12 photos and 1 clip" in home[1] and len(rows) == 12)
    code, out = save(idea("The walk to the water", "Carousel", ph, design=des))
    case("a carousel idea saves", code == 0, out[-300:])
    first = saved("The walk to the water")
    full = card_of(ideas, kit, first["id"])
    n_slides = ideas.design_state("carousel", des, rows)["slides"]
    case("... its card shows its design, a picture a slide", full.get("dcard") and full["dcard"]["slides"] == n_slides, full.get("dcard"))
    code, look_in = w.cmd("ideas.py", "look", str(kit))
    case("the chat's look: the clip is listed and nothing is said of a drive", code == 0 and "CLIPS: 1: behind.mov" in look_in and "RIGHT NOW" not in look_in, look_in[-500:])

    group("THE DRIVE PULLED: the ideas pages and the saves go on")
    w.unplug()
    home2 = pages.get(f"{ideas.IDEAS_PAGE}?kit={kq}")
    case("the page still says 12 photos and 1 clip", home2[0] == 200 and b"12 photos and 1 clip" in home2[1])
    st = ideas.kit_state(kit)
    case("its state: 12 photos, the idea there, no path anywhere", st["photo_count"] == 12 and len(st["ideas"]) == 1 and not st["unreadable"] and no_path(w, st))
    code, out = save(idea("Only the hands", "Stories", [7, 8, 9, 10], cover=9, design=[{"layout": "full", "photos": [n]} for n in (7, 8, 9, 10)]),
                     idea("Behind it all", "Behind the scenes reel", [11, 12, 1], clips=[{"video": "behind.mov", "start": 1, "end": 9.3}]))
    case("ideas are saved with the drive out, one of them with the shoot's clip", code == 0, out[-400:])
    bts = saved("Behind it all")
    case("... the clip held to its video's own length, from the facts the kit keeps (9.3 is a hair over 9)", bts["clips"][0]["end"] == 9.0, bts["clips"])
    code, out = save(idea("Too long a clip", "B-roll reel", [1], clips=[{"video": "behind.mov", "start": 20, "end": 24}]))
    case("... and seconds past its end are refused as ever", code == 1 and "9.0 seconds long" in out, out[-300:])
    x = card_of(ideas, kit, saved("Only the hands")["id"])
    case("a NEW card is drawn with the drive out, from the kit's own small copies", x.get("dcard") and x["dcard"]["slides"] == 4, x.get("dcard"))
    if x.get("dcard"):
        import pictures
        seen = []
        for u in x["dcard"]["urls"]:
            c, body = pages.get(u)
            (work / "slide.jpg").write_bytes(body)
            t = pictures.thumb_rows(work / "slide.jpg", 60)
            px = [tuple(r[3 * i:3 * i + 3]) for r in t[2] for i in range(t[0])]
            seen.append((sum(1 for q in px if min(q) > 240) / len(px), px[len(px) // 20]))      # how much of it is white, and one colour
        case("... each slide really has its photo (no white or empty frame)", c == 200 and all(x[0] < .6 for x in seen) and len({x[1] for x in seen}) > 1, seen)
    case("the clip is left off the card while no small copy of it is kept", ideas.clip_urls(kit, bts["clips"]) == [])
    prev = kit / ".kit" / "footage" / vkey / "preview.mp4"
    prev.parent.mkdir(parents=True, exist_ok=True)
    prev.write_bytes(b"small copy")
    got = ideas.clip_urls(kit, bts["clips"])
    case("... and plays once there is one, by the kit's name and the video's key", len(got) == 1 and got[0]["u"] == f"/reel-video?kit={kq}&key={vkey}" and no_path(w, got), got)
    code, out = w.cmd("ideas.py", "look", str(kit))
    case("the chat's look: the clip still listed, and where the videos are, by the drive's name", code == 0 and "CLIPS: 1: behind.mov" in out
         and re.search(r"RIGHT NOW: Your (?:video for Rachel Family is|videos for Rachel Family are) on G PAPA\. Plug it in to keep going\.", out) and str(w.drive) not in out, [x for x in out.splitlines() if 'CLIPS' in x or 'RIGHT' in x])

    group("drafts with the drive out")
    ok, words = ideas.make_draft(kit, first["id"], by="page")
    dr = saved("The walk to the water").get("draft") or {}
    case("a carousel's draft is made (it is only where each photo sits)", ok and dr.get("design"), words)
    made = js(kit / ".kit" / "designs" / f"{dr.get('design')}.json") if dr.get("design") else {}
    case("... with the idea's photos, by number", sorted(b["n"] for b in made["state"]["blocks"] if b.get("n")) == sorted(ph) if made else False)
    code, out = save(idea("Slow golden hour", "Photo reel", ["3+", 4, "5-", 6], cover=4))
    ok, words = ideas.make_draft(kit, saved("Slow golden hour")["id"], by="page")
    import reel_page
    case("a photo reel's draft is made with its photos in order", code == 0 and ok, (out[-200:], words))
    ok2, words2 = ideas.make_draft(kit, bts["id"], by="page")
    if "kit_points" in (SCRIPTS / "reel_page.py").read_text(encoding="utf-8"):
        case("a behind the scenes draft is made with its clip", ok2 and (saved("Behind it all").get("draft") or {}).get("clips") == 1, words2)
    else:
        core.skip("a draft with clips: the reel page's own listing of a pointing kit's videos is not in this copy yet")
    at = (saved("Slow golden hour").get("draft") or {}).get("at")
    case("no video was added since the draft: still \"add your video\" for an idea to film", ideas.new_clip_since(kit, at) is False)

    group("looking closer, with the drive out")
    look0 = None
    w.replug()
    code, out = w.cmd("ideas.py", "closer", str(kit))
    look0 = raw(kit / ".kit" / "closer" / "look.json")
    case("with the drive in: the sheets are drawn", code == 0 and "12 photos" in out, out[-300:])
    w.unplug()
    code, out = w.cmd("ideas.py", "closer", str(kit))
    case("with the drive out: the same 12, from the kit's own small copies", code == 0 and "12 photos" in out and "NOT ON" not in out, out[-400:])
    case("... and nothing was looked at again (each photo is known by the record, not by the file)", js(kit / ".kit" / "closer" / "look.json")["photos"] == json.loads(look0)["photos"])
    f = put(work / "des.json", des)
    code, out = w.cmd("ideas.py", "proof", str(kit), "--file", str(f))
    case("a proof is drawn with the drive out", code == 0 and "Proof:" in out, out[-300:])
    # one photo with no small copy at all, and its drive out
    side = work / "aside"
    side.mkdir()
    mine = [p for p in (kit / ".kit" / "previews").iterdir() if p.name.startswith("0003-")]
    for p in mine:
        p.rename(side / p.name)
    sheets0 = tree(kit / ".kit" / "closer")
    for what, args in (("closer", ()), ("twins", ()), ("proof", ("--file", str(f)))):
        code, out = w.cmd("ideas.py", what, str(kit), *args)
        case(f"{what}, with a photo that can't be looked at: stopped, the drive named, no path, the last look left as it was",
             code == 1 and "STOP" in out and "on G PAPA. Plug it in" in out and "/Volumes" not in out and str(w.mnt) not in out and "none found" not in out
             and tree(kit / ".kit" / "closer") == sheets0, out[-400:])
    code, out = save(idea("Around the third one", "Carousel", [3, 11, 12, 10, 9], cover=3, design=[{"layout": "full", "photos": [3]}, {"layout": "cs-4", "photos": [11, 12, 10, 9]}]))
    third = saved("Around the third one") if code == 0 else None
    case("an idea with that photo is still saved", code == 0, out[-300:])
    if third:
        time.sleep(.5)
        ideas.kit_state(kit)
        time.sleep(1.5)
        x = next(y for y in ideas.kit_state(kit)["ideas"] if y["id"] == third["id"])
        left = [p.name for p in (kit / ".kit" / "cards").iterdir() if third["id"] + "-" in p.name]
        case("... but no card with an empty frame is kept: the card shows the photos in order until it can be drawn whole", not x.get("dcard") and not left, left)
        w.replug()
        ideas._CARD_FAILED.clear()
        x = card_of(ideas, kit, third["id"])
        case("... and it is drawn once the drive is back", bool(x.get("dcard")))
        w.unplug()
    for p in mine:
        (side / p.name).rename(p)

    group("a record that can't be read is never \"no clips\"")
    rec_f = kit / ".kit" / KP.POINTS
    prev_f = kit / ".kit" / KP.PREV
    os.chmod(rec_f, 0)
    KP._CACHE.clear()
    try:
        code, out = save(idea("From the clips", "B-roll reel", [1], clips=[{"video": "behind.mov", "start": 1, "end": 4}]))
        case("a save with clips: stopped in the record's own words, nothing saved", code == 1 and KP.WORDS["record"].rstrip(".") in out and "no clip" not in out, out[-300:])
        code, out = save(idea("From all the clips", "B-roll reel", [1]))
        case("a reel of clips: never \"this shoot has no clips\"", code == 1 and "has no clips" not in out and KP.WORDS["record"].rstrip(".") in out, out[-300:])
        code, out = w.cmd("ideas.py", "look", str(kit))
        case("the chat's look: not known right now, never 0", code == 0 and "CLIPS: not known right now" in out and "CLIPS: 0" not in out, out[-400:])
        reels0 = raw(kit / ".kit" / "reel-page.json")
        code, words = save(idea("Plain words only", "Photo reel", [2, 5], cover=5))
        case("an idea with no clips still saves", code == 0, words[-300:])
        # a draft with clips: before a reel is started
        d = js(kit / ".kit" / ideas.RECORD)
        for y in d["ideas"]:
            if y["id"] == bts["id"]:
                y.pop("draft", None)
                y.pop("drafting", None)
        put(kit / ".kit" / ideas.RECORD, d)
        ok, words = ideas.make_draft(kit, bts["id"], by="page")
        case("a draft with clips stops in the same words BEFORE a reel is started", not ok and words == KP.WORDS["record"] and raw(kit / ".kit" / "reel-page.json") == reels0, words)
    finally:
        os.chmod(rec_f, 0o644)
        KP._CACHE.clear()
    assert prev_f.exists()

    group("a video added after the draft")
    w.replug()
    time.sleep(1.1)
    KP.point(kit, [films / "laughing.mp4"], run="t2")
    case("a video filmed long ago and added now IS the one a draft was waiting for, with the drive in",  ideas.new_clip_since(kit, at) is True)
    w.unplug()
    case("... and with it out", ideas.new_clip_since(kit, at) is True and ideas.footage_clips(kit) == ["behind.mov", "laughing.mp4"])
    case("... and not for a draft made after it", ideas.new_clip_since(kit, "2099-01-01T00:00:00") is False)
    case("the facts: every video in the record is there, one whose facts aren't known yet included", set(ideas._clip_facts(kit)) == {"behind.mov", "laughing.mp4"}, ideas._clip_facts(kit))

    group("tags, descriptions and the shoot's notes")
    names = {str(n): Path(r["file"]).name for n, r in rows.items()}
    os.environ["PHOTO_WORDS_PRETEND"] = w.env["PHOTO_WORDS_PRETEND"] = str(put(work / "tags.json", {n: ["beach"] for n in names.values()}))
    s = PW.survey(kit)
    case("the drive out and nothing tagged yet: all 12 still count, to be read from the kit's small copies", s["total"] == 12 and len(s["need"]) == 12 and len(s["kept"]) == 12 and len(s["nowords"]) == 12, {k: s[k] for k in ("total", "done")})
    before_prev = sorted(os.listdir(kit / ".kit" / "previews"))
    code, out = w.cmd("photo_words.py", "job", str(kit))
    got = PW.read(kit)
    case("the job reads them all with the drive out", len(got) == 12 and all("beach" in e["tags"] and not e.get("unread") for e in got.values()), (code, out[-200:], len(got)))
    case("... no copy is made of a copy", sorted(os.listdir(kit / ".kit" / "previews")) == before_prev)
    wf = put(work / "words.json", {"photos": {str(n): {"words": f"photo {n} at the beach"} for n in range(1, 12)}})
    code, out = w.cmd("photo_words.py", "describe", str(kit), "--file", str(wf))
    case("11 descriptions saved with the drive out", code == 0 and "Saved 11" in out, out)
    code, out = w.cmd("photo_words.py", "status", str(kit))
    case("status, the drive out: 12 photos, 1 with no description", "12 photos on the list, 1 with no description yet (numbers 12)" in out and "exported again" not in out, out)
    w.replug()
    code, out = w.cmd("photo_words.py", "status", str(kit))
    s = PW.survey(kit)
    case("the drive back: the same, nothing to read again, nothing \"exported again\"", "1 with no description yet (numbers 12)" in out and "exported again" not in out
         and s["done"] == 12 and not s["need"] and not s["stale"], out)
    one = KP._by_number(kit)[4]
    f4 = Path(one["place"])
    os.utime(f4, (1700000000, 1700000000))
    w.forget()
    s = PW.survey(kit)
    case("a file whose time alone moved (a drive that keeps times its own way) isn't \"exported again\" and isn't read again", not s["stale"] and not s["need"], (s["stale"], len(s["need"])))
    old4 = f4.read_bytes()
    f4.write_bytes(old4 + b"\nanother export")
    w.forget()
    s = PW.survey(kit)
    case("a photo saved again: nothing moves until Use the new versions", KP.where(kit, one)["state"] == "changed" and not s["stale"] and s["total"] == 12 and s["done"] == 12, s["stale"])
    KP.accept_changed(kit)
    w.forget()
    s = PW.survey(kit)
    case("... and after it, that one photo's description is worth another look", s["stale"] == [4] and [r["n"] for r, *_ in s["need"]] == [4], (s["stale"], len(s["need"])))
    nw = put(work / "again.json", {"photos": {"4": {"words": "the new version of photo 4"}}})
    code, out = w.cmd("photo_words.py", "describe", str(kit), "--file", str(nw))
    case("described again with the drive in: up to date, and still so with it out", code == 0 and PW.survey(kit)["stale"] == [] and PW.read(kit)["4"]["words_key"] == PW.pointed(kit, rows[4])[2], (out, PW.survey(kit)["stale"]))
    # the drive pulled while the photos are being read
    real = PW.survey
    for p in (kit / ".kit" / "previews").glob("0004-*"):
        p.rename(side / p.name)
    state = {"n": 0}

    def then_pull(k):
        got = real(k)
        state["n"] += 1
        if state["n"] == 1:
            w.unplug()
        return got
    PW.survey = then_pull
    try:
        PW.run_job(kit)
    finally:
        PW.survey = real
    e4 = PW.read(kit)["4"]
    case("the drive pulled while the job runs: the photo is never written down as one that can't be read", not e4.get("unread") and e4["tags"], e4)
    w.replug()
    for p in side.glob("0004-*"):
        p.rename(kit / ".kit" / "previews" / p.name)
    PW.run_job(kit)
    case("... and is read once the drive is back", not PW.survey(kit)["need"])
    w.unplug()
    code, out = w.cmd("photo_words.py", "smiles", str(kit))
    case("the smile check, asked for with the drive out: all 12 are looked at", "12 photos to look at" in out, out[-200:])
    about = " ".join(["The whole family on the sand at the end of the day with the light behind them."] * 6)
    nf = put(work / "notes.json", {"about": about, "best": [1, 4], "photos": {"12": {"words": "everyone walking home"}}})
    code, out = w.cmd("photo_words.py", "notes", str(kit), "--file", str(nf))
    case("the shoot's notes saved with the drive out", code == 0 and "Every one of its 12 photos has a line now" in out, out)
    case("... the line kept with the photo as the record knows it", PW.read(kit)["12"]["words_key"] == PW.pointed(kit, rows[12])[2])

    group("ideas for a single post")
    import single_ideas as SI
    import vault
    v, _ = vault.ensure()
    put(v / ".kit" / "sheet.json", {"folder": str(v / "Photos"), "photos": [{"n": 100 + n, "file": r["file"], "w": r["w"], "h": r["h"], "way": r["way"], "kit": kit.name, "src": n} for n, r in rows.items()]})
    put(v / ".kit" / "vault.json", {"v": 1, "numbers": {f"{kit.name}#{n}": 100 + n for n in rows}, "next": 200, "out": [], "from": {}})
    ids = [f"p{n}" for n in (101, 102, 103)]
    batch, why = SI.check_batch({"asked": "Anything", "ideas": [{"kind": "Carousel", "title": "Three from the sand", "why": WHY, "photos": ids,
                                                                 "design": [{"layout": "full", "photos": [i]} for i in ids]}]})
    case("an idea from a shoot's photos is taken with the drive out", batch is not None and batch["ideas"][0]["photos"] == ids, why)
    bad, why = SI.check_batch({"ideas": [{"kind": "Carousel", "title": "Not there", "why": WHY, "photos": ["p101", "p999"]}]})
    case("... and a number that is nobody's photo is still refused", bad is None and "can't be found" in why, why)
    if batch:
        b, _ = SI.save_batch(batch)
        sid = b["ideas"][0]["id"]
        end = time.time() + 40
        while True:
            x = SI.state()["newest"]["ideas"][0]
            if x["dcard"] or time.time() > end:
                break
            time.sleep(.2)
        case("... its card shows its design, drawn from the shoot's own small copies", x["dcard"] and x["dcard"]["slides"] == 3, x["dcard"])
        content0, studio0 = tree(w.content), tree(w.studio / "box") if (w.studio / "box").is_dir() else {}
        code, out = SI.make(sid)
        case("Make this, the drive out: the drive named, and nothing is made or written anywhere", code == 200 and not out["ok"]
             and "for Rachel Family are on G PAPA. Plug it in to keep going." in out["words"] and no_path(w, out) and "tray" not in out
             and tree(w.content) == content0 and (tree(w.studio / "box") if (w.studio / "box").is_dir() else {}) == studio0, out)
        # an idea made of the shoot's own clip
        r = reel_page.load(kit)
        r["moments"] = [{"id": "u1-abcdef", "video": "Footage/behind.mov", "start": 2.0, "end": 5.5, "label": "Laughing", "by": "you"}]
        reel_page.save(kit, r)
        cid = f"c:{kit.name}:u1-abcdef"
        vk = kit.parent / v.name
        case("a clip of a shoot whose drive is out: an idea is still made of it", SI.check_batch({"ideas": [{"kind": "B-roll reel", "title": "Just the laughing", "why": WHY, "photos": [cid]}]})[1] is None)
        it = SI._items({"photos": [cid]}, SI._vault()[1], vk.name)
        case("... and its card plays its own seconds (never 0 to 0)", it and (it[0]["s"], it[0]["e"]) == (2.0, 5.5), it)
        g = SI._gate({"photos": [cid, "p101"]})
        case("... and making it waits for the drive, photo and video both named", "photo" in g and "video" in g and "G PAPA" in g, g)
        w.replug()
        case("... with the drive back, nothing stands in its way", SI._gate(SI._find(SI.load(), sid)) == "")
        os.chmod(rec_f, 0)
        KP._CACHE.clear()
        g = SI._gate(SI._find(SI.load(), sid))
        os.chmod(rec_f, 0o644)
        KP._CACHE.clear()
        case("... and a record that can't be read stops it too (never a post with photos missing)", g == KP.WORDS["record"], g)

    group("an older kit, and the originals")
    r0 = arrange.sheet_rows(copied)
    case("a kit of copies: nothing of this is asked of it", PW.pointed(copied, r0[0]) is None and PW.pointed_copy(copied, r0[0]) is None and LC.out_of_reach(copied) == ([], False, "")
         and ideas.record_trouble(copied) == "" and LC._key(arrange.photo_path(copied, K.load_rec(copied), r0[0]), copied, r0[0]) == LC._key(arrange.photo_path(copied, K.load_rec(copied), r0[0])))
    s = PW.survey(copied)
    case("... its photos are known by their files, as before", s["need"] and all(k == arrange._key(p) for _r, p, k, *_ in s["need"]) and not s["kept"])
    f4.write_bytes(old4)
    now = tree(w.drive)
    case("their photos and videos: byte for byte what they were, nothing added beside them", now == originals, sorted(set(now) ^ set(originals)))
    case("the kit made no Photos or Footage folder", not (kit / "Photos").exists() and not (kit / "Footage").exists(), os.listdir(kit))
    pages.s.shutdown()
    print(f"\n{COUNT[0] - len(FAILED)} of {COUNT[0]} passed." + ("" if not FAILED else "  FAILED: " + "; ".join(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
