#!/usr/bin/env python3
"""Your library keeps no second copy of a shoot's photos (version 14; Dustin and Nicole, Dec 2, #the-engine).

    python3 tests/library_copies_check.py [--chrome] [--port 9701] [--work <a folder under /private/tmp>] [--scripts <folder>]

Every photo in a post kit has two small copies, its 520 tile and its 1600 big view, in the kit's own .kit/previews
(arrange.py). Your library (the vault: a list of references to every post kit's photo, plus what it points at) used
to make its OWN two copies of every photo too. Now (arrange.copy_home, arrange.up_front):

  * a library photo that comes from a post kit uses that kit's own copies: none is made in the library; a copy the
    kit has not made yet is made IN THE KIT, by the kit's own maker; the library's tile and big view of it are that
    kit's own bytes; a copy the library made of it before version 14 is left where it is, and read only when the
    kit has none;
  * a photo of an older shoot pointed into the library (and one copied into it by an earlier version) gets ONLY its
    520 tile up front (the library's own tag run included); its 1600 copy is made the first time it is opened big
    (GET /kit-photo size=l), exactly once, in the library's own folder for those (.kit/opened);
  * those big copies are kept within LIBRARY_BIG_MOST (2 GB; set small here by STUDIO_LIBRARY_BIG_MOST_FOR_TESTS):
    past it the ones opened longest ago are cleared first; only those copies, never a post kit's copy, a tile, a
    copy made before version 14, anything else in that folder or a link; never one being sent or opened in the last
    two minutes; a cleared one is made again when it is opened again;
  * a pointed photo on an unplugged drive still shows its 520, and opened big it is not made (the page falls back to
    the tile) while /library-data carries her plug-in line;
  * a photo taken out of the library still shows its tile (its kit's own);
  * nothing in any Photos folder or pointed folder changes (hashed before and after); everything run twice writes
    nothing new;
  * a PC (ASSISTANT_NO_SIPS=1, pictures.make_jpeg with Pillow): the same rule;
  * with --chrome, in a hidden Chrome: the library page opens a pointed photo big, its 1600 copy is made then, and
    the waiting line is gone once it is shown.

Pretend post kits, pretend drives (tests/fake_kit.py under /private/tmp, a scratch STUDIO_HOME and HOME,
STUDIO_DRIVES_FOR_TESTS, a page server on a scratch port, no windows); never the real ~/.studio, /Volumes, a real
drive or ports 8790-8792/8799. Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9,
standard library only (the PC part needs Pillow and says SKIP without it). A Mac (the pretend photos are drawn with
sips); anywhere else SKIP, exit 0.
"""
import argparse
import hashlib
import json
import os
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
import vault_core_check as core  # noqa: E402
import vault_points_check as vp  # noqa: E402

case, group, tree, A, B = core.case, core.group, core.tree, core.A, core.B
VQ = "kit=" + quote("My vault")


def skip(line):
    print("SKIP  " + line, flush=True)


def copies(d):
    """{file name: (size, time)} of a folder of small copies: what "writes nothing new" is measured by."""
    out = {}
    try:
        for f in os.listdir(d):
            st = (Path(d) / f).stat()
            out[f] = (st.st_size, st.st_mtime_ns)
    except OSError:
        pass
    return out


def edge(p):
    r = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(p)], capture_output=True, text=True)
    nums = [int(x.split()[-1]) for x in r.stdout.splitlines() if "pixel" in x]
    return max(nums) if nums else 0


def own_files(v, n, size, where=None):
    """The library's own copies of its photo number n at this size: in its .kit/previews, and (since version 14) its
    1600 copies made when opened, in .kit/opened. Names only."""
    out = []
    for d in (where,) if where else ("previews", "opened"):
        folder = v / ".kit" / d
        if folder.is_dir():
            out += [f for f in os.listdir(folder) if f.startswith(f"{n:04d}-{size}-") and f.endswith(".jpg")]
    return sorted(out)


def opened(v, n):
    got = own_files(v, n, 1600, "opened")
    return v / ".kit" / "opened" / got[0] if len(got) == 1 else None


def mods():
    import arrange
    import kit as kit_mod
    import vault
    return arrange, kit_mod, vault


def check_shoots(s):
    group("a shoot's photos: the library keeps no copy of its own")
    arrange, kit_mod, V = mods()
    v = s.vault()
    code, out = s.cmd("arrange.py", "previews", str(s.content / B))
    b_before = copies(s.content / B / ".kit" / "previews")
    case("(setting up) Other farm has made its own copies, as a post kit does", code == 0 and len(b_before) >= 18, (code, out[-200:], len(b_before)))
    s.note()
    got = arrange.make_previews(v)
    case("the library's copies: every photo there, none failed", got["failed"] == 0 and got["missing"] == 0 and got["of"] == len(s.rows()), got)
    case("not one copy of a shoot's photo is in the library's own folder", copies(v / ".kit" / "previews") == {}, sorted(copies(v / ".kit" / "previews"))[:4])
    rec = kit_mod.load_rec(v)
    ok, bad = 0, []
    for row in s.rows():
        home = s.content / row["kit"]
        theirs = next(x for x in arrange.sheet_rows(home) if x["n"] == row["src"])
        src = arrange.photo_path(v, rec, row)
        for size in (arrange.SIZES["s"], arrange.SIZES["l"]):
            p = arrange.preview_file(home, theirs, size, src)
            if p.is_file() and arrange.preview_file(v, row, size, src) == p and arrange.copy_to_serve(v, rec, row, size) == p:
                ok += 1
            else:
                bad.append((row["n"], size))
    case("every library photo's 520 and 1600 are its own post kit's, filed under its number there", not bad and ok == 2 * len(s.rows()), bad[:6])
    case("Fake beach's copies (not made yet) were made in Fake beach, by its own maker", len(copies(s.content / A / ".kit" / "previews")) >= 16)
    # A maker started in the background while the world was set up (the same kit's copies may have two makers at
    # once since version 14) can still be finishing a copy that is already there: its scratch file (a dot name)
    # stays only until it finds the copy made, then goes. That is waited for (up to 3 s); anything else, or a
    # scratch file still there after that, is a change.
    for _ in range(7):
        b_now = copies(s.content / B / ".kit" / "previews")
        if not any(f.startswith(".") for f in b_now):
            break
        time.sleep(0.5)
    real_before = {f: v for f, v in b_before.items() if not f.startswith(".")}
    case("Other farm's copies (made before) are used as they are: nothing new in its folder", b_now == real_before,
         [(f, b_before.get(f), b_now.get(f)) for f in sorted(set(b_now) | set(b_before)) if b_before.get(f) != b_now.get(f)][:6])
    s.only_own_copies("the library's copies")


