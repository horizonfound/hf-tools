#!/usr/bin/env python3
"""Nicole's v36, the designers (Lane D): Your logo beside Brand colors, the Add stories window laid out like the
carousel's, the standing Single posts kit's empty design with From your library under its tray, the vault tray with no
empty "Added to my vault", and the magnifying glass by name.

    python3 tests/design_v36_check.py rules                    (no browser: the Assistant's own rules and routes)
    python3 tests/design_v36_check.py page  [--port 9960]      (a hidden Chrome: the logo end to end, the stories window, the single post)
    python3 tests/design_v36_check.py vault [--port 9960]      (a hidden Chrome: the vault tray)
    python3 tests/design_v36_check.py all   [--port 9960]

The parts with a hidden Chrome run under the guard, one at a time on the whole Mac:
    /usr/bin/lockf -t 5400 <lock> python3 tests/guard.py 3000 python3 tests/design_v36_check.py all

Everything is on pretend post kits it makes itself (tests/fake_kit.py, under /private/tmp; a scratch STUDIO_HOME;
never the real ~/.studio, no drive, never ports 8790 to 8792 or 8799; STUDIO_NO_WINDOWS_FOR_TESTS, so no window is
ever shown). Lane L's library_page is a STAND-IN written by this test (section_html, is_standing), so the contract is
tried without Lane L's file. Pillow, where it is (python3), reads the saved slides; Apple's Python runs everything but
the pixel comparison.

Part `rules`:
  * a logo block: taken, refused with a bad id, too small, off the strip; a template keeps it where it is, with no
    slot and no photo taken out; the frames in fill order leave it out; a design is never unreadable because its logo's
    file went;
  * /design-logo: a whole PNG of the said size is kept under a name only the Assistant makes, listed, never written
    over; not a PNG, the wrong size, over 2 MB, a seventh logo: refused in plain words and nothing written; x keeps the
    file under logos_removed and Put it back puts it back; brand.prev.json is kept; a second x writes nothing; the file
    is served by id only; the POST is behind the same-page-only guard;
  * the stories window's lists: Start with (Editorial borders), Single stories in her order, Starter templates (The full
    story, Collage story, Sneak peek), the retired sets still layouts a design may hold;
  * the standing kit: an empty list is a stop for every other kit and not for it; the state, new_design, a save and
    + Add photos with no photo on its list; the glass by name.

Part `page` (a hidden Chrome): the carousel designer and the stories designer: Your logo right after Brand colors, none
yet; a logo added from a file made on the page; a click puts it centered a third wide on the slide; drag and a corner;
Undo; x and Put it back; Fill leaves it; a template leaves it; Save slides draws it where the screen showed it (the
pixels of the saved slide against the screen, as the save part measures words); a logo that can't be read stops a save
in plain words. The Add stories window in her order. A single post's tray counts its own photos; the standing kit's
empty design opens, with From your library under the tray (the stand-in), and takes the photos with no reload.

Part `vault` (three pretend shoots and the vault, as tests/vault_reel_check.py makes them): no "Added to my vault" while
nothing was added straight to the vault; the group once something is.

Python 3.9, standard library only (Pillow only where it is).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
TMP = "/private/tmp" if os.path.isdir("/private/tmp") else None
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402
from vault_core_check import case, group  # noqa: E402

NEVER = {8790, 8791, 8792, 8799, 8765}
W, H = 1080, 1350
SW_, SH_ = 1080, 1920
try:
    from PIL import Image
except ImportError:                     # Apple's own Python: everything but the pixel comparison
    Image = None


def skip(line):
    print("SKIP  " + line, flush=True)


def finish():
    n, bad = core.COUNT[0], core.FAILED
    print(f"\n{n - len(bad)} of {n} passed" + (f"; FAILED: {len(bad)}" if bad else ""))
    for f in bad:
        print("  FAILED: " + f)
    return 1 if bad else 0


def wait(fn, seconds=30, every=0.3):
    end = time.time() + seconds
    got = None
    while time.time() < end:
        got = fn()
        if got:
            return got
        time.sleep(every)
    return got


# ---------- a PNG drawn here, in plain Python: see-through, with a red square in its middle ----------

def png_bytes(w, h, square=0.5, color=(220, 30, 30)):
    """A w by h RGBA PNG: see-through everywhere but a red square `square` of the width, in the middle."""
    rows = []
    x0, x1 = int(w * (1 - square) / 2), int(w * (1 + square) / 2)
    y0, y1 = int(h * (1 - square) / 2), int(h * (1 + square) / 2)
    for y in range(h):
        row = bytearray(b"\x00")
        for x in range(w):
            if x0 <= x < x1 and y0 <= y < y1:
                row += bytes(color) + b"\xff"
            else:
                row += b"\x00\x00\x00\x00"
        rows.append(bytes(row))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def data_url(raw):
    import base64
    return "data:image/png;base64," + base64.b64encode(raw).decode()


# ---------- Lane L's stand-in: the contract only (library_page.section_html, is_standing) ----------

STAND_IN = '''#!/usr/bin/env python3
"""A STAND-IN for Lane L's library_page, written by tests/design_v36_check.py: the contract's two functions only."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


def is_standing(kit_folder):
    import single_posts
    return single_posts.is_standing_name(kit_folder)


def section_html(kit_folder, piece, kind):
    return ("<section id='from-library' data-piece='" + piece + "' data-kind='" + kind + "'><h2>From your library</h2>"
            "<p class='hint'>STAND-IN " + json.dumps(kit_folder) + "</p></section>")
