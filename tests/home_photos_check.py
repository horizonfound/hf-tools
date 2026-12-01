#!/usr/bin/env python3
"""The home page's photos are the ones they already chose, and a new set comes now and then (Nicole's v32, Nov 23,
section 3: "the selections of the photos don't look great, like at the header... I want the Assistant to change the
header every now and then so it's different, not just the same forever." And no picker.)

    python3 tests/home_photos_check.py                      the rules, on hand-made records (any computer)
    python3 tests/guard.py 3000 python3 tests/home_photos_check.py --page [--port 10040] [--work <folder>] [--no-chrome]
                                                            and the real home page on the pretend Assistant (a Mac)

What it holds (plugins/.../scripts/home_photos.py, and home.py's use of it):
  * what counts as chosen in a post kit, read from its records and never written: the photos picked for their
    grid (a posting piece's cover), every reel's order (each reel of the shoot, and the kit's own reel pick), the
    photos in their carousel designs and sets of stories, the carousel's order; NOT a first design the Assistant
    laid out by itself that nobody changed or saved slides from; only numbers on the kit's list today; a record
    that can't be read is no choice and never an error;
  * a shoot with nothing chosen falls back to its favorites, and only that shoot;
  * the set on the page is kept by the Assistant (home-photos.json, the one before beside it, never a path in
    it) for SET_HOURS: a reload keeps it; after that a new set takes the photos shown least recently, so nothing
    repeats while there are photos not yet shown; the shoots take turns leading; a new post kit brings a new set
    at once and leads it; a photo that can no longer be shown brings a new set;
  * kept from v30 and v31: wide photos for the hello, a different shoot on each tile when there are four, no
    tile offering the photo the hello opens on or a photo another tile offers;
  * --page (a Mac: the pretend kits are drawn with sips): the home page really draws from what was chosen across
    both shoots, nothing in either post kit is changed by drawing it (every file's hash before and after), and in
    a HIDDEN Chrome the hello and the tiles show another set once the kept one is older than SET_HOURS.

A scratch STUDIO_HOME, pretend kits, the test's own page server and port; never the real ~/.studio, no real kit,
no window. Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))

FAILED = []
COUNT = [0]


def case(what, ok, detail=None):
    COUNT[0] += 1
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok or detail is None else "   " + repr(detail)[:700]), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what):
    print("SKIP  " + what, flush=True)


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def tree_hash(folder):
    """{relative name: sha1} of every file under a folder (the small copies the page makes are left out: they are
    the Assistant's own, made by arrange.py, not by the choosing)."""
    out = {}
    for p in sorted(Path(folder).rglob("*")):
        if p.is_file() and "previews" not in p.parts:
            out[str(p.relative_to(folder))] = hashlib.sha1(p.read_bytes()).hexdigest()
    return out


# ---------------------------------------------------------------- what counts as chosen

def make_kit(content, name, n=12):
    kit = content / name
    (kit / "Photos").mkdir(parents=True, exist_ok=True)
    put(kit / ".kit" / "kit.json", {"name": name})
    put(kit / ".kit" / "sheet.json", {"photos": [{"n": i, "file": "Photos/IMG_%04d.jpg" % i, "way": "wide" if i % 2 else "tall"} for i in range(1, n + 1)]})
    return kit


def design(kit, folder, did, nums, **more):
    blocks = [{"id": i + 1, "n": n, "x": 0, "y": 0, "w": 100, "h": 100} for i, n in enumerate(nums)]
    blocks.append({"id": 900, "type": "text", "text": "hello", "n": 3})        # a text box is no photo, whatever it carries
    put(kit / ".kit" / folder / (did + ".json"), dict({"id": did, "rev": 2, "name": did, "t": 100, "state": {"slides": 1, "bg": "#fff", "blocks": blocks}}, **more))


def check_chosen(work):
    import home_photos as hp
    content = work / "The Assistant" / "Your Content"
    kit = make_kit(content, "2026-11-01 Beach")
    case("the test's own scratch home, never the real one", Path(hp.HOME) == work / "studio" and str(Path.home() / ".studio") != str(hp.HOME))
    case("nothing chosen yet: no choice (the caller falls back to the shoot's favorites)", hp.chosen(kit, []) == [])
    # the reels' orders: the open reel's fields at the top, another reel in its data
    put(kit / ".kit" / "reel-page.json", {"v": 1, "saved": {"picks": [{"n": 5, "mark": "+"}, {"n": 2}, {"n": 99}, {"n": "x"}, "odd"], "mine": True},
                                          "versions": [{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "Reel 2", "data": {"saved": {"picks": [{"n": 7}, {"n": 5}]}}}, "odd"],
                                          "current": "v1"})
    case("every reel's order counts, the reels taking turns (the open one first); a number not on the list today is left out",
         hp.chosen(kit, []) == [5, 7, 2], hp.chosen(kit, []))
    # the kit's own reel pick and the carousel's order
    rec = {"name": "2026-11-01 Beach", "picks": {"reel": [8, 5], "carousel": [9, 1, "x", 300]}}
    put(kit / ".kit" / "kit.json", rec)
    got = hp.chosen(kit, [])
    case("... the kit's own reel pick and the carousel's order too, none twice", sorted(got) == [1, 2, 5, 7, 8, 9] and len(got) == len(set(got)), got)
    # designs
    design(kit, "designs", "dabc123", [4, 4, 6])
    design(kit, "designs", "dfirst1", [10], made_by="assistant", rev=0)                    # the Assistant's own first design, untouched
    design(kit, "story-designs", "stories", [11])
    put(kit / ".kit" / "designs" / "dabc123.prev.json", {"state": {"blocks": [{"n": 12}]}})   # the version before is no choice
    put(kit / ".kit" / "designs" / "earlier" / "dabc123 2026-11-01.json", {"state": {"blocks": [{"n": 12}]}})
    got = hp.chosen(kit, [])
    case("the photos in their carousel designs and their sets of stories count", {4, 6, 11} <= set(got), got)
    case("... a first design the Assistant laid out by itself, never changed and never saved from, is not their choice", 10 not in got, got)
    case("... nor a design's earlier version, nor a text box", 12 not in got and 3 not in got, got)
    put(kit / ".kit" / "designs" / "sets" / "dfirst1-abcdefgh12.json", {"design": "dfirst1", "state": "done"})
    case("... but once slides were saved from that first design, it is one of theirs", 10 in hp.chosen(kit, []), hp.chosen(kit, []))
    # the grid picks
    pieces = [{"id": "a", "kit": str(kit), "kind": "reel", "status": "green", "cover": "Photos/IMG_0003.jpg"},
              {"id": "b", "kit": str(kit), "kind": "reel", "status": "posted", "cover": "Photos/IMG_0012.jpg"},
              {"id": "c", "kit": str(kit), "kind": "carousel", "status": "posted", "cover": "Carousel/slide 01.jpg"},
              {"id": "d", "kit": str(content / "Another shoot"), "kind": "reel", "status": "posted", "cover": "Photos/IMG_0001.jpg"},
              {"id": "e", "kit": str(kit), "kind": "reel", "status": "posted", "cover": "Photos/../../secret.jpg"},
              {"id": "f", "kind": "reel", "status": "posted"}, "odd"]
    got = hp.chosen(kit, [p for p in pieces if isinstance(p, dict)])
    case("the photos they picked for their grid come first, the posted ones before the ones lined up", got[:2] == [12, 3], got)
    case("... a slide's cover, another shoot's piece and a name that is no photo of the kit are not among them", got.count(1) <= 1 and len(got) == len(set(got)) and all(1 <= n <= 12 for n in got), got)
    put(Path(hp.HOME) / "posting.json", {"pieces": pieces})
    case("... read from the posting queue's own record when none is handed in", hp.chosen(kit)[:2] == [12, 3], hp.chosen(kit))
    # records that can't be read
    before = tree_hash(kit)
    bad = make_kit(content, "2026-11-02 Odd")
    put(bad / ".kit" / "reel-page.json", "{not json")
    put(bad / ".kit" / "kit.json", "[1, 2]")
    put(bad / ".kit" / "designs" / "dzzzzzz.json", "nope")
    (bad / ".kit" / "story-designs").mkdir(parents=True)
    case("records that can't be read are no choice, never an error", hp.chosen(bad, []) == [])
    none = content / "2026-11-03 No list"
    put(none / ".kit" / "reel-page.json", {"saved": {"picks": [{"n": 1}]}})
    case("a post kit with no numbered list: nothing can be shown, so nothing is chosen", hp.chosen(none, []) == [] and hp.chosen(content / "not there", []) == [])
    link = bad / ".kit" / "designs" / "dlinked1.json"
    try:
        os.symlink(str(kit / ".kit" / "designs" / "dabc123.json"), str(link))
        case("a design that is a link is never followed", hp.chosen(bad, []) == [])
    except OSError:
        skip("a link could not be made on this computer")
    case("reading changed nothing in the post kit (every file's hash before and after)", tree_hash(kit) == before)
    # the favorites only for a shoot with nothing chosen
    kits = [{"folder": kit.name, "path": kit, "favs": [1, 2, 3]}, {"folder": bad.name, "path": bad, "favs": [4, 5]}, {"folder": "x", "path": none, "favs": []}]
    got = hp.shoots_from(kits)
    case("a shoot with nothing chosen falls back to its favorites; a shoot with choices never does; a shoot with neither is left out",
         [f for f, _ in got] == [kit.name, bad.name] and got[0][1][:2] == [12, 3] and got[1][1] == [4, 5], got)
    # read again when a record changes
    put(kit / ".kit" / "reel-page.json", {"saved": {"picks": [{"n": 1}]}})
    os.utime(str(kit / ".kit" / "reel-page.json"), (time.time() + 5, time.time() + 5))
    case("a choice made since the last look is seen at the next one", 1 in hp.chosen(kit, []) and 7 not in hp.chosen(kit, []), hp.chosen(kit, []))


# ---------------------------------------------------------------- the set, and a new one now and then

class Pics:
    """A stand-in for the page's reader of small copies: every photo can be shown, odd numbers wide, but the gone ones."""

    def __init__(self):
        self.gone = set()

    def one(self, kit, n):
        if (kit, n) in self.gone:
            return None
        return {"kit": kit, "n": n, "v": "v%d" % n, "way": "wide" if n % 2 else "tall"}


def reset(hp):
    for p in (hp.STATE, hp.STATE_PREV):
        try:
            p.unlink()
        except OSError:
            pass


def flat_set(s):
    return [tuple(x) for x in s["hello"]] + [(t["kit"], n) for t in s["tiles"] if t for n in t["cands"]]


def check_sets(work):
    import home_photos as hp
    pics = Pics()
    t0 = datetime(2026, 11, 30, 9, 0)
    hours = lambda h: t0 + timedelta(hours=h)  # noqa: E731
    four = [("D", list(range(1, 21))), ("C", list(range(1, 21))), ("B", list(range(1, 21))), ("A", list(range(1, 21)))]   # newest first
    reset(hp)
    case("no shoots: nothing to show, and nothing is kept", hp.current([], pics, now=t0) == {"hello": [], "tiles": [], "kept": False, "turn": 0} and not hp.STATE.exists())
    s1 = hp.current(four, pics, now=t0)
    case("the first set: the hello's photos are wide ones, the shoots taking turns, the newest first", s1["hello"][:4] == [["D", 1], ["C", 1], ["B", 1], ["A", 1]]
         and all(n % 2 for _, n in s1["hello"]) and len(s1["hello"]) == hp.HELLO_MOST and not s1["kept"], s1["hello"])
    case("... four tiles, each a different shoot, none offering the photo the hello opens on or a photo another tile offers",
         [t["kit"] for t in s1["tiles"]] == ["D", "C", "B", "A"] and ("D", 1) not in [(t["kit"], n) for t in s1["tiles"] for n in t["cands"]]
         and all(0 < len(t["cands"]) <= hp.TILE_CANDS for t in s1["tiles"]), s1["tiles"])
    st = json.loads(hp.STATE.read_text(encoding="utf-8"))
    case("the set is kept by the Assistant in home-photos.json: names and numbers, never a path", st["set"]["hello"] == s1["hello"] and st["kits"] == ["A", "B", "C", "D"]
         and "/" not in hp.STATE.read_text(encoding="utf-8").replace("\\/", "") and str(work) not in hp.STATE.read_text(encoding="utf-8"), list(st))
    s1b = hp.current(four, pics, now=hours(2.9))
    case("a reload within its %d hours keeps the very same set" % hp.SET_HOURS, s1b["kept"] and s1b["hello"] == s1["hello"] and s1b["tiles"] == s1["tiles"] and s1b["turn"] == s1["turn"])
    case("... and writes nothing (the record is as it was)", json.loads(hp.STATE.read_text(encoding="utf-8")) == st)
    s2 = hp.current(four, pics, now=hours(3.1))
    case("after %d hours: a new set" % hp.SET_HOURS, not s2["kept"] and s2["turn"] == s1["turn"] + 1 and s2["hello"] != s1["hello"], s2["hello"])
    case("... with no photo the set before showed (there were photos not yet shown)", not (set(flat_set(s1)) & set(flat_set(s2))), sorted(set(flat_set(s1)) & set(flat_set(s2))))
    case("... the shoots take turns leading: another shoot opens the hello and sits on the first tile", s2["hello"][0][0] != s1["hello"][0][0] and s2["tiles"][0]["kit"] != s1["tiles"][0]["kit"]
         and sorted(t["kit"] for t in s2["tiles"]) == ["A", "B", "C", "D"], (s2["hello"][0], [t["kit"] for t in s2["tiles"]]))
    case("... still wide photos on the hello", all(n % 2 for _, n in s2["hello"]), s2["hello"])
    case("... and the set before is kept beside it", json.loads(hp.STATE_PREV.read_text(encoding="utf-8"))["set"]["hello"] == s1["hello"])
    # nothing repeats until everything has had its turn, then the least recently shown come back first
    seen, sets = set(flat_set(s1)) | set(flat_set(s2)), [s1, s2]
    for i in range(2, 12):
        s = hp.current(four, pics, now=hours(3.1 * i))
        sets.append(s)
        fresh_left = {(k, n) for k, nums in four for n in nums} - seen
        new = set(flat_set(s))
        if len(fresh_left) >= len(new):
            case("set %d: every photo is one not shown yet (there were %d left)" % (i + 1, len(fresh_left)), new <= fresh_left, sorted(new - fresh_left)[:6])
        seen |= new
    tiles_all = {(t["kit"], n) for s in sets for t in s["tiles"] if t for n in t["cands"]}
    case("over a dozen sets the tiles went through far more than one set's photos", len(tiles_all) >= 30, len(tiles_all))
    openers = [tuple(s["hello"][0]) for s in sets]
    case("... and the hello never opened on the same photo twice running", all(a != b for a, b in zip(openers, openers[1:])), openers)
    # the shoot the hello's words name leads the hello (v30), but never the same opener twice running
    reset(hp)
    odd = [("B", [1, 2, 4, 6, 8, 10]), ("A", list(range(1, 21)))]          # B has ONE wide photo (1)
    s1 = hp.current(odd, pics, now=t0, first="B")
    case("the shoot the hello's words name leads the hello", s1["hello"][0] == ["B", 1], s1["hello"][:3])
    case("... and no tile offers the photo the hello opens on", ("B", 1) not in [(t["kit"], n) for t in s1["tiles"] if t for n in t["cands"]], s1["tiles"])
    s1b = hp.current(odd, pics, now=hours(1), first="A")
    case("the hello's words now name the other shoot (same set): that shoot leads, with the same photos, and no tile offers its opener",
         s1b["kept"] and s1b["hello"][0][0] == "A" and sorted(map(tuple, s1b["hello"])) == sorted(map(tuple, s1["hello"]))
         and tuple(s1b["hello"][0]) not in [(t["kit"], n) for t in s1b["tiles"] if t for n in t["cands"]], (s1b["hello"][:2], s1b["tiles"]))
    s1c = hp.current(odd, pics, now=hours(1.5), first="B")
    s2 = hp.current(odd, pics, now=hours(4.6), first="B")
    case("a named shoot with one wide photo only: the next set does not open on that same photo again (another photo opens, the named one follows)",
         s1c["hello"][0] == ["B", 1] and not s2["kept"] and s2["hello"][0] != ["B", 1] and ["B", 1] in s2["hello"], s2["hello"][:3])
    s2b = hp.current(odd, pics, now=hours(5), first="B")
    case("... and a reload keeps that opener", s2b["kept"] and s2b["hello"] == s2["hello"] and s2b["tiles"] == s2["tiles"])
    # a new post kit: a new set sooner, the new shoot leading
    reset(hp)
    s1 = hp.current(four, pics, now=t0)
    five = [("E", list(range(1, 21)))] + four
    s2 = hp.current(five, pics, now=hours(0.2))
    case("a new post kit brings a new set at once (not after %d hours), and its photos lead: the hello opens on it and the first tile is it" % hp.SET_HOURS,
         not s2["kept"] and s2["hello"][0][0] == "E" and s2["tiles"][0]["kit"] == "E", (s2["hello"][0], s2["tiles"][0]))
    s3 = hp.current(four, pics, now=hours(0.3))
    case("a post kit that went (archived) brings a new set too, with none of its photos", not s3["kept"] and "E" not in [k for k, _ in flat_set(s3)], flat_set(s3)[:4])
    # a photo of the kept set that can no longer be shown
    s4 = hp.current(four, pics, now=hours(0.4))
    pics.gone.add(tuple(s4["hello"][0]))
    s5 = hp.current(four, pics, now=hours(0.5))
    case("a photo of the kept set that can no longer be shown: a new set without it", s4["kept"] and not s5["kept"] and tuple(s4["hello"][0]) not in flat_set(s5), s5["hello"][:2])
    pics.gone.clear()
    # fewer shoots than tiles
    reset(hp)
    two = [("B", list(range(1, 15))), ("A", list(range(1, 9)))]
    s = hp.current(two, pics, now=t0)
    used = [(t["kit"], n) for t in s["tiles"] for n in t["cands"]]
    case("two shoots: they take turns on the tiles, no photo offered twice, none the hello's opener", [t["kit"] for t in s["tiles"]] == ["B", "A", "B", "A"]
         and len(used) == len(set(used)) and tuple(s["hello"][0]) not in used, s["tiles"])
    one = [("A", [2, 4, 6, 8, 1])]
    reset(hp)
    s = hp.current(one, pics, now=t0)
    case("few wide photos: photos of any shape join the hello after them", s["hello"][0] == ["A", 1] and len(s["hello"]) > 1 and all(t["kit"] == "A" for t in s["tiles"] if t), s)
    # a record that can't be read, or was changed by hand
    for what, text in (("not JSON", "{nope"), ("a list", "[1]"), ("odd inside", json.dumps({"at": "x", "turn": "y", "set": {"hello": [["A"]], "tiles": 5}, "shown": [1], "kits": 7}))):
        put(hp.STATE, text)
        try:
            s = hp.current(two, pics, now=t0)
            ok = bool(s["hello"]) and not s["kept"]
        except Exception as e:  # noqa: BLE001
            ok, s = False, repr(e)
        case("a kept record that is %s: a new set is simply made" % what, ok, s)
    # can't be saved: still a set
    reset(hp)
    real = hp.save_state

    def cant(d):
        raise OSError("full")
    hp.save_state = cant
    try:
        s = hp.current(two, pics, now=t0)
        case("the record can't be saved (a full disk): the set is shown all the same", bool(s["hello"]) and not hp.STATE.exists())
    finally:
        hp.save_state = real
    # a far-off clock
    reset(hp)
    s1 = hp.current(two, pics, now=t0)
    s2 = hp.current(two, pics, now=t0 - timedelta(days=2))
    case("a kept set dated in the future (the clock was moved back) is not kept for ever: a new one is made", not s2["kept"])
    reset(hp)


# ---------------------------------------------------------------- the real home page, on the pretend Assistant

def check_page(w, home, v28):
    import home_photos as hp
    A, B = v28.A, v28.B
    reset(hp)
    kit_b, kit_a = w.content / B, w.content / A
    before = {k: tree_hash(w.content / k) for k in (A, B)}
    f = home.facts()
    used0 = [(p["kit"], p["n"]) for p in f["hello_photos"]] + [(t["kit"], c["n"]) for t in f["tiles"] if t for c in t["cands"]]
    case("nothing chosen in either shoot yet: the page draws from each shoot's favorites, as before v32", {k for k, _ in used0} == {A, B} and f["hello_photos"], used0[:4])
    # choices in B: a reel's order, a second reel, a carousel design, a set of stories, a grid pick; A stays with none
    names = {r["n"]: Path(r["file"]).name for r in json.loads((kit_b / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"]}
    rp = json.loads((kit_b / ".kit" / "reel-page.json").read_text(encoding="utf-8")) if (kit_b / ".kit" / "reel-page.json").exists() else {"v": 1}
    rp["saved"] = {"picks": [{"n": 9}, {"n": 11}], "mine": True}
    rp["versions"] = [{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "Reel 2", "data": {"saved": {"picks": [{"n": 13}]}}}]
    rp["current"] = "v1"
    put(kit_b / ".kit" / "reel-page.json", rp)
    design(kit_b, "designs", "dabc123", [7, 14])
    design(kit_b, "designs", "dfirst1", [1], made_by="assistant", rev=0)
    design(kit_b, "story-designs", "stories", [12])
    rec = json.loads((kit_b / ".kit" / "kit.json").read_text(encoding="utf-8"))
    rec["picks"] = {}                                        # (fake_kit.py's own pretend picks are taken out: only what is written here counts)
    put(kit_b / ".kit" / "kit.json", rec)
    p = json.loads((w.home / "posting.json").read_text(encoding="utf-8"))
    p["pieces"].append({"id": "g1", "shoot_name": "Katie Austin Maternity", "kind": "reel", "status": "posted", "posted_at": "2026-11-10T10:00:00",
                        "kit": str(kit_b), "cover": "Photos/" + names[10]})
    put(w.home / "posting.json", p)
    for x in (kit_b / ".kit" / "reel-page.json", kit_b / ".kit" / "kit.json", w.home / "posting.json"):
        os.utime(str(x), (time.time() + 7, time.time() + 7))
    mine = [10, 9, 13, 7, 12, 11, 14]
    case("what they chose in the newer shoot is read from its records: the grid pick first, then the reels, the carousel and the stories taking turns",
         hp.chosen(kit_b) == mine, hp.chosen(kit_b))
    after_writes = {k: tree_hash(w.content / k) for k in (A, B)}
    reset(hp)
    f = home.facts()
    used = [(p["kit"], p["n"]) for p in f["hello_photos"]] + [(t["kit"], c["n"]) for t in f["tiles"] if t for c in t["cands"]]
    of_b = [n for k, n in used if k == B]
    favs_a = set(n for k, n in used0 if k == A)
    case("the home page now draws that shoot's photos only from what they chose (never the Assistant's untouched first design, never a photo they did not choose)",
         of_b and set(of_b) <= set(mine), of_b)
    case("... across every shoot: the other shoot, with nothing chosen, still shows, from its favorites", {k for k, _ in used} == {A, B} and {n for k, n in used if k == A} <= favs_a | set(range(1, 9)), used)
    case("... the hello's photos are wide ones first, and each is a kit's folder name and a number with its copy's mark",
         all(set(x) == {"kit", "n", "v"} for x in f["hello_photos"]), f["hello_photos"][:2])
    page = home.page_html()
    case("... the page carries no path for them", str(w.work) not in page and "/Photos/" not in page)
    case("drawing the page changed nothing in either post kit (every file's hash before and after)",
         {k: tree_hash(w.content / k) for k in (A, B)} == after_writes and set(before[A]) == set(after_writes[A]))
    case("the kept set is in the Assistant's own folder, not in a post kit", hp.STATE.is_file() and hp.STATE.parent == w.home
         and not list((w.content / A).rglob("home-photos*")) and not list((w.content / B).rglob("home-photos*")))
    # a reload keeps it; a set older than SET_HOURS gives way
    again = home.facts()
    case("a reload keeps the set", again["hello_photos"] == f["hello_photos"] and again["tiles"] == f["tiles"])
    return used


def age_the_set(hp, hours):
    st = json.loads(hp.STATE.read_text(encoding="utf-8"))
    st["at"] = (datetime.now() - timedelta(hours=hours)).isoformat(timespec="seconds")
    put(hp.STATE, st)


def check_browser(c, w, chrome_drive, v28):
    import home_photos as hp
    reset(hp)

    def shown():
        c.open(w.url("/home"))
        c.wait_for("document.querySelectorAll('.hello .bgs img.on').length === 1 && document.querySelectorAll('#tiles img[src]').length === 4 "
                   "&& [...document.querySelectorAll('#tiles img[src]')].every(i => i.complete && i.naturalWidth > 0)", 30)
        time.sleep(0.4)
        return c.js("({hello: JSON.parse(document.getElementById('facts').textContent).hello_photos.map(p => p.kit + '#' + p.n), "
                    "on: document.querySelector('.hello .bgs img.on').getAttribute('src'), "
                    "tiles: [...document.querySelectorAll('#tiles img')].map(i => i.getAttribute('src')), "
                    "cands: JSON.parse(document.getElementById('facts').textContent).tiles.map(t => (t.cands || []).map(x => t.kit + '#' + x.n)), "
                    "big: [...document.querySelectorAll('#tiles img, .hello .bgs img.on')].every(i => i.getAttribute('src').includes('size=l'))})")
    a = shown()
    b = shown()
    case("in a browser: the hello and the four tiles show their photos (the 1600 px copies), and a reload shows the same set",
         a["big"] and a["hello"] == b["hello"] and a["cands"] == b["cands"] and a["tiles"] == b["tiles"], (a["hello"], b["hello"]))
    age_the_set(hp, hp.SET_HOURS + 0.2)
    time.sleep(1.1)
    n = shown()
    case("once the kept set is older than %d hours, the page shows another set: the hello opens on another photo" % hp.SET_HOURS, n["on"] != a["on"] and n["hello"] != a["hello"], (a["on"], n["on"]))
    case("... and the tiles are offered other photos", n["cands"] != a["cands"] and n["tiles"] != a["tiles"], (a["cands"], n["cands"]))
    case("... nothing broken, nothing asked of the internet, no picker anywhere", not c.page_errors() and not c.outside_requests()
         and "choose my home photos" not in c.js("document.body.innerText").lower(), c.page_errors()[:2])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--page", action="store_true", help="also the real home page on the pretend Assistant (a Mac: the pretend kits are drawn with sips)")
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=10040)
    ap.add_argument("--no-chrome", action="store_true", help="with --page: everything but the page in a browser")
    a = ap.parse_args()
    keep = bool(a.work)
    tmp = "/private/tmp" if os.path.isdir("/private/tmp") else None
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="home-photos-check-", dir=tmp)).resolve()
    work = base / time.strftime("run-%H%M%S")
    (work / "rules" / "studio").mkdir(parents=True, exist_ok=True)
    os.environ.update(STUDIO_HOME=str(work / "rules" / "studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONIOENCODING="utf-8")
    sys.path.insert(0, str(SCRIPTS))
    w = None
    try:
        import home_photos
        check_chosen(work / "rules")
        check_sets(work / "rules")
        if not a.page:
            skip("the real home page on the pretend Assistant: not asked for (--page)")
        elif os.name == "nt" or not shutil.which("sips"):
            skip("the real home page: the pretend kits are drawn with the Mac's own sips, so not on this computer")
        else:
            import chrome_drive
            import home_v28_check as v28
            if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
                print("STOP: that port is one a person's own page server uses")
                return 2
            w = v28.World(work / "page", a.port)
            (work / "page" / "no-samples").mkdir(parents=True, exist_ok=True)
            more = dict(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, ASSISTANT_TEST_OPEN="front", STUDIO_CARD_FOR_TESTS="none", STUDIO_NO_WINDOWS_FOR_TESTS="1",
                        FACES_PRETEND="none", STUDIO_SAMPLES_FOR_TESTS=str(work / "page" / "no-samples"))
            w.env.update(more)
            os.environ.update(more)
            # the scripts read STUDIO_HOME when they are first loaded: load them afresh for the pretend Assistant
            for m in [k for k in sys.modules if (getattr(sys.modules[k], "__file__", None) or "").startswith(str(SCRIPTS))]:
                del sys.modules[m]
            w.build()
            for k in (v28.A, v28.B):
                w.previews(k)
            import home
            case("the pretend Assistant's own scratch home, never the real one", Path(home.HOME) == w.home and Path(sys.modules["home_photos"].HOME) == w.home)
            check_page(w, home, v28)
            if a.no_chrome or not chrome_drive.find_chrome():
                skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
            else:
                w.start()
                with chrome_drive.Chrome(work=str(work / "page"), size=(1440, 900)) as c:
                    check_browser(c, w, chrome_drive, v28)
    finally:
        if w is not None:
            w.stop()
            try:
                sys.modules["chrome_drive"].stop_all()
            except Exception:  # noqa: BLE001
                pass
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    print("\n%d checks, %d failed" % (COUNT[0], len(FAILED)) + ("" if not FAILED else ": " + "; ".join(FAILED)[:600]), flush=True)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