def check_served(s):
    group("the library's tile and big view of a shoot's photo are that kit's own bytes")
    arrange, kit_mod, V = mods()
    v = s.vault()
    rec = kit_mod.load_rec(v)
    for row in (s.rows()[0], next(x for x in s.rows() if x["kit"] == B)):
        for size, tag in ((arrange.SIZES["s"], "s"), (arrange.SIZES["l"], "l")):
            code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={row['n']}&size={tag}")
            code2, _j, raw2 = s.http("GET", f"/kit-photo?kit={quote(row['kit'])}&n={row['src']}&size={tag}")
            f = arrange.copy_to_serve(s.content / row["kit"], kit_mod.load_rec(s.content / row["kit"]),
                                      next(x for x in arrange.sheet_rows(s.content / row["kit"]) if x["n"] == row["src"]), size)
            case(f"library photo {row['n']} ({row['kit'][11:]}), {size}: the same bytes as its post kit's own copy",
                 code == 200 and code2 == 200 and raw == raw2 == f.read_bytes(), (code, code2))
    case("... and still nothing in the library's own folder", copies(v / ".kit" / "previews") == {})
    code, j, _raw = s.http("GET", f"/arrange-state?{VQ}&page=carousel")
    want = {x["n"]: hashlib.sha1(f"{x['n']:04d}-520-{arrange._key(arrange.photo_path(v, rec, x))}.jpg".encode()).hexdigest()[:8] for x in s.rows()}
    got = {p["n"]: p["v"] for p in (j or {}).get("photos") or []}
    case("each photo's mark on the pages is what it was before version 14 (made from the library's own copy name)",
         code == 200 and got == want and all(p["have"] for p in j["photos"]), (code, [n for n in want if got.get(n) != want[n]][:4]))
    # a copy the library made BEFORE version 14 is left where it is, and is what is shown while the kit has none
    new = s.content / A / "Photos" / "beach-new.jpg"
    shutil.copyfile(sorted((s.content / A / "Photos").glob("beach-0*.jpg"))[-1], new)
    old = time.time() - 120
    os.utime(new, (old, old))
    s.cmd("kit.py", "sheet", str(s.content / A))
    V.relist(v, quick=True)
    row = next(x for x in s.rows() if x["kit"] == A and Path(x["file"]).name == "beach-new.jpg")
    legacy = v / ".kit" / "previews" / arrange.own_name(v, row, arrange.SIZES["s"], new)
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_bytes((s.content / A / ".kit" / "previews").joinpath(sorted(copies(s.content / A / ".kit" / "previews"))[0]).read_bytes())
    lb = legacy.read_bytes()
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={row['n']}&size=s")
    case("a photo whose kit has no copy yet: the library's copy from before version 14 is shown (nobody sees a gap)", code == 200 and raw == lb, code)
    s.note()
    arrange.make_previews(v)
    home_row = next(x for x in arrange.sheet_rows(s.content / A) if x["n"] == row["src"])
    mine = arrange.preview_file(s.content / A, home_row, arrange.SIZES["s"], new)
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={row['n']}&size=s")
    case("... the kit's own copy is then made in the kit, and that is what is shown", mine.is_file() and code == 200 and raw == mine.read_bytes(), (mine.is_file(), code))
    case("... and the copy from before version 14 is left where it was, byte for byte (never deleted, never moved)", legacy.is_file() and legacy.read_bytes() == lb)
    s.only_own_copies("a photo added to a shoot")
    return row