'''


def stand_in_dir(work):
    d = Path(work) / "stand-in"
    d.mkdir(exist_ok=True)
    (d / "library_page.py").write_text(STAND_IN, encoding="utf-8")
    return d


def with_path(env, d):
    env = dict(env)
    env["PYTHONPATH"] = str(d) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


# ====================== part `rules` ======================

def part_rules(port):
    work = Path(tempfile.mkdtemp(prefix="hf-v36d-rules-", dir=TMP))
    studio = work / "studio"
    os.environ["STUDIO_HOME"] = str(studio)
    os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    sys.path.insert(0, str(SCRIPTS))
    import design
    import design_page
    import look
    try:
        group("a logo block, in the Assistant's own check")
        lid = "lg" + "0123456789ab"
        logo = {"id": 3, "type": "logo", "logo": lid, "x": 300, "y": 400, "w": 345.6, "h": 200}
        frame = {"id": 1, "n": None, "x": 0, "y": 0, "w": W, "h": H}
        text = {"id": 2, "type": "text", "text": "Hi", "font": "Inter", "size": 60, "color": "#000000", "x": 100, "y": 100, "w": 400, "h": 80}
        st = {"slides": 2, "bg": "#ffffff", "blocks": [frame, text, logo]}
        clean, why = design.validate_state(st, template=True)
        case("a layout with a frame, words and a logo is taken; the logo keeps only its id and its box", why is None and clean["blocks"][2] == {"id": 3, "type": "logo", "logo": lid, "x": 300, "y": 400, "w": 345.6, "h": 200}, (why, clean and clean["blocks"][2]))
        case("...and it is taken on a story too", design.validate_state({"slides": 1, "bg": "#ffffff", "blocks": [dict(logo, y=1500)]}, kind="stories")[1] is None)
        for bad, what in ((dict(logo, logo="../x"), "a path for an id"), (dict(logo, logo="lg0123"), "a short id"), (dict(logo, logo=7), "a number"),
                          (dict(logo, w=10), "a box under 20 px"), (dict(logo, x=-5000), "a box off the strip"), (dict(logo, x="3"), "x as text")):
            case("refused: " + what, design.validate_state({"slides": 2, "bg": "#ffffff", "blocks": [bad]})[0] is None)
        case("a design whose logo's FILE is gone is still a design (the page says it can't be read; nothing is lost)", design.validate_state({"slides": 1, "bg": "#ffffff", "blocks": [logo]})[0] is not None)
        tpl = design.to_template({"slides": 2, "bg": "#ffffff", "blocks": [dict(frame, n=5, ox=0.3, oy=0.3, zoom=2), logo]})
        case("a template keeps the logo where it is: no slot, no photo taken out, while the frame beside it is emptied and numbered",
             tpl["blocks"][1] == dict(logo, id=2) and tpl["blocks"][0]["n"] is None and tpl["blocks"][0]["slot"] == 1 and "slot" not in tpl["blocks"][1], tpl)
        case("the frames in fill order leave the logo out", [b["id"] for b in design._frames_in_order(st)] == [1])
        case("the kinds of block that are not frames are named in one place", design.NOT_FRAMES == ("text", "logo"))

        group("the logos: kept once, for every shoot")
        raw = png_bytes(400, 300)
        case("a whole PNG is read for its size", design._png_whole(raw) == (400, 300))
        case("a PNG cut short, or with its end missing, is not whole", design._png_whole(raw[:-5]) is None and design._png_whole(raw[:60]) is None)
        case("not a PNG at all", design._png_whole(b"\xff\xd8\xff" + raw[3:]) is None)
        case("one over 1600 px is not taken (the page makes them smaller than that)", design._png_whole(png_bytes(1601, 10)) is None)
        case("to begin with there is no logo", design.load_logos() == [])
        code, out = design.change_logo(add=data_url(raw), w=400, h=300)
        case("a logo is kept: the answer lists it with its size", code == 200 and out["ok"] and len(out["logos"]) == 1 and out["logos"][0]["w"] == 400 and out["logos"][0]["h"] == 300, out)
        one = out["logos"][0]["id"]
        f = design.LOGOS / (one + ".png")
        case("its file is under <studio>/brand-logos, named by the Assistant (lg + 12 hex), byte for byte what came", design.LOGO_ID.fullmatch(one) and f.is_file() and f.read_bytes() == raw and f.parent == studio / "brand-logos", str(f))
        case("brand.json lists it under logos, with the day", json.loads(design.BRAND.read_text())["logos"][0]["id"] == one and "at" in json.loads(design.BRAND.read_text())["logos"][0])
        before = {p.name: p.read_bytes() for p in design.LOGOS.iterdir()}
        for body, what, status in ((dict(add="data:image/jpeg;base64,AAAA", w=1, h=1), "not a PNG data address", 400),
                                   (dict(add=data_url(b"\x89PNG\r\n\x1a\n" + b"x" * 40), w=1, h=1), "not a whole PNG", 400),
                                   (dict(add=data_url(raw), w=300, h=400), "the wrong size said", 400),
                                   (dict(add=data_url(raw), w="400", h=300), "the size as text", 400),
                                   (dict(add=data_url(raw[:-1] + b"\x00"), w=400, h=300), "a damaged end", 400),
                                   (dict(add="data:image/png;base64,***", w=1, h=1), "base64 that is not", 400)):
            code, out = design.change_logo(**body)
            case(f"refused: {what} ({status}, plain words, the list unchanged, nothing written)",
                 code == status and not out["ok"] and out["words"] and out["logos"] == [{"id": one, "w": 400, "h": 300}] and {p.name: p.read_bytes() for p in design.LOGOS.iterdir()} == before, (code, out))
        big = png_bytes(1600, 1600, square=0.0)         # see-through, 1600 square: small when compressed...
        case("(a see-through 1600 square compresses well: it is under 2 MB)", len(big) < design.LOGO_BYTES)
        # ...so a 2 MB cap is tried with a PNG whose IDAT is noise: made by hand, with its own CRC
        import random
        rnd = random.Random(5)
        noise = bytes(rnd.getrandbits(8) for _ in range(design.LOGO_BYTES + 100))

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
        toobig = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1600, 1600, 8, 6, 0, 0, 0)) + chunk(b"IDAT", noise) + chunk(b"IEND", b""))
        code, out = design.change_logo(add=data_url(toobig), w=1600, h=1600)
        case("over 2 MB after the page's resize: refused with the 2 MB line, nothing written", code == 413 and out["why"] == "big" and "2 MB" in out["words"] and {p.name: p.read_bytes() for p in design.LOGOS.iterdir()} == before, (code, out))
        ids = [one]
        for i in range(5):
            code, out = design.change_logo(add=data_url(png_bytes(50 + i, 40)), w=50 + i, h=40)
            ids.append(out["logos"][-1]["id"])
        case("six logos fit, each with a name of its own", code == 200 and len(set(ids)) == 6 and len(design.load_logos()) == 6)
        prevf = studio / "brand.prev.json"
        prev = json.loads(prevf.read_text()) if prevf.is_file() else {}
        case("the version before is kept beside it (brand.prev.json holds the five before the sixth)", [x["id"] for x in prev.get("logos", [])] == ids[:5], prev.get("logos"))
        code, out = design.change_logo(add=data_url(raw), w=400, h=300)
        case("a seventh is refused with her line, nothing written", code == 409 and out["words"] == design.LOGO_FULL and len(list(design.LOGOS.iterdir())) == 6, (code, out))
        code, out = design.change_logo(remove=ids[2])
        d = json.loads(design.BRAND.read_text())
        case("x: the logo is off the list, its file stays, its entry is under logos_removed with the day",
             code == 200 and [x["id"] for x in out["logos"]] == [i for i in ids if i != ids[2]] and (design.LOGOS / (ids[2] + ".png")).is_file()
             and [x["id"] for x in d["logos_removed"]] == [ids[2]] and "removed" in d["logos_removed"][0], (code, out, d.get("logos_removed")))
        was = (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns)
        code, out = design.change_logo(remove=ids[2])
        case("x again on the same logo: nothing is written", code == 200 and (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns) == was)
        code, out = design.change_logo(back=ids[2])
        d = json.loads(design.BRAND.read_text())
        case("Put it back: it is listed again (last), logos_removed no longer holds it, and nothing says \"removed\" on it",
             code == 200 and [x["id"] for x in out["logos"]][-1] == ids[2] and d["logos_removed"] == [] and "removed" not in d["logos"][-1], (code, d))
        was = (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns)
        code, out = design.change_logo(back=ids[2])
        case("Put it back again: nothing is written", code == 200 and (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns) == was)
        code, out = design.change_logo(remove="lg000000000000")
        case("x on a logo that was never there: nothing is written", code == 200 and (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns) == was)
        code, out = design.change_logo(remove="../etc/passwd")
        case("a remove with no proper id is refused", code == 400)
        code, out = design.change_logo()
        case("a post with nothing in it is refused", code == 400)
        colors = design.load_brand()
        code, out = design.change_brand(add="#112233")
        case("the brand colors beside them still work, and keep the logos", code == 200 and design.load_brand() == colors + ["#112233"] and len(design.load_logos()) == 6)
        d = json.loads(design.BRAND.read_text())
        (design.LOGOS / (ids[4] + ".png")).unlink()
        case("a logo whose file went is left off the list (the entry stays in brand.json)", [x["id"] for x in design.load_logos()] == [i for i in ids if i not in (ids[2], ids[4])] + [ids[2]] and any(x["id"] == ids[4] for x in d["logos"]))

        group("the fix round: Put it back on a logo whose file went, a brand record that can't be read, a disk that won't take the file")
        code, out = design.change_logo(remove=ids[4])
        case("(x on the logo whose file went: its entry goes under logos_removed)", code == 200 and any(x["id"] == ids[4] for x in json.loads(design.BRAND.read_text())["logos_removed"]))
        was = (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns)
        code, out = design.change_logo(back=ids[4])
        d = json.loads(design.BRAND.read_text())
        case("Put it back on a logo whose FILE went: refused in plain words, it stays under logos_removed, nothing written",
             code == 409 and out["why"] == "gone" and out["words"] == design.LOGO_OUR_WORDS["gone"] and any(x["id"] == ids[4] for x in d["logos_removed"])
             and not any(x["id"] == ids[4] for x in d["logos"]) and (design.BRAND.read_bytes(), os.stat(design.BRAND).st_mtime_ns) == was, (code, out))
        good = design.BRAND.read_bytes()
        prev_good = (studio / "brand.prev.json").read_bytes()
        prev_rec = json.loads(prev_good)
        design.BRAND.write_bytes(good[: len(good) // 2])                      # half written: damaged
        case("a damaged brand.json: the page's lists come from the version before (nothing seems lost)",
             design.load_brand() == [c for c in prev_rec.get("colors", [])] and [x["id"] for x in design.load_logos()] == [x["id"] for x in prev_rec.get("logos", []) if (design.LOGOS / (x["id"] + ".png")).is_file()][:6])
        code, out = design.change_brand(add="#abcdef")
        d = json.loads(design.BRAND.read_text())
        kept = sorted(studio.glob("brand.damaged-*.json"))
        case("a color added over a DAMAGED brand.json: the colors and logos of the version before are kept, the new color added",
             code == 200 and d["colors"] == prev_rec.get("colors", []) + ["#abcdef"] and [x["id"] for x in d["logos"]] == [x["id"] for x in prev_rec["logos"]], (code, d))
        case("...the damaged file is kept beside it, byte for byte, under a dated name", len(kept) == 1 and kept[0].read_bytes() == good[: len(good) // 2], [k.name for k in kept])
        case("...and brand.prev.json, the one version that could bring them back, is NOT written over with nothing", (studio / "brand.prev.json").read_bytes() == prev_good)
        design.BRAND.write_bytes(good[: len(good) // 3])
        prev_now = (studio / "brand.prev.json").read_bytes()
        code, out = design.change_logo(add=data_url(png_bytes(33, 22)), w=33, h=22)
        d = json.loads(design.BRAND.read_text())
        case("a logo added over a damaged brand.json: the logos before are kept and the new one listed; the damaged file kept aside too",
             code == 200 and [x["id"] for x in d["logos"]][:-1] == [x["id"] for x in prev_rec["logos"]] and d["logos"][-1]["w"] == 33
             and len(list(studio.glob("brand.damaged-*.json"))) == 2 and (studio / "brand.prev.json").read_bytes() == prev_now, (code, out))
        design.BRAND.write_bytes(good)
        snap = lambda: (design.BRAND.read_bytes(), (studio / "brand.prev.json").read_bytes(), sorted(p.name for p in design.LOGOS.iterdir()))
        before = snap()
        if os.name != "nt":
            os.chmod(design.BRAND, 0)
            try:
                c1 = design.change_brand(add="#445566")
                c2 = design.change_logo(remove=ids[0])
                c3 = design.change_logo(add=data_url(png_bytes(31, 21)), w=31, h=21)
            finally:
                os.chmod(design.BRAND, 0o644)
            case("a brand.json that can't be OPENED just now: every press is refused (503, plain words, no list in the answer) and nothing is written",
                 all(c[0] == 503 and c[1]["why"] == "busy" and c[1]["words"] == design.BRAND_OUR_WORDS["busy"] and "colors" not in c[1] and "logos" not in c[1] for c in (c1, c2, c3))
                 and snap() == before, (c1, c2, c3))
        else:
            skip("a brand.json made unreadable with chmod (not on a PC)")
        design.BRAND.rename(studio / "brand.away")
        design.BRAND.mkdir()                                                   # a name that can't be read as a file, on a Mac and a PC alike
        try:
            c1 = design.change_brand(add="#445566")
            c2 = design.change_logo(add=data_url(png_bytes(31, 21)), w=31, h=21)
        finally:
            design.BRAND.rmdir()
            (studio / "brand.away").rename(design.BRAND)
        case("...the same when brand.json is there and can't be read as a file (503, nothing written)", c1[0] == 503 and c2[0] == 503 and snap() == before, (c1, c2))
        design.LOGOS.rename(studio / "brand-logos.away")
        design.LOGOS.write_text("not a folder")
        try:
            c1 = design.change_logo(add=data_url(png_bytes(31, 21)), w=31, h=21)
            on_disk = design.BRAND.read_bytes()
        finally:
            design.LOGOS.unlink()
            (studio / "brand-logos.away").rename(design.LOGOS)
        case("a disk that won't take the logo's file: said plainly (507), nothing listed", c1[0] == 507 and c1[1]["words"] == design.LOGO_OUR_WORDS["disk"] and on_disk == before[0], c1)
        if os.name != "nt":
            os.chmod(design.LOGOS, 0o500)                                      # the folder is there and won't take a file
            try:
                c1 = design.change_logo(add=data_url(png_bytes(31, 21)), w=31, h=21)
            finally:
                os.chmod(design.LOGOS, 0o755)
            case("...nor a logos folder that won't take a file: 507, plain words, nothing listed, no scratch file left",
                 c1[0] == 507 and c1[1]["words"] == design.LOGO_OUR_WORDS["disk"] and snap() == before, c1)
        else:
            skip("a logos folder made read-only with chmod (not on a PC)")

        group("the stories window's lists (hers, Dec 1, final)")
        st = design.STORY_STARTERS
        case("Starter templates: The full story (10), Collage story (5), Sneak peek (4); Editorial borders (5) is among them for Start with",
             [(x["id"], x["name"], x["template"]["slides"]) for x in st] == [("sg-full", "The full story", 10), ("sg-collage-set", "Collage story", 5), ("sg-borders", "Editorial borders", 5), ("sg-peek", "Sneak peek", 4)], [(x["id"], x["name"], x["template"]["slides"]) for x in st])
        case("...the window shows Editorial borders under Start with (named by the Assistant, not by the page)", design.KINDS["stories"]["top"] == ["sg-borders"] and design.KINDS["carousel"]["top"] == [])
        sg = design.KINDS["stories"]["singles"]
        case("Single stories, in her order: One with a border, Two up, Three strips, Four, Six, Nine, Twelve, Playful mosaic, Mood board, Overlapping collage; one story each",
             [x["name"] for x in sg] == ["One with a border", "Two up", "Three strips", "Four", "Six", "Nine", "Twelve", "Playful mosaic", "Mood board", "Overlapping collage"] and all(x["template"]["slides"] == 1 for x in sg), [x["name"] for x in sg])
        case("no \"One photo\" among them (One photo per story does that)", not any(x["name"] == "One photo" for x in sg))
        case("Gallery delivered, Seamless swipe, Grid to full and My editing queue are no longer offered",
             not any(x["id"] in ("sg-delivered", "sg-seamless", "sg-grid-full", "sg-queue") for x in st + sg) and not any(x["name"] == "My editing queue" for x in st + sg))
        allsets = {x["id"]: x for x in design._story_templates()}
        case("the three retired sets are still layouts a set made from them holds (they open as any set does)",
             all(design.validate_state(allsets[i]["template"], template=True, kind="stories")[0] is not None for i in ("sg-delivered", "sg-seamless", "sg-grid-full"))
             and allsets["sg-delivered"]["template"]["blocks"] and not any(b.get("type") == "text" for b in allsets["sg-delivered"]["template"]["blocks"]))
        case("the editing queue's fill code stays, unused (queue_names, GET /design-queue)", callable(design.queue_names) and "/design-queue" in design.GET_PATHS and not any(t.get("fill") for t in st))
        borders = next(x for x in st if x["id"] == "sg-borders")["template"]
        case("Editorial borders: five stories, one bordered frame each", borders["slides"] == 5 and len(borders["blocks"]) == 5 and all(b["w"] == 900 and b["h"] == 1400 for b in borders["blocks"]))
        collage = next(x for x in st if x["id"] == "sg-collage-set")["template"]
        case("Collage story: full, mosaic, mood board, overlapping collage, full (5 stories, 1 + 7 + 6 + 6 + 1 frames)", collage["slides"] == 5 and len(collage["blocks"]) == 21)
        case("the carousel's own lists are untouched", design.KINDS["carousel"]["singles"] is design.SINGLES and design.KINDS["carousel"]["starters"] is design.STARTERS)

        group("the glass, by name (Lane H's look.SEARCH_MAG)")
        had = hasattr(look, "SEARCH_MAG")
        page = design_page.page_html("A kit")
        case("without look.SEARCH_MAG the page is as it was (nothing of its own)", had or "SEARCH_MAG" not in page)
        look.SEARCH_MAG = "/*STAND-IN-GLASS*/input[type=search]{padding-left:28px}"
        try:
            page2 = design_page.page_html("A kit")
            case("with look.SEARCH_MAG the designer's page carries it, once, in its styles", page2.count("STAND-IN-GLASS") == 1 and page2.index("STAND-IN-GLASS") < page2.index("</head>"))
        finally:
            if had:
                pass
            else:
                del look.SEARCH_MAG
        src = (SCRIPTS / "design_page.py").read_text(encoding="utf-8")
        case("design_page reaches it by name only (getattr), so the join can't break it", 'getattr(look, "SEARCH_MAG", "")' in src)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    rc = finish()
    group("the routes, on a page server of this test's own, and the standing kit")
    # the routes and the standing kit run in a process of their own: this one already imported the scripts
    # against the first scratch Studio, and every HOME in them is read once, at import
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "rules-server", "--port", str(port)], env=dict(os.environ))
    return rc or r.returncode


def part_rules_server(port):
    work = Path(tempfile.mkdtemp(prefix="hf-v36d-routes-", dir=TMP))
    run = core.Run(work, port)
    run.env["STUDIO_FIRST_DESIGN_FOR_TESTS"] = "plain"
    sd = stand_in_dir(work)
    run.env = with_path(run.env, sd)
    try:
        run.fake(run.target, "Fake beach", 10)
        os.environ["STUDIO_HOME"] = str(run.studio)
        os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
        os.environ["STUDIO_FIRST_DESIGN_FOR_TESTS"] = "plain"
        sys.path.insert(0, str(SCRIPTS))
        sys.path.insert(0, str(sd))
        import arrange
        import design
        import design_page
        import kit as kit_mod
        import single_posts
        import vault_core_check as vc
        kit = arrange.kit_by_name("2026-11-01 Fake beach")
        case("(the stand-in for Lane L's library_page is the one imported)", "stand-in" in __import__("library_page").__file__)
        run.start()
        base = "http://127.0.0.1:%d" % run.port
        import http.client

        def ask(method, path, body=None, headers=None):
            c = http.client.HTTPConnection("127.0.0.1", run.port, timeout=60)
            h = {"Host": "127.0.0.1:%d" % run.port}
            if body is not None:
                h.update({"Content-Type": "application/json", "Origin": base, "Sec-Fetch-Site": "same-origin"})
            h.update(headers or {})
            try:
                c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
                r = c.getresponse()
                raw = r.read()
            except (BrokenPipeError, ConnectionResetError):
                # the server refused by the Content-Length and closed the line before the body was all sent
                try:
                    r = c.getresponse()
                    raw = r.read()
                except Exception:
                    c.close()
                    return 413, None, b""
            c.close()
            try:
                return r.status, json.loads(raw.decode()), raw
            except (ValueError, UnicodeDecodeError):
                return r.status, None, raw
        raw = png_bytes(300, 200)
        code, out, _ = ask("POST", "/design-logo", {"add": data_url(raw), "w": 300, "h": 200}, {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})
        case("POST /design-logo from another website is refused by the guard, nothing written", code == 403 and not (run.studio / "brand-logos").exists(), (code, out))
        code, out, _ = ask("POST", "/design-logo", {"add": data_url(raw), "w": 300, "h": 200})
        case("...from the page it is kept", code == 200 and out["ok"] and len(out["logos"]) == 1, (code, out))
        lid = out["logos"][0]["id"]
        code, _, got = ask("GET", "/design-logo?id=" + lid)
        case("GET /design-logo?id= serves the PNG, byte for byte, as image/png", code == 200 and got == raw)
        code, _, got = ask("GET", "/design-logo?id=" + lid, headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})
        case("GET /design-logo from another website: 404, no picture (the fix round)", code == 404 and got != raw, code)
        code, _, got = ask("GET", "/design-logo?id=" + lid, headers={"Sec-Fetch-Site": "same-origin"})
        case("...the designer's own page still gets it", code == 200 and got == raw, code)
        for bad in ("../../brand.json", lid + "x", "lg000000000000", "", lid.upper()):
            code, _, _ = ask("GET", "/design-logo?id=" + quote(bad))
            case("GET /design-logo with %r: 404" % bad, code == 404, code)
        code, st, _ = ask("GET", "/design-state?kit=" + quote(kit.name), headers={"Sec-Fetch-Site": "same-origin"})
        case("the page's state carries the logos beside the brand colors, and the most that fit", code == 200 and st["brand"]["logos"] == [{"id": lid, "w": 300, "h": 200}] and st["brand"]["logos_max"] == 6 and "top" in st, (code, st and st.get("brand")))
        big = "data:image/png;base64," + "A" * (design.LOGO_CAP + 100)
        code, out, _ = ask("POST", "/design-logo", {"add": big, "w": 1, "h": 1})
        case("a post bigger than the logo cap is refused before it is read (nothing written)", code == 413 and len(list((run.studio / "brand-logos").iterdir())) == 1, (code, out))
        case("the smallest posts' cap did not grow for the other routes", design.SMALL_CAP == 4096 and design.LOGO_CAP > 2 * 1024 * 1024)

        group("the standing Single posts kit: its empty design")
        case("a plain kit with no photo on its list is still a stop (nothing of this is for other kits)", design._waits_for_library(kit) is False and design._empty_state(kit) is None)
        empty = run.target / "Nothing"
        (empty / ".kit").mkdir(parents=True)
        (empty / ".kit" / "sheet.json").write_text('{"photos": []}')
        kit_mod.save_rec(empty, {"name": "Nothing", "photos": []})
        case("...nor a kit with an empty list that is not the standing one", design._waits_for_library(empty) is False)
        standing = single_posts.standing_kit()
        case("the standing kit is made with an empty list and the mark", standing.is_dir() and single_posts.is_standing_kit(standing) and arrange.sheet_rows(standing) == [] and bool(arrange.sheet_stamp(standing)))
        case("the standing kit with no photo waits for the library (through the stand-in's is_standing)", design._waits_for_library(standing) is True)
        es = design._empty_state(standing)
        case("its empty state: no photos, total 0, the stamp, the kit page", es and es["ok"] and es["photos"] == [] and es["total"] == 0 and es["stamp"] == arrange.sheet_stamp(standing) and es["kit_page"] is True, es)
        case("state_for_page on it, with no design yet: None (a design is only ever a single post's)", design.state_for_page(standing) is None)
        code, out = design.new_design(standing, state={"slides": 1, "bg": "#ffffff", "blocks": []}, name="Empty post", token="single-empty01")
        case("new_design on the standing kit with nothing on its list: a design is made", code == 200 and out["design"]["name"] == "Empty post", (code, out))
        did = out["design"]["id"]
        posts = single_posts.load_posts(standing)
        posts["posts"].append({"id": "empty01", "name": "Empty post", "made": "2026-12-02T00:00:00", "kind": "carousel", "photos": [], "videos": [], "design": did})
        single_posts.save_posts(standing, posts)
        st = design.state_for_page(standing, want=did)
        case("state_for_page: the empty design opens, no photos, All 0, one design", st and st["design"]["id"] == did and st["photos"] == [] and st["total"] == 0 and len(st["designs"]) == 1 and st["single_post"] is True, st and (st["total"], len(st["photos"])))
        code, out, _ = ask("GET", "/design-state?kit=" + quote(standing.name) + "&design=" + did, headers={"Sec-Fetch-Site": "same-origin"})
        case("...and over the wire", code == 200 and out["ok"] and out["total"] == 0, (code, out and out.get("words")))
        code, _, page = ask("GET", "/design.html?kit=" + quote(standing.name) + "&design=" + did)
        page = page.decode("utf-8", "replace")
        case("its page opens (no \"getting your photos ready\" wait, no plain page), with From your library under the tray (the stand-in's section, whole)",
             code == 200 and "id='strip'" in page and "<section id='from-library' data-piece='photos' data-kind='carousel'>" in page and page.index("id='thumbs'") < page.index("from-library") < page.index("id='savebar'"), code)
        code, _, page2 = ask("GET", "/design.html?kit=" + quote(standing.name) + "&design=" + did + "&kind=stories")
        case("the stories designer gets the section for stories", b"data-kind='stories'" in page2 and b"from-library" in page2)
        code, _, plain = ask("GET", "/design.html?kit=" + quote(kit.name))
        case("a plain shoot's designer has no such section", code == 200 and b"from-library" not in plain)
        code, out, _ = ask("POST", "/design", {"kit": standing.name, "design": did, "page": "p" + "0" * 12, "base": 0, "stamp": st["stamp"], "state": {"slides": 2, "bg": "#eeeeee", "blocks": []}, "name": "Empty post"})
        case("a save of the empty design is taken", code == 200 and out["ok"], (code, out))
        code, out, _ = ask("POST", "/design-photos", {"kit": standing.name})
        case("+ Add photos' look with no photo on the list: answered, nothing added", code == 200 and out["ok"] and out["added"] == 0, (code, out))
        shutil.copyfile(kit / "Photos" / "beach-001.jpg", standing / "Photos" / "beach-001.jpg")
        shutil.copyfile(kit / "Photos" / "beach-002.jpg", standing / "Photos" / "beach-002.jpg")
        for f in (standing / "Photos").iterdir():                 # settled (not copied in this second)...
            os.utime(f, (time.time() - 10, time.time() - 10))
        time.sleep(4.5)                                            # ...and past the folder's 4 s look (reel_page.RELIST_EVERY)
        code, out, _ = ask("POST", "/design-photos", {"kit": standing.name})
        case("...two photos put in its Photos folder are listed by that look, numbered 1 and 2", code == 200 and out["added"] == 2 and out["first"] == 1 and out["last"] == 2 and out["kept"], (code, out))
        posts = single_posts.load_posts(standing)
        posts["posts"][0]["photos"] = ["beach-001.jpg"]
        single_posts.save_posts(standing, posts)
        st = design.state_for_page(standing, want=did)
        case("a single post's tray counts ITS OWN photos: 1 of the kit's 2 (her fault in v35: it said every single post's)", st and st["total"] == 1 and [p["n"] for p in st["photos"]] == [1], st and (st["total"], [p["n"] for p in st["photos"]]))
        case("a plain kit's state still counts every photo", design.state_for_page(kit)["total"] == 10)

        group("the fix round: an empty single post, and a standing kit's list that can't be read")
        srec = kit_mod.load_rec(standing)
        srows = arrange.sheet_rows(standing)
        seeded = design.seed_state(srec, [], srows)
        case("a single post started with NO photo, in a standing kit already holding other posts' photos: one white slide, no frame (not their photos)",
             seeded["slides"] == design.SLIDES_MIN and seeded["blocks"] == [] and len(srows) == 2, seeded)
        plain = design.seed_state(kit_mod.load_rec(kit), [], arrange.sheet_rows(kit))
        case("...a plain shoot with no carousel order still starts on its first photos, as before", [b["n"] for b in plain["blocks"]] == [r["n"] for r in arrange.sheet_rows(kit)[:design.SEED_MOST]])
        try:
            nid = single_posts._start_design(standing, "Nothing yet", "carousel", [], "single-nothing01")
            nd = json.loads((standing / ".kit" / "designs" / (nid + ".json")).read_text())
            case("...and through single_posts' own start: the empty post's design is one slide with no photo on it", nd["state"]["slides"] == design.SLIDES_MIN and nd["state"]["blocks"] == [], nd["state"])
        except AttributeError:
            skip("single_posts._start_design is not here (Lane L's file changed): seed_state above holds the rule")
        code, out = design.new_design(standing, state={"slides": 2, "bg": "#ffffff", "blocks": [{"id": 1, "n": 1, "x": 0, "y": 0, "w": W, "h": H, "ox": 0.5, "oy": 0.5, "zoom": 1},
                                                                                              {"id": 2, "n": 2, "x": W, "y": 0, "w": W, "h": H, "ox": 0.5, "oy": 0.5, "zoom": 1}]},
                                      name="Two photos", token="single-twophotos")
        tid = out["design"]["id"]
        design.state_for_page(standing, want=tid)                  # settled on the list as it is
        dfile = standing / ".kit" / "designs" / (tid + ".json")
        sheet = standing / ".kit" / "sheet.json"
        good_sheet = sheet.read_bytes()
        for broken, what in ((good_sheet[: len(good_sheet) // 2], "half written"), (b"[]", "a list, not a record"), (b'{"photos": {}}', "photos not a list")):
            was = dfile.read_bytes()
            sheet.write_bytes(broken)
            try:
                st = design.state_for_page(standing, want=tid)
                code, out, _ = ask("POST", "/design", {"kit": standing.name, "design": tid, "page": "p" + "1" * 12, "base": 0, "stamp": "x", "state": {"slides": 2, "bg": "#ffffff", "blocks": []}, "name": "Two photos"})
            finally:
                sheet.write_bytes(good_sheet)
            case("the standing kit's list %s: the designer stops as for any kit (no state, a save refused) and the single post's design is byte for byte as it was" % what,
                 st is None and code == 404 and dfile.read_bytes() == was, (st and st.get("total"), code))
        was = dfile.read_bytes()
        sheet.write_text(json.dumps({"single": True, "photos": [], "retired": []}))
        try:
            st = design.state_for_page(standing, want=tid)
        finally:
            sheet.write_bytes(good_sheet)
        case("a TRULY empty list never empties a design's frames: it opens and the design file is untouched",
             st is not None and dfile.read_bytes() == was and [b.get("n") for b in st["design"]["state"]["blocks"]] == [1, 2], st and st["design"]["state"]["blocks"])
        st = design.state_for_page(standing, want=tid)
        case("...and with the list back, the photos are where they were", st and [b.get("n") for b in st["design"]["state"]["blocks"]] == [1, 2] and not st["design"].get("dropped"))
        src = (SCRIPTS / "design.py").read_text(encoding="utf-8")
        case("the standing kit opens without a list only through kit_ready's own opens_without (no new way past the waiting page)", "opens_without=_waits_for_library(kit)" in src)
    finally:
        run.stop()
        shutil.rmtree(work, ignore_errors=True)
    return finish()


# ====================== part `page` ======================

KIT = "2026-11-01 Fake beach"
# a PNG made on the page from a canvas: see-through, a red square in the middle (a File, as the file box would give)
MAKE_FILE_JS = """(function(w, h){
  var c = document.createElement('canvas'); c.width = w; c.height = h;
  var x = c.getContext('2d'); x.clearRect(0, 0, w, h); x.fillStyle = '#dc1e1e'; x.fillRect(w / 4, h / 4, w / 2, h / 2);
  return new Promise(function(ok){ c.toBlob(function(b){ ok(new File([b], 'logo.png', {type: 'image/png'})); }, 'image/png'); });
})"""
LOGO_ROW = "Array.prototype.map.call(document.querySelectorAll('#logo-row .lg-sw'), function(b){ return b.dataset.logo; })"
LOGOS_ON = "Designer.st.blocks.filter(function(b){ return b.type === 'logo'; })"


def red_box(im):
    """The box around the red square on a picture, as (x0, y0, x1, y1), x1 and y1 one past the last; None when none."""
    px = im.convert("RGB").load()
    w, h = im.size
    xs, ys = [], []
    for y in range(0, h):
        for x in range(0, w):
            r, g, b = px[x, y]
            if r > 150 and g < 90 and b < 90:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1)


def logo_on(c, where, story):
    """Everything of the logo on one designer page: the group, add, put, drag, size, Undo, x, Put it back, Fill,
    a template, Save slides. `where`: the page's address; returns the saved slide's name and the logo block for the
    pixel comparison."""
    what = "stories designer" if story else "carousel designer"
    MW, MH = (SW_, SH_) if story else (W, H)
    c.open(where)
    c.wait_for("window.Designer && Designer.st && Designer.S && Designer.logos && Designer.save.idle()", 40)
    if story:
        time.sleep(0.5)
        c.key("Escape")                     # a set with nothing on it opens on Add stories
        time.sleep(0.4)
    prev = c.js("(function(){ var g = document.getElementById('g-logo'); return g && g.previousElementSibling && g.previousElementSibling.id; })()")
    case(f"{what}: Your logo sits right after Brand colors, with + and \"none yet\"", prev == "g-brand" and c.text("#g-logo .lbl") == "Your logo" and c.count("#logo-add") == 1 and c.text("#logo-row").strip() == "none yet", (prev, c.text("#logo-row")))
    case(f"{what}: the + says what it takes (her words)", c.js("document.getElementById('logo-add').title").startswith("Pick your logo file (a PNG with a see-through background works best)"))
    c.js("(%s)(600, 400).then(function(f){ Designer.logos.take(f); })" % MAKE_FILE_JS, await_promise=False)
    ok = c.wait_for("Designer.logos.list().length >= 1 && document.querySelectorAll('#logo-row .lg-sw').length === Designer.logos.list().length", 20)
    lid = c.js("Designer.logos.list()[0].id")
    case(f"{what}: a file picked is made into a PNG on the page and kept: it shows on the list on its checkered square, and the line says so",
         bool(ok) and bool(lid) and c.text("#brand-line").startswith("Saved. It’s here for every shoot. Click it to put it on."), (ok, c.text("#brand-line")))
    size = c.js("[Designer.logos.list()[0].w, Designer.logos.list()[0].h]")
    case(f"{what}: its size is the picture's (600 by 400, under 1600)", size == [600, 400], size)
    n0 = c.js("Designer.st.blocks.length")
    c.click("#logo-row .lg-sw")
    time.sleep(0.3)
    b = c.js(LOGOS_ON + "[0]")
    case(f"{what}: a click puts it on the first story/slide in view, centered, about a third wide, at the picture's shape, selected",
         b and abs(b["w"] - MW * 0.32) < 0.02 and abs(b["h"] - b["w"] * 400 / 600) < 0.02 and abs(b["x"] + b["w"] / 2 - MW / 2) < 0.02 and abs(b["y"] + b["h"] / 2 - MH / 2) < 0.02
         and b["logo"] == lid and c.js("Designer.sel") == b["id"] and c.js("Designer.st.blocks.length") == n0 + 1, b)
    case(f"{what}: the help line is hers", c.text("#selhint") == "Your logo. Drag it where you want it, or pull a corner to size it.")
    case(f"{what}: on the strip it is an image drawn whole (object-fit contain), with its name for a screen reader",
         c.js("(function(){ var n = document.querySelector('#strip .blk.logo'); var im = n && n.querySelector('img'); return im && getComputedStyle(im).objectFit === 'contain' && im.getAttribute('src').indexOf('/design-logo?id=') === 0 && n.getAttribute('aria-label'); })()") == "Your logo on " + ("story 1" if story else "slide 1"))
    c.wait_for("Designer.save.idle()", 20)
    # drag it 100 strip px right and 60 down (with Option, so nothing snaps)
    s = c.js("Designer.scale")
    r = c.rect("#strip .blk.logo")
    x0, y0 = r["cx"], r["cy"]
    c.drag((x0, y0), (x0 + 100 * s, y0 + 60 * s), alt=True)
    time.sleep(0.3)
    b2 = c.js(LOGOS_ON + "[0]")
    case(f"{what}: dragged, it moves (100 right, 60 down, within 2 px), its size kept", b2 and abs(b2["x"] - b["x"] - 100) < 2 and abs(b2["y"] - b["y"] - 60) < 2 and b2["w"] == b["w"] and b2["h"] == b["h"], (b, b2))
    c.wait_for("Designer.save.idle()", 20)
    hr = c.rect(".selbox .h.br")
    c.drag((hr["cx"], hr["cy"]), (hr["cx"] + 60 * s, hr["cy"] + 60 * s), alt=True)
    time.sleep(0.3)
    b3 = c.js(LOGOS_ON + "[0]")
    case(f"{what}: a corner pulled makes it bigger (60 and 60, within 2 px), its top left where it was", b3 and abs(b3["w"] - b2["w"] - 60) < 2 and abs(b3["h"] - b2["h"] - 60) < 2 and b3["x"] == b2["x"] and b3["y"] == b2["y"], (b2, b3))
    c.wait_for("Designer.save.idle()", 20)
    c.js("Designer.undo()")
    time.sleep(0.2)
    case(f"{what}: Undo puts the size back", c.js(LOGOS_ON + "[0].w") == b2["w"] and c.js(LOGOS_ON + "[0].h") == b2["h"])
    c.js("Designer.undo()")
    time.sleep(0.2)
    case(f"{what}: Undo again puts it back where it was", c.js(LOGOS_ON + "[0].x") == b["x"] and c.js(LOGOS_ON + "[0].y") == b["y"])
    c.js("Designer.undo()")
    time.sleep(0.2)
    case(f"{what}: Undo once more takes it off the strip", c.js(LOGOS_ON + ".length") == 0 and c.js("Designer.st.blocks.length") == n0)
    c.js("Designer.redo()")
    time.sleep(0.2)
    case(f"{what}: Redo brings it back", c.js(LOGOS_ON + ".length") == 1)
    c.wait_for("Designer.save.idle()", 20)
    # Fill leaves it alone: an empty frame beside it is filled, the logo untouched
    c.js("Designer.setState(function(st){ return Designer.M.merge(st, {blocks: st.blocks.concat([{id: Designer.M.nextId(st), n: null, x: 20, y: 20, w: 300, h: 300, ox: .5, oy: .5, zoom: 1}])}); })")
    time.sleep(0.2)
    c.wait_for("!document.getElementById('fill-holes').hidden && !document.getElementById('fill-holes').disabled", 10)
    before_logo = c.js(LOGOS_ON + "[0]")
    c.click("#fill-holes")
    time.sleep(0.4)
    case(f"{what}: Fill empty frames fills the frame and leaves the logo exactly as it was",
         c.js("Designer.st.blocks.filter(function(b){ return b.n != null && b.w === 300; }).length") == 1 and c.js(LOGOS_ON + "[0]") == before_logo)
    holes = c.js("Designer.M.nextHole ? 0 : 0")
    tpl = c.js("DesignPlan.fromTemplate({slides: Designer.st.slides, bg: '#ffffff', blocks: Designer.st.blocks}, true, Designer.S.photos, Designer.S.carousel).blocks.filter(function(b){ return b.type === 'logo'; })")
    case(f"{what}: a template laid on with Fill keeps the logo where it is", tpl == [before_logo], tpl)
    c.wait_for("Designer.save.idle()", 20)
    # x and Put it back
    c.js("document.querySelector('#logo-row .bc-off').click()")
    c.wait_for("document.querySelectorAll('#logo-row .lg-sw').length === 0", 10)
    case(f"{what}: the x takes it off the list, says so, and offers Put it back; the logo on the strip stays",
         c.text("#brand-line").startswith("Taken off your logos.") and c.count("#logo-back") == 1 and c.js(LOGOS_ON + ".length") == 1 and c.count("#strip .blk.logo") == 1, c.text("#brand-line"))
    c.js("document.getElementById('logo-back').click()")
    c.wait_for("document.querySelectorAll('#logo-row .lg-sw').length === 1", 10)
    case(f"{what}: Put it back lists it again", c.js(LOGO_ROW) == [lid])
    case(f"{what}: the page raised no error of its own", not c.page_errors(), c.page_errors()[:3])
    return lid, c.js(LOGOS_ON + "[0]")


def part_page(a):
    work = Path(tempfile.mkdtemp(prefix="hf-v36d-page-", dir=TMP))
    run = core.Run(work, a.port)
    run.env["STUDIO_FIRST_DESIGN_FOR_TESTS"] = "plain"
    sd = stand_in_dir(work)
    run.env = with_path(run.env, sd)
    try:
        group("(making the pretend kit)")
        run.fake(run.target, "Fake beach", 10)
        os.environ["STUDIO_HOME"] = str(run.studio)
        os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
        os.environ["STUDIO_FIRST_DESIGN_FOR_TESTS"] = "plain"
        sys.path.insert(0, str(SCRIPTS))
        sys.path.insert(0, str(sd))
        import arrange
        import design
        import kit as kit_mod
        import single_posts
        import chrome_drive
        if not chrome_drive.find_chrome():
            skip("no Chrome on this computer")
            return finish()
        kit = arrange.kit_by_name(KIT)
        arrange.make_previews(kit)
        run.start()
        base = "http://127.0.0.1:%d" % run.port
        with chrome_drive.Chrome(work=str(work / "chrome"), size=(1280, 900)) as c:
            group("the carousel designer: Your logo, end to end")
            lid, block = logo_on(c, base + "/design.html?kit=" + quote(KIT), False)
            group("Save slides: the logo on the saved slide, pixel against the screen")
            # one slide, the logo alone on it over the kit's background, so the red square is the one red thing
            c.js("Designer.setState(function(st){ return {slides: 1, bg: '#f4f1ea', blocks: st.blocks.filter(function(b){ return b.type === 'logo'; }).map(function(b){ return Designer.M.merge(b, {x: 200, y: 300, w: 480, h: 480}); })}; })")
            c.wait_for("Designer.save.idle()", 20)
            lb = c.js(LOGOS_ON + "[0]")
            carousel = kit / "Carousel"
            had = set(os.listdir(carousel)) if carousel.is_dir() else set()
            # the strip as the screen shows it, measured before the save
            c.js("document.getElementById('view-size').focus({preventScroll: true})")
            for _ in range(8):
                if c.js("Designer.view() >= Designer.M.RULES.view.max"):
                    break
                c.key("ArrowRight")
            c.js("window.scrollTo(0, document.getElementById('stage').offsetTop - 4)")
            c.js("document.getElementById('stage').scrollLeft = 0")
            c.mouse_move(5, 5)
            c.js("Designer.select(null)")
            time.sleep(0.3)
            s = c.js("Designer.scale")
            sr = c.rect("#strip")
            shot = c.screenshot("logo-screen.png")
            on_screen = None
            if Image is not None:
                im = Image.open(shot).convert("RGB")
                crop = im.crop((int(sr["x"] + 2), int(sr["y"] + 2), int(sr["x"] + W * s - 2), int(sr["y"] + H * s - 2)))
                bb = red_box(crop)
                if bb:
                    on_screen = tuple(((v + 2) / s) for v in bb)
            c.wait_for("!document.getElementById('save-slides').disabled", 20)
            c.click("#save-slides")
            new = wait(lambda: sorted(set(os.listdir(carousel)) - had) if carousel.is_dir() and set(os.listdir(carousel)) - had else None, 90)
            c.wait_for("document.getElementById('save-line').textContent.indexOf('Saved') === 0", 60)     # the file lands a moment before the line says so
            line = c.text("#save-line")
            case("Save slides saves the one slide with the logo on it", bool(new) and len(new) == 1 and line.startswith("Saved"), (new, line))
            if Image is None:
                skip("the pixels of the saved slide: no Pillow on this Python")
            elif new:
                saved = Image.open(carousel / new[0]).convert("RGB")
                sb = red_box(saved)
                # where the logo's red square should be, from the layout: the picture 600x400 fits the 480x480 box as 480x320, its
                # square the middle half of it
                lw, lh = 480.0, 320.0
                px, py = lb["x"] + (lb["w"] - lw) / 2, lb["y"] + (lb["h"] - lh) / 2
                want = (px + lw / 4, py + lh / 4, px + 3 * lw / 4, py + 3 * lh / 4)
                worst_layout = max(abs(a - b_) for a, b_ in zip(sb, want)) if sb else 99
                case("the saved slide holds the logo's red square where the layout puts it (whole inside its box, centered), within 2 px",
                     worst_layout <= 2.0, (sb, want))
                worst_screen = max(abs(a - b_) for a, b_ in zip(sb, on_screen)) if sb and on_screen else 99
                case("...and where the screen showed it, within 3 slide pixels (the screen measured as the save part measures words)",
                     worst_screen <= 3.0, (sb, on_screen))
                corner = saved.getpixel((5, 5))
                case("the see-through part of the logo shows the background through it (the slide's own color at a corner of the logo's box)",
                     max(abs(a - b_) for a, b_ in zip(saved.getpixel((int(lb["x"]) + 4, int(lb["y"]) + 4)), corner)) < 12, (saved.getpixel((int(lb["x"]) + 4, int(lb["y"]) + 4)), corner))
            group("a logo that can't be read stops a save, in plain words")
            # the design keeps a logo whose file the Assistant no longer has
            shutil.move(str(design.LOGOS / (lid + ".png")), str(work / "logo-away.png"))
            c.js("Designer.setState(function(st){ return Designer.M.merge(st, {bg: '#ffffff'}); })")
            c.wait_for("Designer.save.idle()", 20)
            had2 = set(os.listdir(carousel))
            c.reload()
            c.wait_for("window.Designer && Designer.st && Designer.S && Designer.save.idle()", 40)
            case("the design still opens with its logo block (the design is never lost for a logo's file)", c.js(LOGOS_ON + ".length") == 1)
            c.wait_for("!document.getElementById('save-slides').disabled", 20)
            c.click("#save-slides")
            try:
                ok = c.wait_for("document.getElementById('save-line').textContent.indexOf('logo') >= 0", 60)
            except chrome_drive.Timeout:
                ok = False                      # a FAIL below, never a stop (with the rule taken out the save just goes ahead)
            case("Save slides says the logo can't be read and nothing was saved (hers left it out of the slide without a word)",
                 bool(ok) and c.text("#save-line").startswith("Your logo can’t be read right now, so nothing was saved.") and set(os.listdir(carousel)) == had2, c.text("#save-line"))
            shutil.move(str(work / "logo-away.png"), str(design.LOGOS / (lid + ".png")))
            c.clear_errors()

            group("the stories designer: Your logo too, and the Add stories window in her order")
            # the logos are kept once for every shoot and page, so the carousel's is taken off the list first (its
            # file stays; the stories page then starts at "none yet" as a brand-new Assistant's would)
            code, out = design.change_logo(remove=lid)
            case("(the carousel's logo taken off the list from the chat's side: 200, the list empty)", code == 200 and out["logos"] == [], (code, out))
            lid2, _ = logo_on(c, base + "/design.html?kit=" + quote(KIT) + "&kind=stories", True)
            c.wait_for("Designer.save.idle()", 20)
            c.click("#new-design")
            c.wait_for("!document.getElementById('gallery').hidden && document.querySelectorAll('#gallery-starters .dz-card').length > 0", 10)
            secs = c.js("Array.prototype.map.call(document.querySelectorAll('#gallery .dz-sec'), function(e){ return e.textContent; })")
            case("the window's sections, in her order: Start with, Single stories, Your templates, Starter templates", secs == ["Start with", "Single stories", "Your templates", "Starter templates"], secs)
            names = lambda sec: c.js("Array.prototype.map.call(document.querySelectorAll('#gallery-%s .dz-card b'), function(e){ return e.textContent; })" % sec)
            case("Start with: Blank story, One photo per story, Editorial borders", names("fresh") == ["Blank story", "One photo per story", "Editorial borders"], names("fresh"))
            case("Single stories: her ten, as small cards", names("singles") == ["One with a border", "Two up", "Three strips", "Four", "Six", "Nine", "Twelve", "Playful mosaic", "Mood board", "Overlapping collage"]
                 and c.count("#gallery-singles .dz-card.dz-one") == 10, names("singles"))
            case("Starter templates: The full story, Collage story, Sneak peek, with their counts", names("starters") == ["The full story", "Collage story", "Sneak peek"]
                 and c.js("Array.prototype.map.call(document.querySelectorAll('#gallery-starters .dz-card small'), function(e){ return e.textContent; })") == ["10 stories · 18 photos", "5 stories · 21 photos", "4 stories · 8 photos"], names("starters"))
            case("the retired sets are not offered anywhere in the window", not any(n in ("Gallery delivered", "Seamless swipe", "Grid to full", "My editing queue", "One photo") for sec in ("fresh", "singles", "mine", "starters") for n in names(sec)))
            case("a single story's little picture is a tall one (not the 170 px wide card)", c.js("(function(){ var cv = document.querySelector('#gallery-singles .dz-card canvas'); return cv && cv.height > cv.width; })()") is True)
            n_before = c.js("Designer.st.slides")
            c.js("document.querySelector('#gallery-singles .dz-card .dz-use').click()")
            c.wait_for("Designer.st.slides === %d + 1" % n_before, 10)
            case("Add on One with a border adds one bordered story after the last (filled with a photo, as hers fills a single story), nothing replaced, the logo still on its story",
                 c.js("Designer.st.slides") == n_before + 1 and c.js(LOGOS_ON + ".length") == 1 and c.js("Designer.st.blocks.filter(function(b){ return b.type !== 'logo' && b.w === 900 && b.h === 1400; }).length") == 1,
                 c.js("[Designer.st.slides, Designer.st.blocks]"))
            case("the page raised no error of its own", not c.page_errors(), c.page_errors()[:3])

            group("a single post's designer: its own photos counted, the empty standing kit, From your library")
            standing = single_posts.standing_kit()
            four = [arrange.photo_name(x) for x in arrange.sheet_rows(kit) if arrange.photo_name(x).lower().endswith(".jpg") and "-" not in arrange.photo_name(x)[6:]][:4]
            for name in four:
                shutil.copyfile(kit / "Photos" / name, standing / "Photos" / name)
            code, out = run.cmd("kit.py", "sheet", str(standing))
            case("(the standing kit has four photos listed)", code == 0 and len(arrange.sheet_rows(standing)) == 4, out[-200:])
            did = single_posts._start_design(standing, "Two of them", "carousel", [1, 2], "single-two01")
            posts = single_posts.load_posts(standing)
            posts["posts"].append({"id": "two01", "name": "Two of them", "made": "2026-12-02T00:00:00", "kind": "carousel", "photos": four[:2], "videos": [], "design": did})
            single_posts.save_posts(standing, posts)
            c.open(base + "/design.html?kit=" + quote(standing.name) + "&design=" + did)
            c.wait_for("window.Designer && Designer.st && Designer.S && Designer.save.idle()", 40)
            case("the tray says All 2 photos and shows two tiles (the single post's own, not the kit's four)", c.text("#trayname") == "All 2 photos" and c.count("#thumbs .th") == 2, (c.text("#trayname"), c.count("#thumbs .th")))
            case("From your library (the stand-in) sits under the tray", c.count("#from-library") == 1 and c.js("document.getElementById('from-library').compareDocumentPosition(document.getElementById('tray')) & 2") == 2)
            did2 = single_posts._start_design(standing, "Nothing yet", "carousel", [], "single-none01")
            posts = single_posts.load_posts(standing)
            posts["posts"].append({"id": "none01", "name": "Nothing yet", "made": "2026-12-02T00:00:00", "kind": "carousel", "photos": [], "videos": [], "design": did2})
            single_posts.save_posts(standing, posts)
            c.open(base + "/design.html?kit=" + quote(standing.name) + "&design=" + did2)
            c.wait_for("window.Designer && Designer.st && Designer.S && Designer.save.idle()", 40)
            case("a single post with no photo yet opens its designer: All 0 photos, an empty tray, the strip there", c.text("#trayname") == "All 0 photos" and c.count("#thumbs .th") == 0 and c.count("#strip") == 1 and c.js("Designer.S.single_post") is True, c.text("#trayname"))
            # the library adds two photos to this post (what Lane L's section does: the files into Photos, the post's list, then D.takePhotos)
            posts = single_posts.load_posts(standing)
            posts["posts"][-1]["photos"] = four[2:4]
            single_posts.save_posts(standing, posts)
            fresh = c.js("Designer.takePhotos({ok: true, added: %s})" % json.dumps(four[2:4]))
            case("Designer.takePhotos with the library's answer (not a state) asks for the state itself and takes the photos: two, with their numbers, no reload",
                 isinstance(fresh, list) and [p["n"] for p in fresh] == [3, 4] and c.text("#trayname") == "All 2 photos" and c.count("#thumbs .th") == 2 and c.js("Designer.S.photos.length") == 2, (fresh, c.text("#trayname")))
            case("the page raised no error of its own", not c.page_errors(), c.page_errors()[:3])
    finally:
        run.stop()
        shutil.rmtree(work, ignore_errors=True)
    return finish()


# ====================== part `vault` ======================

VQ = "My%20vault"
FOLDS = "Designer.vaultTray.look().folds.map(function(f){ return {kit: f.kit, hidden: f.hidden, open: f.open, all: f.all}; })"


def part_vault(a):
    import vault_reel_check as vr
    work = Path(tempfile.mkdtemp(prefix="hf-v36d-vault-", dir=TMP))
    run = work / "run"
    (run / "home").mkdir(parents=True)
    s = vr.PhotoWorld(run, a.port)
    s.env["STUDIO_FIRST_DESIGN_FOR_TESTS"] = "plain"
    try:
        group("(making three shoots and the vault)")
        vr.make_photo_world(s)
        os.environ["STUDIO_HOME"] = str(s.studio)
        os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
        sys.path.insert(0, str(SCRIPTS))
        import chrome_drive
        if not chrome_drive.find_chrome():
            skip("no Chrome on this computer")
            return finish()
        s.start()
        with chrome_drive.Chrome(work=str(work / "chrome"), size=(1280, 900)) as c:
            for kind in ("", "stories"):
                what = "stories designer" if kind else "carousel designer"
                c.open(s.url("/design.html?kit=" + VQ + ("&kind=stories" if kind else "")))
                c.wait_for("window.Designer && Designer.st && Designer.vaultTray && Designer.vaultTray.look().ready", 60)
                if kind:
                    time.sleep(0.5)
                    c.key("Escape")
                    time.sleep(0.4)
                f = c.js(FOLDS)
                case(f"{what}: with nothing added straight to the vault there is no \"Added to my vault\" group on the tray (hers, section 12); the three shoots are there",
                     f[0]["kit"] == "" and f[0]["hidden"] is True and f[0]["all"] == 0 and len(f) == 4 and all(not x["hidden"] for x in f[1:]), f)
                case(f"{what}: the hidden group takes no room on the page", c.js("document.querySelector('#thumbs details.vfold.mine').getBoundingClientRect().height") == 0)
            shutil.copyfile(s.content / vr.H / "Photos" / "beach-002.jpg", s.vault() / "Photos" / "added-by-me.jpg")
            code, out = s.cmd("vault.py", "relist")
            c.reload()
            c.wait_for("window.Designer && Designer.st && Designer.vaultTray && Designer.vaultTray.look().ready", 60)
            time.sleep(0.5)
            c.key("Escape")
            f = c.js(FOLDS)
            case("a photo put in the vault's own Photos folder: the group shows on top, open, with that photo", code == 0 and f[0]["kit"] == "" and f[0]["hidden"] is False and f[0]["open"] and f[0]["all"] == 1, (out[-200:], f))
            case("the page raised no error of its own", not c.page_errors(), c.page_errors()[:3])
    finally:
        s.stop()
        shutil.rmtree(work, ignore_errors=True)
    return finish()


def main():
    ap = argparse.ArgumentParser(description="Nicole's v36, the designers (Lane D)")
    ap.add_argument("part", choices=["rules", "rules-server", "page", "vault", "all"])
    ap.add_argument("--port", type=int, default=9960)
    a = ap.parse_args()
    if a.port in NEVER or a.port + 1 in NEVER:
        sys.exit("STOP: never ports 8790 to 8792 or 8799")
    if a.part == "rules":
        return part_rules(a.port)
    if a.part == "rules-server":
        return part_rules_server(a.port)
    if a.part == "page":
        return part_page(a)
    if a.part == "vault":
        return part_vault(a)
    rc = part_rules(a.port)
    rc = part_page(a) or rc
    return part_vault(a) or rc


if __name__ == "__main__":
    sys.exit(main())
