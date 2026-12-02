#!/usr/bin/env python3
"""Whose post library files join (Nicole's v36, section 13; the Dec 2 review of Lane L): never a post nobody chose.

    python3 tests/library_join_check.py [--work <a folder under /private/tmp>]

Pretend shoots under /private/tmp, a scratch STUDIO_HOME, STUDIO_NO_WINDOWS_FOR_TESTS; never the real ~/.studio, no
page server, no drive, no Finder.

  * link_into (the contract call for the talking video) cut off after its plan: the next box run finishes it and puts
    the file on NO post (before: on whichever reel was open then); with a piece named, on that post, now and when a
    cut-off run is finished;
  * From your library on a reel page sends the reel the page shows ("reel:<id>", written into its section): a page a
    step behind (another single post opened since) is refused with the reel page's own line, nothing added;
  * the first library photo into a Just photos post goes at the END of its reel's order (before: on its list only,
    since the reel's order was joined before the kit's list gave it a number);
  * the same photo into a second post (already in the kit's folder) is reported as added to THAT post;
  * a damaged migration log (brought-to-singles.json) is kept aside and the version before carries on.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with sips); elsewhere SKIP, exit 0.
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
import vault_core_check as core  # noqa: E402
from vault_core_check import case, group  # noqa: E402


def skip(line):
    print("SKIP  " + line)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-libjoin-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = core.Run(run, 9963)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", PHOTO_WORDS_PRETEND="none", FACES_PRETEND="none", STUDIO_NO_WINDOWS_FOR_TESTS="1")
    os.environ.update(s.env)
    sys.path.insert(0, str(SCRIPTS))
    import library_page as L
    import new_kit_box as B
    import reel_page
    import reels
    import single_posts as SP

    group("(a shoot of 8 in the library, and the standing Single posts kit)")
    s.fake(s.target, "Fake beach", 8)
    s.cmd("vault.py", "ensure")
    s.cmd("vault.py", "relist")
    rows = s.rows()
    ids = ["p%d" % r["n"] for r in rows]
    case("the library lists the shoot's 8 photos", len(ids) == 8, len(ids))
    SP.make_empty("photos")
    kit = SP.standing_kit()
    SP.make_empty("broll")                              # the B-roll post's reel is the open one now

    def posts():
        return SP.load_posts(kit)["posts"]

    def by_kind(k):
        return next(p for p in posts() if p["kind"] == k)

    def picks(rid):
        rec = reel_page.load(kit)
        return [x.get("n") for v, d in reels.each(rec, reel_page.REEL_LIVE, reel_page.REEL_FIRST) if v == rid for x in ((d.get("saved") or {}).get("picks") or [])]

    group("link_into cut off after its plan: finished by the next box run, onto no post")
    real = B.copy_run

    def cut(*a, **k):
        raise KeyboardInterrupt("cut off")
    for sub, pid in (("Photos", ids[0]), ("Talking", ids[1])):
        B.copy_run = cut
        try:
            L.link_into(kit.name, [pid], sub)
            cutoff = False
        except KeyboardInterrupt:
            cutoff = True
        B.copy_run = real
        unf = [r for r in B.read_log(Path(s.target / "The Assistant"))["runs"] if r.get("status") == "copying"]
        case("(%s) the run is in the log, unfinished, marked a library link with no piece" % sub, cutoff and len(unf) == 1
             and unf[0]["ask"].get("library") is True and unf[0]["ask"].get("piece") is None, [r.get("ask") for r in unf])
        before = [(p["id"], list(p["photos"]), list(p["videos"])) for p in posts()]
        n = B.finish_unfinished()
        after = [(p["id"], list(p["photos"]), list(p["videos"])) for p in posts()]
        case("(%s) the next box run finishes it, and no post's lists changed (the open B-roll post least of all)" % sub,
             n == 1 and after == before and (kit / sub).is_dir() and any((kit / sub).iterdir()), (n, before, after))

    group("link_into with a piece named: onto THAT post, and so when its cut-off run is finished")
    photos_post = by_kind("photos")
    got = L.link_into(kit.name, [ids[2]], "Photos", piece="reel:" + photos_post["reel"])
    p_now = by_kind("photos")
    case("the photo is on the Just photos post's list (the B-roll post, open, untouched)", len(got) == 1 and got[0]["name"] in p_now["photos"]
         and by_kind("broll")["photos"] == [], (got, p_now["photos"]))
    B.copy_run = cut
    try:
        L.link_into(kit.name, [ids[3]], "Photos", piece="reel:" + photos_post["reel"])
    except KeyboardInterrupt:
        pass
    B.copy_run = real
    B.finish_unfinished()
    p_now = by_kind("photos")
    case("a run of it cut off and finished later joins the same post", len(p_now["photos"]) == 2 and by_kind("broll")["photos"] == [], p_now["photos"])
    try:
        L.link_into(kit.name, [ids[4]], "Photos", piece="reel:v99")
        refused = False
    except B.Trouble:
        refused = True
    case("a piece that is no single post's is refused before anything is linked", refused)

    group("a library photo in a single post is shown once: under its shoot while the library has it, never in no group")
    linked_name = got[0]["name"]
    lib_src = L.resolve([ids[2]])[0][0]["src"]

    def single_group():
        return sorted(p_["id"] for p_ in L.data()["photos"] if p_["key"].startswith("sp:"))
    case("linked from the library: not in 'Added in single posts' (it is under its shoot)", single_group() == [], single_group())
    aside = run / "aside.jpg"
    os.rename(lib_src, aside)                       # the shoot's file renamed (the link's other name is still there)
    case("its shoot's file renamed: still shown once (the other name is there)", single_group() == [], single_group())
    os.rename(aside, lib_src)
    keep = run / "keep.jpg"
    shutil.copy2(lib_src, keep)                     # the test's own pretend shoot file, kept aside as bytes
    os.unlink(lib_src)                              # gone: the post's name is now the photo's only name
    shown = single_group()
    shutil.copy2(keep, lib_src)                     # put back (a file of its own now)
    case("its shoot's file gone for good: the post's photo is shown under 'Added in single posts' (never in no group)", len(shown) == 1, shown)
    case("... and with the library's file back, shown once again", single_group() == [], single_group())

    group("From your library: the reel the page shows, never another window's")
    html = L.section_html(kit.name, "photos", "photos")
    cur = reels.current(reel_page.load(kit), reel_page.REEL_FIRST)
    case("the section is drawn with the reel the page shows, and its script sends 'reel:<id>'",
         ('"reel": "%s"' % cur) in html and "'reel:' + C.reel" in html, cur)
    a_post, b_post = by_kind("photos"), by_kind("broll")
    SP.open_post(a_post["id"])
    SP.open_post(b_post["id"])                              # another window opened the B-roll post since
    before = [(p["id"], list(p["photos"]), list(p["videos"])) for p in posts()]
    code, j = L.add_to_post(kit.name, "reel:" + a_post["reel"], [ids[5]])
    case("a page a step behind is refused (409, the reel page's own line) and nothing is added to any post",
         code == 409 and j.get("why") == "newer" and j.get("words") == reel_page.OUR_WORDS["newer"]
         and [(p["id"], list(p["photos"]), list(p["videos"])) for p in posts()] == before, (code, j))
    code, j = L.add_to_post(kit.name, "reel:bad id!", [ids[5]])
    case("a reel id that is not one is refused", code == 400, (code, j))

    group("the first library photo goes at the end of the reel's order; the same photo into a second post is added to it")
    SP.make_empty("photos")
    c_post = next(p for p in posts() if p["kind"] == "photos" and p["id"] not in (a_post["id"],))
    code, j = L.add_to_post(kit.name, "reel:" + c_post["reel"], [ids[6]])
    order = picks(c_post["reel"])
    case("the photo, new to the kit, is on the post's list AND at the end of its reel's order", code == 200 and j.get("ok") and len(j["photos"]) == 1
         and order and order[-1] == j["photos"][0], (j, order))
    SP.make_empty("photos")
    d_post = next(p for p in posts() if p["kind"] == "photos" and p["id"] not in (a_post["id"], c_post["id"]))
    code, j = L.add_to_post(kit.name, "reel:" + d_post["reel"], [ids[6]])
    order = picks(d_post["reel"])
    case("the same photo into a second post (the kit has it already): reported as added to THAT post, and in its order",
         code == 200 and len(j.get("added") or []) == 1 and len(j.get("photos") or []) == 1 and order == j["photos"], (j, order))
    code, j = L.add_to_post(kit.name, "reel:" + d_post["reel"], [ids[6]])
    case("pressed again: nothing added twice, and none reported", code == 200 and j.get("added") == [] and picks(d_post["reel"]) == order, j)

    group("the room check counts a library file that will be copied (no link possible), not one that will be linked")
    real_free = B._free
    src_items, _l = L.resolve([ids[7]])
    big = src_items[0]["src"].stat().st_size if src_items else 0
    B._free = lambda where: B.ROOM_SPARE + max(1, big // 2)       # room for less than the photo, beyond the spare
    try:
        os.environ["STUDIO_NO_LINK_FOR_TESTS"] = "1"
        try:
            L.link_into(kit.name, [ids[7]], "Photos")
            refused = None
        except B.Trouble as t:
            refused = str(t)
        os.environ.pop("STUDIO_NO_LINK_FOR_TESTS", None)
        case("a library file that must be copied, with no room for it: refused before anything is planned, in plain words",
             refused is not None and "room" in refused.lower() and not (kit / "Photos" / src_items[0]["name"]).exists() if src_items else False, refused)
        got = L.link_into(kit.name, [ids[7]], "Photos")
        case("the same file, linked (no room taken): goes in", len(got) == 1 and got[0]["linked"], got)
    finally:
        B._free = real_free
        os.environ.pop("STUDIO_NO_LINK_FOR_TESTS", None)

    group("a damaged migration log is kept aside, the version before carries on")
    got = SP.bring_vault()
    lp = s.vault() / ".kit" / SP.BRING_LOG
    got2 = SP.bring_vault()
    good = json.loads(lp.read_text(encoding="utf-8"))
    lp.write_text(lp.read_text(encoding="utf-8")[:40], encoding="utf-8")     # half written
    got3 = SP.bring_vault()
    aside = sorted(x.name for x in lp.parent.iterdir() if x.name.startswith("brought-to-singles.damaged"))
    now = json.loads(lp.read_text(encoding="utf-8"))
    case("the damaged log is kept under a dated name, nothing brought twice, and the log carries on from the version before",
         len(aside) == 1 and got3["brought"] == 0 and set(now.get("brought") or []) >= set(good.get("brought") or []) and "done" in now,
         (aside, got3, sorted(now)))
    os.chmod(lp, 0)
    try:
        SP.bring_vault()
        stopped = False
    except SP.Trouble:
        stopped = True
    os.chmod(lp, 0o644)
    case("a log that can't be read just now stops it, nothing written", stopped and json.loads(lp.read_text(encoding="utf-8")) == now)

    print()
    n_fail = len(core.FAILED)
    print("%d of %d passed%s" % (core.COUNT[0] - n_fail, core.COUNT[0], "" if not n_fail else "; FAILED: %d" % n_fail))
    for f in core.FAILED:
        print("  FAILED:", f)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