def check_older(s):
    group("an older shoot pointed into the library: its tile only, up front")
    arrange, kit_mod, V = mods()
    v = s.vault()
    src = s.put(s.kahuna / "Old shoot", {"IMG_1.jpg": s.pic("o1"), "IMG_2.jpg": s.pic("o2"), "IMG_3.jpg": s.pic("o3"), "IMG_4.jpg": s.pic("o4")})
    dragged = s.put(s.work / "dragged", {"copied-1.jpg": s.pic("d1")})
    res = V.add(v, dragged)                             # the way before v35: copied into the library's own Photos
    code, out = s.cmd("vault.py", "add", str(src))
    case("(setting up) four photos pointed at where they are, one copied in the old way", code == 0 and res.get("copied") == 1, (code, out[-200:], res))
    V.relist(v, quick=True)
    s.photos_before = {"A": tree(s.content / A / "Photos"), "B": tree(s.content / B / "Photos"), "old": tree(src), "dragged": tree(dragged)}
    arrange.make_previews(v)
    time.sleep(2.5)                                     # the add's own background run (arrange.start_previews) settles
    arrange.make_previews(v)
    pts = [x for x in s.rows() if x["kit"] == ""]
    case("(setting up) five rows of the library's own: four pointed, one copied", len(pts) == 5 and sum(1 for x in pts if x.get("pt")) == 4, pts)
    tiles = [n for n in (x["n"] for x in pts) if len(own_files(v, n, 520)) == 1]
    bigs = [n for n in (x["n"] for x in pts) if own_files(v, n, 1600)]
    case("each has its 520 tile in the library's own folder", len(tiles) == 5, (tiles, sorted(copies(v / ".kit" / "previews"))))
    case("... and NO 1600 copy (that waits until it is opened big)", bigs == [], bigs)
    code, out = s.cmd("photo_words.py", "job", str(v))
    case("the library's own tag run reads the tiles ...", code == 0, out[-300:])
    bigs = [x["n"] for x in pts if own_files(v, x["n"], 1600)]
    case("... and makes no 1600 copy either", bigs == [], bigs)
    s.src = src
    return pts


def check_open_big(s, pts):
    group("opened big: its 1600 copy is made then, exactly once, and kept")
    arrange, kit_mod, V = mods()
    v = s.vault()
    n = pts[0]["n"]
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={n}&size=l", timeout=120)
    made = own_files(v, n, 1600)
    f = opened(v, n)
    case("GET /kit-photo size=l: 200, a JPEG", code == 200 and raw[:2] == b"\xff\xd8", code)
    case("exactly one 1600 copy now, in the library's own folder for those (.kit/opened), and it is what was sent",
         len(made) == 1 and f is not None and raw == f.read_bytes(), made)
    case("... and nothing more in its .kit/previews than its tile", own_files(v, n, 1600, "previews") == [] and len(own_files(v, n, 520)) == 1)
    case("it is the big view (1600 on its long edge), not the tile", f is not None and edge(f) == 1600, f and edge(f))
    st = f.stat()
    code, _j, raw2 = s.http("GET", f"/kit-photo?{VQ}&n={n}&size=l")
    case("opened big again: the same bytes, still one copy, not made again", code == 200 and raw2 == raw and own_files(v, n, 1600) == made
         and f.stat().st_mtime_ns == st.st_mtime_ns)
    n2 = pts[1]["n"]
    got = []
    ts = [threading.Thread(target=lambda: got.append(s.http("GET", f"/kit-photo?{VQ}&n={n2}&size=l", timeout=120))) for _ in range(3)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    case("three opened big at the same moment: all 200, all the same bytes, one copy", len(got) == 3 and all(g[0] == 200 for g in got)
         and len({g[2] for g in got}) == 1 and len(own_files(v, n2, 1600)) == 1, ([g[0] for g in got], own_files(v, n2, 1600)))
    own = next(x for x in pts if not x.get("pt"))
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={own['n']}&size=l", timeout=120)
    case("a photo copied in by an earlier version: the same (one 1600 copy, made when opened big)", code == 200 and len(own_files(v, own["n"], 1600)) == 1)
    return n


def check_away(s, pts, opened):
    group("unplugged: the tile still shows, and opened big says plug it in")
    arrange, kit_mod, V = mods()
    v = s.vault()
    n3 = pts[2]["n"]
    _c, _j, tile = s.http("GET", f"/kit-photo?{VQ}&n={n3}&size=s")
    _c, _j, big = s.http("GET", f"/kit-photo?{VQ}&n={opened}&size=l")
    s.unplug()
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={n3}&size=s")
    case("its 520 tile is still served, the same bytes", code == 200 and raw == tile, code)
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={n3}&size=l")
    case("opened big: nothing to make it from, so no 1600 is made and the page falls back to the tile (404 for l)",
         code == 404 and own_files(v, n3, 1600) == [], (code, own_files(v, n3, 1600)))
    code, j, _raw = s.http("GET", "/library-data")
    told = next((p for p in (j or {}).get("photos") or [] if p.get("id") == "p%d" % n3), {})
    case("the library page is told her line for it: " + vp.AWAY, told.get("away") is True and (told.get("at") or {}).get("w") == vp.AWAY, told)
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={opened}&size=l")
    case("a photo opened big before it went: its 1600 copy is kept and still shown", code == 200 and raw == big, code)
    s.plug()


def check_out(s, row_from_kit):
    group("taken out of the library: its tile is still its kit's own")
    arrange, kit_mod, V = mods()
    v = s.vault()
    n = s.rows()[0]["n"]
    row = s.rows()[0]
    V.in_or_out(v, "photo", n, False)
    code, _j, raw = s.http("GET", f"/vault-out-photo?n={n}")
    home_row = next(x for x in arrange.sheet_rows(s.content / row["kit"]) if x["n"] == row["src"])
    f = arrange.copy_to_serve(s.content / row["kit"], kit_mod.load_rec(s.content / row["kit"]), home_row, arrange.SIZES["s"])
    case("GET /vault-out-photo: the kit's own 520 copy", code == 200 and f is not None and raw == f.read_bytes(), code)
    V.in_or_out(v, "photo", n, True)


def snapshot(s):
    out = {d: copies(p / ".kit" / "previews") for d, p in (("library", s.vault()), ("A", s.content / A), ("B", s.content / B))}
    # the opened copies: names and sizes (their own time is "when it was last opened", noted on purpose)
    out["opened"] = {k: v[0] for k, v in copies(s.vault() / ".kit" / "opened").items()}
    return out


def check_twice(s, pts):
    group("everything twice: nothing new is written")
    arrange, kit_mod, V = mods()
    v = s.vault()
    time.sleep(1.5)
    before = snapshot(s)
    arrange.make_previews(v)
    code, out = s.cmd("arrange.py", "previews", str(v))
    for row in s.rows():
        s.http("GET", f"/kit-photo?{VQ}&n={row['n']}&size=s")
        if row["kit"] != "" or own_files(v, row["n"], 1600):
            s.http("GET", f"/kit-photo?{VQ}&n={row['n']}&size=l")
    s.cmd("photo_words.py", "job", str(v))
    s.http("GET", "/library-data")
    time.sleep(2.5)
    case("every folder of small copies is what it was (names, sizes and times)", snapshot(s) == before and code == 0,
         {k: sorted(set(snapshot(s)[k]) ^ set(before[k]))[:4] for k in before})
    now = {"A": tree(s.content / A / "Photos"), "B": tree(s.content / B / "Photos"), "old": tree(s.src), "dragged": tree(s.work / "dragged")}
    case("every Photos folder and every pointed folder is byte for byte what it was", now == s.photos_before,
         [k for k in now if now[k] != s.photos_before.get(k)])


def check_limit(s):
    group("the library's big copies stay within LIBRARY_BIG_MOST: the ones opened longest ago go first")
    arrange, kit_mod, V = mods()
    v = s.vault()
    case("the limit is 2 GB, in one place (arrange.LIBRARY_BIG_MOST)", arrange.LIBRARY_BIG_MOST == 2 * 1024 ** 3)
    src = s.put(s.kahuna / "Limit shoot", {f"L_{i}.jpg": s.pic("lim%d" % i) for i in range(1, 6)})
    code, out = s.cmd("vault.py", "add", str(src))
    V.relist(v, quick=True)
    time.sleep(2.5)
    arrange.make_previews(v)
    by = {Path(x["file"]).name: x for x in s.rows() if x.get("pt")}
    rows = [by.get(f"L_{i}.jpg") for i in range(1, 6)]
    case("(setting up) five more photos pointed at, tiles only", code == 0 and all(rows) and all(len(own_files(v, r["n"], 520)) == 1 and not own_files(v, r["n"], 1600) for r in rows),
         (code, out[-200:]))
    if not all(rows):
        return
    rec = kit_mod.load_rec(v)

    def big(r):
        return arrange.big_copy(v, kit_mod.load_rec(v), r, arrange.SIZES["l"])

    def age(r, secs):
        f = opened(v, r["n"])
        if f is not None:
            t = time.time() - secs
            os.utime(f, (t, t))

    od = v / ".kit" / "opened"

    def others():
        """The library's other opened copies (from the checks before): kept fresh, so they are never the ones cleared
        here, and counted in every limit."""
        got, now = 0, time.time()
        for f in od.glob("[0-9]*-1600-*.jpg"):
            if not f.is_symlink() and f.name not in {opened(v, r["n"]).name for r in rows if opened(v, r["n"])}:
                os.utime(f, (now, now))
                got += f.stat().st_size
        return got

    def kit_copy_bytes():
        return sorted((s.content / A / ".kit" / "previews").glob("*-1600-*.jpg"))[0].read_bytes()
    for r in rows[:4]:
        big(r)
    sizes = {i: opened(v, rows[i]["n"]).stat().st_size for i in range(4)}
    first_bytes = opened(v, rows[0]["n"]).read_bytes()
    # what must never be cleared: a post kit's own copies, the library's tiles, a 1600 the library made of a photo of
    # its own before version 14 (in .kit/previews), anything else in that folder, a link in it
    own_row = next(x for x in s.rows() if x["kit"] == "" and not x.get("pt"))
    legacy = v / ".kit" / "previews" / arrange.own_name(v, own_row, 1600, arrange.photo_path(v, rec, own_row))
    if not legacy.is_file():                            # as an earlier version left it (made up front, before version 14)
        legacy.write_bytes(kit_copy_bytes())
    old_l = time.time() - 9000
    os.utime(legacy, (old_l, old_l))
    stray = {od / "notes.txt": b"theirs?", od / "keep-me.jpg": b"\xff\xd8 not ours", od / "0001-1600-abcdef-1-1.jpg.part": b"x"}
    for f, b in stray.items():
        f.write_bytes(b)
    kit_copy = sorted((s.content / A / ".kit" / "previews").glob("*-1600-*.jpg"))[0]
    link = od / ("%04d-1600-abcdef-9-9.jpg" % 9999)
    try:
        os.symlink(kit_copy, link)
    except OSError:
        link = None
    old = time.time() - 5000
    for f in list(stray) + [link] if link else list(stray):
        os.utime(f, (old, old), follow_symlinks=False)
    keep_before = {"A": copies(s.content / A / ".kit" / "previews"), "B": copies(s.content / B / ".kit" / "previews"),
                   "previews": copies(v / ".kit" / "previews"), "kit copy": hashlib.sha256(kit_copy.read_bytes()).hexdigest()}

    # round 1: four made; the 4th made again past a limit that fits three: the one opened longest ago goes
    opened(v, rows[3]["n"]).unlink()                    # (the test's own setting up: the 4th is to be made again)
    age(rows[0], 1000), age(rows[1], 900), age(rows[2], 800)
    os.environ[arrange.LIBRARY_BIG_MOST_FOR_TESTS] = str(sizes[1] + sizes[2] + sizes[3] + others())
    f4 = big(rows[3])
    case("opened past the limit: the one opened longest ago is cleared, and only it", f4 is not None and f4.is_file()
         and opened(v, rows[0]["n"]) is None and all(opened(v, rows[i]["n"]) is not None for i in (1, 2, 3)),
         [own_files(v, r["n"], 1600) for r in rows[:4]])
    case("... what is left is within the limit", sum(f.stat().st_size for f in od.glob("[0-9]*-1600-*.jpg") if not f.is_symlink()) <= int(os.environ[arrange.LIBRARY_BIG_MOST_FOR_TESTS]))

    # round 2: one being sent right now is never cleared, though it is the oldest
    f2 = opened(v, rows[1]["n"])
    age(rows[1], 900), age(rows[2], 800), age(rows[3], 700)
    held = arrange.taking_up_opened(v, f2)
    t_noted = f2.stat().st_mtime
    age(rows[1], 900)       # as if noted long ago: only its being sent right now may keep it
    os.environ[arrange.LIBRARY_BIG_MOST_FOR_TESTS] = str(sizes[0] + sizes[3] + others())
    f1 = big(rows[0])
    case("a cleared one opened again is made again, the same picture", f1 is not None and f1.read_bytes() == first_bytes)
    case("one being sent at that moment is kept though it was opened longest ago; the next oldest go instead",
         held and f2.is_file() and opened(v, rows[2]["n"]) is None and opened(v, rows[3]["n"]) is None and opened(v, rows[0]["n"]) is not None,
         [own_files(v, r["n"], 1600) for r in rows[:4]])
    case("taking it up to send noted it as opened now (its own time moved on)", time.time() - t_noted < 30, time.time() - t_noted)
    arrange.done_with_opened(v, f2)
    case("... and let go of once sent", str(f2) not in arrange._SERVING)
    arrange.taking_up_opened(v, f2)
    arrange.done_with_opened(v, f2)
    t_again = f2.stat().st_mtime
    arrange.taking_up_opened(v, f2)
    arrange.done_with_opened(v, f2)
    case("taken up again within the minute: not noted again (its time is as it was)", f2.stat().st_mtime == t_again and time.time() - t_again < 30)

    # round 3: one opened in the last two minutes (another program may be sending it) is never cleared
    age(rows[0], 1000)
    others()
    os.environ[arrange.LIBRARY_BIG_MOST_FOR_TESTS] = "1"
    f3 = big(rows[2])
    case("a limit nothing fits under: the one opened in the last two minutes and the one just made stay; the old one goes",
         f3 is not None and f3.is_file() and f2.is_file() and opened(v, rows[0]["n"]) is None, [own_files(v, r["n"], 1600) for r in rows[:4]])

    case("nothing else in that folder was cleared (a file of another name, a scratch file, a link)",
         all(f.is_file() and f.read_bytes() == b for f, b in stray.items()) and (link is None or os.path.islink(link)))
    case("... and the link's own file, a post kit's copy, is byte for byte what it was",
         hashlib.sha256(kit_copy.read_bytes()).hexdigest() == keep_before["kit copy"])
    case("every post kit's own copies and the library's tiles (and its copies from before version 14) are as they were",
         copies(s.content / A / ".kit" / "previews") == keep_before["A"] and copies(s.content / B / ".kit" / "previews") == keep_before["B"]
         and copies(v / ".kit" / "previews") == keep_before["previews"])
    for f in list(stray) + ([link] if link is not None else []):
        try:
            f.unlink()                                  # the test's own stray files (gone already when a check above failed)
        except OSError:
            pass

    # through the page server: opened big past the limit, the oldest goes and a cleared one is made again
    s.stop()
    for r in rows[:4]:
        age(r, 3000)
    s.env[arrange.LIBRARY_BIG_MOST_FOR_TESTS] = str(max(sizes.values()) + 10 + others())
    s.start()
    code, _j, raw = s.http("GET", f"/kit-photo?{VQ}&n={rows[4]['n']}&size=l", timeout=120)
    case("GET size=l past the limit: 200, and every older opened copy of the library's is cleared",
         code == 200 and opened(v, rows[4]["n"]) is not None and all(opened(v, r["n"]) is None for r in rows[:4]),
         (code, [own_files(v, r["n"], 1600) for r in rows]))
    age(rows[4], 3000)
    others()
    code, _j, raw0 = s.http("GET", f"/kit-photo?{VQ}&n={rows[0]['n']}&size=l", timeout=120)
    case("opened again after it was cleared: made again with the page's same request, the same picture",
         code == 200 and raw0 == first_bytes and opened(v, rows[0]["n"]) is not None and opened(v, rows[4]["n"]) is None, code)
    code, _j, rawk = s.http("GET", f"/kit-photo?{VQ}&n={s.rows()[0]['n']}&size=l")
    case("a shoot's photo opened big from the library: its post kit's own copy, never counted or cleared",
         code == 200 and copies(s.content / A / ".kit" / "previews") == keep_before["A"])
    s.stop()
    s.env.pop(arrange.LIBRARY_BIG_MOST_FOR_TESTS, None)
    os.environ.pop(arrange.LIBRARY_BIG_MOST_FOR_TESTS, None)

    # cleared between being found and being sent (another request's clearing at that very moment): made again, sent
    import io
    from urllib.parse import parse_qs

    class Asked:
        headers = {}

        def __init__(self):
            self.code, self.wfile = None, io.BytesIO()

        def send_error(self, code):
            self.code = code

        def send_response(self, code):
            self.code = code

        def send_header(self, *_a):
            pass

        def end_headers(self):
            pass

    r3 = rows[3]
    gone = arrange.opened_dir(v) / arrange.own_name(v, r3, arrange.SIZES["l"], arrange.photo_path(v, kit_mod.load_rec(v), r3))
    real, calls = arrange.copy_to_serve, []
    was_gone = not gone.exists()

    def found_then_cleared(kit, rec, row, size):
        calls.append(1)
        return gone if len(calls) == 1 else real(kit, rec, row, size)
    arrange.copy_to_serve = found_then_cleared
    try:
        h = Asked()
        arrange._get_photo(h, parse_qs(f"{VQ}&n={r3['n']}&size=l"))
    finally:
        arrange.copy_to_serve = real
    case("found, then cleared before it was sent: made again at once and sent (200), and it is there now",
         was_gone and h.code == 200 and h.wfile.getvalue()[:2] == b"\xff\xd8" and opened(v, r3["n"]) is not None,
         (h.code, own_files(v, r3["n"], 1600)))
    s.start()


def check_pc(s):
    group("a PC (pictures.make_jpeg, Pillow): the same rule")
    try:
        import PIL
    except ImportError:
        skip("a PC's way: Pillow is not in this Python (" + sys.executable + ")")
        return
    arrange, kit_mod, V = mods()
    v = s.vault()
    # the scratch HOME hides a Pillow kept in the user's own site folder, so this run is told where it is
    env = dict(s.env, ASSISTANT_NO_SIPS="1", PYTHONPATH=os.pathsep.join(x for x in (str(Path(PIL.__file__).parent.parent), s.env.get("PYTHONPATH")) if x))
    pc = s.put(s.kahuna / "PC shoot", {"PC_1.jpg": s.pic("p1"), "PC_2.jpg": s.pic("p2")})
    before = snapshot(s)
    code, out = s.cmd("vault.py", "add", str(pc), env=env)
    body = ("import json, sys; sys.path.insert(0, %r)\n"
            "import arrange, kit as k, vault as V\n"
            "v = V.find(); arrange.make_previews(v)\n"
            "rows = [x for x in arrange.sheet_rows(v) if x.get('pt') and 'PC_' in x['file']]\n"
            "print(json.dumps([x['n'] for x in rows]))\n") % str(s.scripts)
    r = subprocess.run([sys.executable, "-c", body], capture_output=True, text=True, env=env, timeout=300)
    time.sleep(2.5)
    try:
        ns = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        ns = []
    case("(setting up) two photos pointed at, on a PC's way", code == 0 and len(ns) == 2, (code, out[-200:], r.stderr[-300:]))
    case("each has its 520 tile, made by pictures.make_jpeg, and no 1600 copy", ns and all(len(own_files(v, n, 520)) == 1 and not own_files(v, n, 1600) for n in ns),
         [(n, own_files(v, n, 520), own_files(v, n, 1600)) for n in ns])
    after = snapshot(s)
    case("... and not one copy more in either shoot's post kit", after["A"] == before["A"] and after["B"] == before["B"])
    body2 = ("import json, sys; sys.path.insert(0, %r)\n"
             "import arrange, kit as k, vault as V\n"
             "v = V.find(); rows = {x['n']: x for x in arrange.sheet_rows(v)}\n"
             "a = arrange.big_copy(v, k.load_rec(v), rows[%d], arrange.SIZES['l'])\n"
             "b = arrange.big_copy(v, k.load_rec(v), rows[%d], arrange.SIZES['l'])\n"
             "print(json.dumps([str(a), str(b)]))\n") % (str(s.scripts), ns[0] if ns else 0, ns[0] if ns else 0)
    r = subprocess.run([sys.executable, "-c", body2], capture_output=True, text=True, env=env, timeout=300) if ns else None
    got = own_files(v, ns[0], 1600) if ns else []
    case("opened big on a PC: exactly one 1600 copy, the same one the second time", r is not None and r.returncode == 0 and len(got) == 1
         and len(set(json.loads(r.stdout.strip().splitlines()[-1]))) == 1, (got, r and r.stderr[-300:]))


def check_browser(s, pts):
    group("the library page in a hidden Chrome: opened big, made then")
    import chrome_drive
    v = s.vault()
    n = pts[3]["n"]
    case("(setting up) not opened big yet", own_files(v, n, 1600) == [])
    with chrome_drive.Chrome(work=str(s.work), size=(1100, 900)) as c:
        c.open("http://127.0.0.1:%d/library" % s.port)
        c.wait_for("!!document.getElementById('tPhotos')", 30)
        c.click("#tPhotos")
        c.wait_for("!!document.querySelector('#grid .t[data-id=\"p%d\"]')" % n, 30)
        c.click('#grid .t[data-id="p%d"]' % n)
        ok = c.wait_for("(() => { const i = document.querySelector('#vmedia img'); return !!(i && i.complete && i.naturalWidth > 0 && i.src.indexOf('size=l') > 0); })()", 60)
        dims = c.js("(() => { const i = document.querySelector('#vmedia img'); return i ? [i.naturalWidth, i.naturalHeight] : null; })()")
        case("the big view shows the 1600 copy (its long edge 1600), asked for with size=l", ok and dims and max(dims) == 1600, dims)
        case("... made in the library's own folder just then, once", len(own_files(v, n, 1600)) == 1, own_files(v, n, 1600))
        time.sleep(0.6)
        note = c.text("#vnote")
        case("the waiting line is not left under it once it is shown", "Getting this photo ready" not in note, note)


def check_two_makers(s):
    group("two makers finishing the same copy at once: the first one's is never written over")
    arrange, kit_mod, V = mods()
    v = s.vault()
    kA = s.content / A
    rowA = arrange.sheet_rows(kA)[1]
    lrow = next(x for x in arrange.sheet_rows(v) if x.get("kit") == A and x.get("src") == rowA["n"])
    src = arrange.photo_path(kA, kit_mod.load_rec(kA), rowA)
    t0 = time.time() + 9
    os.utime(src, (t0, t0))             # "exported again" (a scratch test photo): no copy of it as it is now yet
    dst = arrange.preview_file(kA, rowA, 1600, src)
    case("(setting up) the library's copy of it is the kit's own, not made yet", not dst.exists()
         and arrange.preview_file(v, lrow, 1600, arrange.photo_path(v, kit_mod.load_rec(v), lrow)) == dst)
    bar = threading.Barrier(2)
    tc = arrange.this_computer
    real = {"replace": tc.replace, "rename_new": tc.rename_new}
    placed = []

    def held(name):
        def place(a, b, *more):
            try:
                bar.wait(20)            # both makers reach the last step together
            except threading.BrokenBarrierError:
                pass
            got = real[name](a, b, *more)
            try:
                placed.append(os.stat(b).st_ino)
            except OSError:
                pass
            return got
        return place

    tc.replace, tc.rename_new = held("replace"), held("rename_new")
    res = {}
    try:
        t1 = threading.Thread(target=lambda: res.__setitem__("kit", arrange.make_one(kA, rowA, 1600, src=src)))
        t2 = threading.Thread(target=lambda: res.__setitem__("library", arrange.make_one(v, lrow, 1600)))
        t1.start(); t2.start(); t1.join(60); t2.join(60)
    finally:
        tc.replace, tc.rename_new = real["replace"], real["rename_new"]
    case("one maker made it, the other found it made (never two 'made')", sorted(res.values()) == ["made", "there"], res)
    case("the copy is the one file the first maker placed: never written over", dst.is_file() and len(set(placed)) == 1
         and os.stat(dst).st_ino == placed[0], placed)
    left = [f for f in os.listdir(dst.parent) if f.startswith(".")]
    case("neither maker's scratch copy is left behind", not left, left)


def check_stale_row(s):
    group("a kit renamed by hand and a new one under its old name: nothing is filed under another photo's number")
    arrange, kit_mod, V = mods()
    import vault_page
    v = s.vault()
    rows = [x for x in arrange.sheet_rows(v) if x.get("kit") == A]
    by_src = {x["src"]: x for x in rows}
    # one photo taken out of the library first (its tile is shown from its kit's own copy)
    out_row = by_src[sorted(by_src)[1]]       # its number in the new kit below will be another photo
    V.in_or_out(v, "photo", out_row["n"], False)
    V.relist(v, quick=True)
    os.rename(s.content / A, s.content / (A + " (renamed by hand)"))
    s.fake(s.target, "Fake beach", 8)
    kA2 = s.content / A
    (kA2 / "Photos" / "beach-001.jpg").unlink()             # the new kit's numbers fall on other photos
    for x in ("sheet.json", "sheet.prev.json"):
        if (kA2 / ".kit" / x).exists():
            (kA2 / ".kit" / x).unlink()
    code, out = s.cmd("kit.py", "sheet", str(kA2))
    got2 = arrange.make_previews(kA2)       # the new kit's own copies, all made before anything is measured
    code2, out2 = (0 if got2.get("failed", 0) == 0 else 1), str(got2)
    theirs = {x["n"]: x for x in arrange.sheet_rows(kA2)}
    stale = [r for r in rows if r["src"] in theirs and arrange.photo_name(theirs[r["src"]]) != arrange.photo_name(r) and r is not out_row]
    case("(setting up) the new kit under the old name has made its own copies, and its numbers are other photos",
         code == 0 and code2 == 0 and stale and out_row["src"] in theirs
         and arrange.photo_name(theirs[out_row["src"]]) != arrange.photo_name(out_row), (out[-200:], out2[-200:], len(stale)))
    if not stale:
        return
    rec = kit_mod.load_rec(v)
    row = next((r for r in stale if arrange.photo_path(v, rec, r) is not None), stale[0])   # one whose file is still there by name
    before = set(os.listdir(arrange.previews_dir(kA2)))
    got = arrange.make_one(v, row, arrange.SIZES["s"])
    # (the new kit's own run may still be making its own copies meanwhile: those are its own photos, rightly)
    wrong = sorted(f for f in set(os.listdir(arrange.previews_dir(kA2))) - before
                   if f.startswith("%04d-" % row["src"]) and ("-%s-" % arrange._name6(arrange.photo_name(theirs[row["src"]]))) not in f)
    case("nothing is filed in the new kit under its number %d that is not its own photo %d" % (row["src"], row["src"]), not wrong, wrong)
    home, _r = arrange.copy_home(v, row)
    mine = own_files(v, row["n"], arrange.SIZES["s"], "previews")
    case("its copy is the library's own, under the library's number, as before version 14", home == v and got in ("made", "there") and mine, (str(home), got, mine))
    f = vault_page.out_photo_file(v, str(out_row["n"]))
    want = arrange._name6(arrange.photo_name(out_row))
    case("a photo taken out shows only a copy that carries its own name (never the new kit's photo under that number)",
         f is None or ("-%s-" % want) in f.name, f and f.name)
    V.in_or_out(v, "photo", out_row["n"], True)


def waited(c, cond, secs):
    """chrome_drive's wait_for, as True or False (never a crash on running out of time)."""
    import chrome_drive
    try:
        return bool(c.wait_for(cond, secs))
    except chrome_drive.Timeout:
        return False


def check_reel_big_view(s):
    group("the reel page's big view: the waiting line while the big copy comes, the tile when it can't")
    arrange, kit_mod, V = mods()
    import chrome_drive
    k = s.content / B
    rows = arrange.sheet_rows(k)
    n_slow, n_gone = rows[2]["n"], rows[3]["n"]
    src = arrange.photo_path(k, kit_mod.load_rec(k), rows[3])
    gone = arrange.preview_file(k, rows[3], 1600, src)
    aside = s.work / "set-aside-for-the-test"
    aside.mkdir(exist_ok=True)
    os.rename(gone, aside / gone.name)  # this test's own scratch copy, moved aside: its big copy "can't be had"
    try:
        with chrome_drive.Chrome(work=str(s.work), size=(1100, 900)) as c:
            c.open("http://127.0.0.1:%d/reel.html?kit=%s&kind=photos" % (s.port, quote(B)))
            waited(c, "document.querySelectorAll('#all .pick img').length > 4", 60)
            c.cdp("Network.enable")
            c.cdp("Network.setCacheDisabled", {"cacheDisabled": True})
            c.cdp("Network.emulateNetworkConditions", {"offline": False, "latency": 1800, "downloadThroughput": -1, "uploadThroughput": -1})
            c.js("document.querySelector(\"#all .pick[data-n='%d'] .zoom\").click()" % n_slow)
            time.sleep(0.9)
            say = c.text("#lbsay")
            case("a slow big copy: \"Getting this photo ready...\" under it after a moment", "Getting this photo ready" in say, say)
            ok = waited(c, "document.getElementById('lbimg').complete && document.getElementById('lbimg').naturalWidth > 0", 30)
            time.sleep(0.3)
            case("... and gone once the photo is shown", ok and c.text("#lbsay") == "", c.text("#lbsay"))
            c.cdp("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
            c.js("document.getElementById('lb').click()")
            c.js("document.querySelector(\"#all .pick[data-n='%d'] .zoom\").click()" % n_gone)
            ok = waited(c, "(() => { const i = document.getElementById('lbimg'); return i.getAttribute('src').indexOf('size=s') > 0 && i.complete && i.naturalWidth > 0; })()", 30)
            case("a big copy that can't be had: the tile is shown instead of nothing, with no line left", ok and c.text("#lbsay") == "",
                 c.js("document.getElementById('lbimg').getAttribute('src')"))
    finally:
        os.rename(aside / gone.name, gone)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9701)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="also the library page itself, in a hidden Chrome")
    ap.add_argument("--scripts", help="another copy of the scripts folder to test (for taking a fix out and seeing its check fail)")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799) or 8790 <= a.port < 8800:
        print("STOP: that port is near the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-library-copies-", dir="/private/tmp")).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    scripts = Path(a.scripts).resolve() if a.scripts else core.SCRIPTS
    work.mkdir(parents=True, exist_ok=True)
    (work / "home").mkdir(exist_ok=True)
    table = work / "pretend-words.json"
    os.environ.update(STUDIO_HOME=str(work / "one" / "studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", HOME=str(work / "home"),
                      STUDIO_DRIVES_FOR_TESTS=str(work / "drives.json"), STUDIO_CLOUD_FOR_TESTS=str(work / "cloud.json"),
                      STUDIO_PICK_FOLDER_FOR_TESTS=str(work / "nothing picked"), PHOTO_WORDS_PRETEND=str(table),
                      FACES_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain")
    sys.path.insert(0, str(scripts))
    s = vp.World(work, a.port, scripts)
    s.env.update({k: os.environ[k] for k in ("STUDIO_DRIVES_FOR_TESTS", "STUDIO_CLOUD_FOR_TESTS", "STUDIO_PICK_FOLDER_FOR_TESTS",
                                             "PHOTO_WORDS_PRETEND", "FACES_PRETEND", "STUDIO_FIRST_DESIGN_FOR_TESTS")})
    s.kahuna.mkdir(parents=True)
    s.write_cloud()
    try:
        s.fake(s.target, "Fake beach", 8)
        s.fake(s.target, "Other farm", 9)
        table.write_text(json.dumps({}), encoding="utf-8")
        s.write_drives()
        code, out = s.cmd("vault.py", "ensure")
        if code != 0:
            raise RuntimeError("vault.py ensure: " + out[-300:])
        case("this run is on a scratch home and pretend drives", str(s.studio).startswith(str(work)) and os.environ["STUDIO_DRIVES_FOR_TESTS"].startswith(str(work)))
        check_shoots(s)
        s.start()
        case("the page server is on this test's own port (%d)" % s.port, s.port not in (8790, 8791, 8792, 8799))
        row = check_served(s)
        pts = check_older(s)
        opened = check_open_big(s, pts)
        check_away(s, pts, opened)
        check_out(s, row)
        check_twice(s, pts)
        check_limit(s)
        check_pc(s)
        check_two_makers(s)
        if a.chrome:
            import chrome_drive
            if chrome_drive.find_chrome():
                check_browser(s, pts)
                check_reel_big_view(s)
            else:
                skip("the page in a browser: no Chrome on this computer")
        else:
            skip("the page in a browser: run with --chrome (under the one-Chrome-at-a-time lock and tests/guard.py 3000)")
        check_stale_row(s)          # last: it renames a post kit by hand
    finally:
        s.stop()
        if not a.work and not core.FAILED:
            shutil.rmtree(work, ignore_errors=True)
    print(f"\n{core.COUNT[0] - len(core.FAILED)} of {core.COUNT[0]} passed" + (f"; FAILED: {len(core.FAILED)}" if core.FAILED else ""))
    for f in core.FAILED:
        print("  FAILED: " + f)
    return 1 if core.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
