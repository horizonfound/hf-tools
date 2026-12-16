#!/usr/bin/env python3
"""The talking reel in v41: a library clip on a stretch, the photo bar that bounced back, a word click that stops,
the corner box framed on them, and Edit my video asking for the Assistant's full edit.

    python3 tests/v41_talking_check.py                  everything that needs no browser
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/v41_talking_check.py --chrome [--port 9760]
                                                        the same, and the real page in a hidden Chrome (ONE such test at a time)

What it holds, part by part (every "ours" was seen to fail with its fix taken out):
  the engine     box_crop, look_clean, box_region, me_box_default: sane numbers for 9:16, 16:9, a turned 4K phone video,
                 no face, a size nobody could read; the head is never cut off; always inside the video.
  CapCut         a talking reel with NO corner box is the very project version 21's builder wrote (the kept file
                 tests/fixtures/talking-reels-v21.json, made from main's capcut.py and talking.py before v41);
                 the corner box as a masked small copy: it lands exactly on the box, on whole frames, ONE place for
                 every corner photo (an older circle too), CapCut's own Rectangle or Circle read from its settings and
                 only ever read, the version 11 Circle pattern as it was; with no mask the whole small copy and the
                 one honest line.
  the record     a record as version 21 wrote it reads, and saving what is stored writes nothing; me_look field by
                 field (the counter rule; never in the reel's record; None starts it over; a stale page changes
                 nothing); the full edit's four states, `editing`, `status`; Edit my video marks it asked and a
                 pretend job leaves it asked; --replace keeps what it replaces; the Assistant never adds a zoom, a punch
                 in or a speed.
      ours       `editing` on a talking reel with no video stops and writes nothing (it left the page on "Editing
                 your video…" for good); a whole state looks for the face once when a reel has corner photos and
                 its video was never looked at (a version 21 reel: the preview and CapCut disagreed).
  the library    a library clip into a talking single post, end to end on a pretend library (a Mac: the pretend
                 photos are drawn with sips): libadd answers {key, name, from}; the save version 21's page sent is
                 refused and the v41 one is taken; Make finds the file; a file that has gone stops it in plain words.
  the words      every command and flag the two instruction parts name exists; the rules (never adds or rewrites a
                 word, never adds a zoom) are still there; no date, no name and no version number in what v41 added.
  the page       (--chrome) a real drag of a photo bar with words highlighted lands where it was dropped; a click on
                 a word pauses and stays paused; the spacebar plays and pauses; the corner box and its settings; Edit
                 my video's cards as the chat moves the edit on; text only ever as text; 1280, 800 and 390 px wide;
                 no page error.

What it never does: touch the real ~/.studio (STUDIO_HOME is a scratch folder; the real one is listed before and
after), /Volumes or ports 8790 to 8799; start the real transcriber; write into the real CapCut.
Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests"
SKILLS = ROOT / "plugins" / "the-engine" / "skills"
SCRIPTS = SKILLS / "studio-manager" / "scripts"
PARTS = SKILLS / "studio-manager" / "parts"
REEL = SKILLS / "assistant-make-a-reel" / "scripts"
CLI = SCRIPTS / "talking_rec.py"
CLIP = HERE / "fixtures" / "loud-tone-3s.mp4"
KEPT = HERE / "fixtures" / "talking-reels-v21.json"
MAC = sys.platform == "darwin"
SHOOT, SHORT = "2026-12-01 Beach day", "Beach day"
fails = skips = passes = 0

CHILD = "--library-child" in sys.argv        # the pretend library's own process: its scratch folders are handed to it
TMP = Path(sys.argv[sys.argv.index("--library-child") + 1] if CHILD else tempfile.mkdtemp(prefix="v41-talking-check-", dir="/private/tmp" if MAC else None)).resolve()
STUDIO = TMP / "studio"
HOME = TMP / "The Assistant"
CONTENT = HOME / "Your Content"
KIT = CONTENT / SHOOT
PRETEND = TMP / "pretend.json"
FACES = TMP / "faces.json"
REAL = Path.home() / (".stu" + "dio")
os.environ.update({"STUDIO_HOME": os.environ["STUDIO_HOME"] if CHILD else str(STUDIO), "PYTHONIOENCODING": "utf-8", "TALKING_NO_REAL": "1",
                   "TALKING_TRANSCRIBER": "pretend", "TALKING_PRETEND": str(PRETEND), "FACES_PRETEND": "none" if CHILD else str(FACES),
                   "STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off",
                   "ASSISTANT_TEST_TALKING_STORE": str(TMP / "capcut-never"), "REMINDERS_BACKEND": "none"})
for _k in ("ASSISTANT_NO_AVFOUNDATION", "ASSISTANT_NO_AFCONVERT", "ASSISTANT_TEST_TALK_LIMITS"):
    os.environ.pop(_k, None)


def real_listing():
    try:
        return sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in REAL.iterdir())
    except OSError:
        return None


REAL_BEFORE = real_listing()
ENV = dict(os.environ)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass


def check(name, cond, got=None):
    global fails, passes
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond or got is None else "\n        got: %r" % (got,)), flush=True)
    fails += 0 if cond else 1
    passes += 1 if cond else 0


def skip(name):
    global skips
    skips += 1
    print("SKIP  " + name, flush=True)


def near(a, b, tol=1e-6):
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(near(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(near(x, y, tol) for x, y in zip(a, b))
    if type(a) in (int, float) and type(b) in (int, float):
        return abs(a - b) < tol
    return a == b


def run(*args, **env):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, encoding="utf-8", env=dict(ENV, **env))


N = [0]


def jfile(d):
    N[0] += 1
    f = TMP / ("in%d.json" % N[0])
    f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return str(f)


TINY = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xdb\x00C\x00" + bytes([8] * 64) +
        b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x14\x00\x01" + bytes(15) +
        b"\xff\xc4\x00\x14\x10\x01" + bytes(15) + b"\xff\xda\x00\x08\x01\x01\x00\x00?\x00\x7f\xff\xd9")


def make_kit(folder, photos=8):
    """A pretend post kit with real (tiny) photos on its numbered list."""
    k = CONTENT / folder
    (k / ".kit").mkdir(parents=True)
    (k / "Photos").mkdir()
    (k / ".kit" / "kit.json").write_text(json.dumps({"name": folder.split(" ", 1)[1]}), encoding="utf-8")
    rows = []
    for i in range(1, photos + 1):
        f = k / "Photos" / ("IMG_%04d.jpg" % i)
        f.write_bytes(TINY)
        rows.append({"n": i, "file": str(f), "w": 24, "h": 30, "way": "tall"})
    (k / ".kit" / "sheet.json").write_text(json.dumps({"folder": str(k / "Photos"), "photos": rows}), encoding="utf-8")
    return k


# 0 OK 1 so 2 this 3 is 4 my 5 test. 6 It 7 backs 8 up 9 your 10 photos. 11 And 12 and 13 it 14 makes 15 reels.
SAID = "OK so this is my test. It backs up your photos. And and it makes reels.".split()
WORDS = [{"w": w, "start": round(i * 0.15, 3), "end": round(i * 0.15 + 0.1, 3), "conf": 0.9} for i, w in enumerate(SAID)]

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REEL))
import talking as T      # noqa: E402


# ====================================================================================== the engine
def engine_part():
    print("\nthe corner box's arithmetic (talking.py)")
    face = [0.4, 0.2, 0.2, 0.15]                      # a face box as the finder gives it: left, top, width, height
    sizes = {"9:16": (1080, 1920), "16:9": (1920, 1080), "a turned 4K phone video": (2160, 3840), "a square": (1080, 1080)}
    bad = []
    for label, (w, h) in sizes.items():
        for f in (face, None):
            crop = T.box_crop(f, w, h)
            if not (set(crop) == {"x", "y", "s"} and 0 < crop["s"] <= 1 + 1e-9 and crop["s"] * w <= min(w, h) + 1):
                bad.append(("crop", label, f, crop))
            for shape in T.BOX_ASPECT:
                for zoom in (T.LOOK_ZOOM[0], 1.0, T.LOOK_ZOOM[1]):
                    for dx, dy in ((0, 0), (0.5, 0.5), (-0.5, -0.5)):
                        rg = T.box_region(crop, {"shape": shape, "zoom": zoom, "dx": dx, "dy": dy}, w, h)
                        inside = rg["x"] >= -1e-6 and rg["y"] >= -1e-6 and rg["x"] + rg["w"] <= 1 + 1e-4 and rg["y"] + rg["h"] <= 1 + 1e-4 and rg["w"] > 0 and rg["h"] > 0
                        asp = (rg["h"] * h) / (rg["w"] * w)
                        if not inside or abs(asp - T.BOX_ASPECT[shape]) > 0.01:
                            bad.append((label, shape, zoom, dx, dy, rg, asp))
    check("for 9:16, 16:9, a turned 4K phone video and a square, with a face and with none, in every shape, zoom and move: "
          "the part of the video the box shows is inside the video and as tall as its shape asks", not bad, bad[:3])
    crop = T.box_crop(face, 1080, 1920)
    # the face is 216 px wide: the square is 216/0.44 = 490.9 px; it starts 0.75 face heights above the face box:
    # (0.2 - 0.75 x 0.15) x 1920 = 168 px down, so its middle is (168 + 245.45)/1920 = 0.2153 down
    check("framed on the face (worked by hand): the square is the face's width / 0.44 across, and starts 0.75 of a face above the face box, so the top of the head is in",
          near(crop, {"x": 0.5, "y": 0.2153, "s": 0.4545}, 2e-4) and (crop["y"] * 1920 - crop["s"] * 1080 / 2) < face[1] * 1920 - 0.5 * face[3] * 1920, crop)
    top_face = [0.4, 0.01, 0.2, 0.15]
    c2 = T.box_crop(top_face, 1080, 1920)
    check("a face at the very top of the video: the square stops at the video's top edge, never above it", near(c2["y"] * 1920 - c2["s"] * 1080 / 2, 0.0, 0.2), c2)
    check("no face (a PC, or none found): the sensible middle, the same square the circle shows with no face",
          T.box_crop(None, 1080, 1920) == T.circle_crop(None, 1080, 1920) and T.box_crop("x", 1080, 1920) == T.box_crop(None, 1080, 1920)
          and T.box_crop([0, 0, 0, 0], 1080, 1920) == T.box_crop(None, 1080, 1920))
    check("a size nobody could read: still an answer, never an error", T.box_crop(face, 0, 0) == dict(T.CIRCLE_NO_FACE) and T.box_crop(face, None, "x") == dict(T.CIRCLE_NO_FACE)
          and set(T.box_region(None, None, None, None)) == {"x", "y", "w", "h"})
    check("a look that is missing or wrong is the look as it starts: a square, at 1, not moved",
          T.look_clean(None) == T.LOOK_DEFAULT == {"shape": "sq", "zoom": 1.0, "dx": 0.0, "dy": 0.0} and T.look_clean({"shape": "hex", "zoom": "big", "dx": [], "me": 4}) == T.LOOK_DEFAULT)
    lk = T.look_clean({"shape": "tall", "zoom": 1e308, "dx": -9, "dy": 0.25, "me": {"x": 7, "y": -1, "w": 0}})
    check("every number of a look is held: the zoom to 0.6-1.8, a move to half the video either way, the box's place to the screen and its width to 12% at least",
          lk == {"shape": "tall", "zoom": 1.8, "dx": -0.5, "dy": 0.25, "me": {"x": 1.0, "y": 0.0, "w": 0.12}}, lk)
    d = T.me_box_default("sq")
    d2 = T.me_box_default("tall")
    # 30% of 1080 = 324 px wide, its left edge 54 px in; its bottom at 76.5% of 1920 = 1468.8 px
    check("where the box starts: 30% of the screen wide, 5% in from the left, its bottom at 76.5% of the height (above where Instagram's caption starts, 22% up from the bottom), a Rectangle going up from the same bottom",
          near((d["x"] - d["w"] / 2) * 1080, 54) and near(d["y"] * 1920 + d["w"] * 1080 / 2, 1468.8, 0.2) and d["w"] == 0.3
          and near(d2["y"] * 1920 + d2["w"] * 1080 * 1.25 / 2, 1468.8, 0.2) and 1468.8 < (1 - 0.22) * 1920, (d, d2))


# ====================================================================================== CapCut
def kept_plans():
    """The talking-reel plans whose projects version 21's builder wrote (tests/fixtures/talking-reels-v21.json was
    made from them with main's capcut.py and talking.py, commit 2aa725e, before v41 went in). None has a corner box."""
    ph = [{"path": "/pretend/Photos/a.jpg", "w": 1200, "h": 1500}, {"path": "/pretend/Photos/b wide.jpg", "w": 6000, "h": 4000}]

    def plan(shots, vw=1080, vh=1920, zooms=(), caps=True):
        return {"name": "t", "photos": [], "song": None, "hook": None, "files": [], "cover": None,
                "video": {"path": "/pretend/Talking/talk.mp4", "w": vw, "h": vh, "length": 10.0},
                "pieces": [{"from": 0.0, "to": 2.0, "speed": 1.0, "zoom": None, "sentence": 0, "at": 0.0, "dur": 2.0},
                           {"from": 3.0, "to": 5.0, "speed": 1.5, "zoom": None, "sentence": 1, "at": 2.0, "dur": 1.333},
                           {"from": 6.0, "to": 8.0, "speed": 1.0, "zoom": None, "sentence": 2, "at": 3.333, "dur": 2.0}],
                "zooms": list(zooms), "captions": [{"text": "hello there", "start": 0.0, "end": 1.0}, {"text": "you", "start": 1.0, "end": 1.6}] if caps else None,
                "cap_pos": {"x": 0.5, "y": 0.6} if caps else None, "cap_size": 1.2, "shots": shots}

    def sh(spot, at=0.0, dur=3.333, photos=None, video=None, pos=None):
        x = {"at": at, "dur": dur, "spot": spot, "pos": pos, "me": None, "photos": ph[:1] if photos is None else photos}
        if video:
            x["video"] = video
        return x
    vid = {"path": "/pretend/Footage/clip.mp4", "w": 1920, "h": 1080, "length": 9.0, "from": 1.0}
    return {
        "no photo at all": plan([]),
        "full screen": plan([sh("full")]),
        "left and right": plan([sh("left", 0.0, 2.0), sh("right", 2.0, 1.333, photos=ph)]),
        "center, where they dragged it": plan([sh("center", pos={"x": 0.2, "y": 0.3, "w": 0.5})]),
        "a Footage video, full screen, no captions": plan([sh("full", 2.0, 3.333, photos=[], video=vid)], caps=False),
        "a wide talking video with a photo": plan([sh("full", 3.333, 2.0)], vw=1920, vh=1080),
    }


def qt_string(text):
    """A string as Qt's settings write one inside a variant map: its type (10), its length in bytes, UTF-16."""
    raw = text.encode("utf-16-be")
    return b"\x00\x00\x00\x0a" + len(raw).to_bytes(4, "big") + raw


def qt_escape(blob):
    """Bytes as a Qt .ini writes them: printable ASCII as it is, everything else as a backslash escape; a hex digit
    straight after a \\x escape is escaped too (Qt's own rule)."""
    out, after_hex = [], False
    for b in blob:
        ch = chr(b)
        if b == 0:
            out.append("\\0")
            after_hex = False
        elif 32 <= b < 127 and ch not in '\\"' and not (after_hex and ch in "0123456789abcdefABCDEF"):
            out.append(ch)
            after_hex = False
        else:
            out.append("\\x%x" % b)
            after_hex = True
    return "".join(out)


def mask_ini(store, sections):
    """A pretend CapCut settings file beside a pretend projects folder, in Qt's own format (as tests/talking_v34_check.py
    writes it): one section a shape, its data a variant map."""
    ini = store.parent.parent / "Config" / "Modules" / "complex_video_mask.ini"
    ini.parent.mkdir(parents=True, exist_ok=True)
    text = ""
    for name, fields in sections.items():
        blob = b"\x00\x00\x00\x08" + len(fields).to_bytes(4, "big")
        for k, v in fields.items():
            raw = k.encode("utf-16-be")
            blob += len(raw).to_bytes(4, "big") + raw + qt_string(v)
        text += "[%s]\ndata=@Variant(%s)\n\n" % (name, qt_escape(blob))
    ini.write_text(text, encoding="utf-8")
    return ini


def box_plan(shots, vw=1080, vh=1920, **more):
    p = {"name": "t", "photos": [], "song": None, "hook": None, "files": [], "cover": None,
         "video": {"path": str(TMP / "talk.mp4"), "w": vw, "h": vh, "length": 10.0},
         "pieces": [{"from": 0.0, "to": 2.0, "speed": 1.0, "zoom": None, "sentence": 0, "at": 0.0, "dur": 2.0},
                    {"from": 3.0, "to": 5.0, "speed": 1.5, "zoom": None, "sentence": 1, "at": 2.0, "dur": 1.333},
                    {"from": 6.0, "to": 8.0, "speed": 1.0, "zoom": None, "sentence": 2, "at": 3.333, "dur": 2.0}],
         "zooms": [], "captions": None, "cap_pos": None, "cap_size": 1.0, "shots": shots}
    p.update(more)
    return p


def shot(spot, at=0.0, dur=3.333, me=None):
    return {"at": at, "dur": dur, "spot": spot, "pos": None, "me": me, "photos": [{"path": str(TMP / "p.jpg"), "w": 1200, "h": 1500}]}


def masked(d):
    ids = {m["id"]: m for m in d["materials"]["common_mask"]}
    out = []
    for t in d["tracks"]:
        for s in t["segments"]:
            mine = [ids[i] for i in (s.get("extra_material_refs") or []) if i in ids]
            if mine:
                out.append((s, mine))
    return out


def on_canvas(capcut, seg, rg, vw, vh):
    """Where the part `rg` of the small copy lands on the 1080x1920 canvas: (left, top, width, height) in px."""
    px = capcut.fit_scale(vw, vh) * seg["clip"]["scale"]["x"]
    cx = (seg["clip"]["transform"]["x"] + 1) / 2 * 1080
    cy = (1 - seg["clip"]["transform"]["y"]) / 2 * 1920
    return (cx + (rg["x"] - 0.5) * vw * px, cy + (rg["y"] - 0.5) * vh * px, rg["w"] * vw * px, rg["h"] * vh * px)


def capcut_part():
    print("\nthe CapCut project (written into a pretend folder, never seen in CapCut)")
    import capcut
    import capcut_even
    parts = capcut.load_parts()
    if MAC:
        kept = json.loads(KEPT.read_text(encoding="utf-8"))
        diff = [name for name, plan in kept_plans().items()
                if json.dumps(capcut_even.evened(capcut.build_talking(copy.deepcopy(plan), parts, None)[0]), sort_keys=True) != json.dumps(kept.get(name), sort_keys=True)]
        check("a talking reel with NO corner box is the very project version 21 wrote (6 kept projects: no photo, full screen, left and right, "
              "center where they dragged it, a Footage video, a wide talking video)", not diff and len(kept) == 6, diff)
        check("...and building one says nothing of a box", capcut.build_talking.box is None and capcut.build_talking.circle is None)
    else:
        skip("the kept version 21 projects are a Mac's (on a PC the builder adds this computer's name and CapCut's own font file)")
    store = TMP / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    store.mkdir(parents=True)
    rect_dir = TMP / "CapCut" / "User Data" / "Cache" / "effect" / "77" / "rect"
    circ_dir = TMP / "CapCut" / "User Data" / "Cache" / "effect" / "88" / "circ"
    rect_dir.mkdir(parents=True)
    circ_dir.mkdir(parents=True)
    check("no settings file beside the projects folder: CapCut names no Rectangle here", capcut.mask_resource(store, "Rectangle") is None)
    mask_ini(store, {"Circle": {"effectID": "88", "name": "Circle", "path": str(circ_dir), "resourceID": "8800"},
                       "Rectangle": {"effectID": "77", "name": "Rectangle", "path": str(rect_dir), "resourceID": "7700"}})
    listing = sorted(str(p.relative_to(TMP / "CapCut")) for p in (TMP / "CapCut").rglob("*"))
    rect, circ = capcut.mask_resource(store, "Rectangle"), capcut.mask_resource(store, "Circle")
    check("CapCut's own Rectangle and Circle are each read from its settings by their own section, never one for the other",
          rect == {"resource_id": "7700", "effect_id": "77", "path": str(rect_dir)} and circ == {"resource_id": "8800", "effect_id": "88", "path": str(circ_dir)}, (rect, circ))
    check("...the version 11 Circle is still found the way it was, and asking for a Rectangle leaves that as it was",
          capcut.circle_mask_resource(store) == circ and capcut.MASK_SECTION == "Circle" and capcut.mask_resource(store, "Hexagon") is None and capcut.MASK_SECTION == "Circle")
    check("...only ever read: nothing under CapCut's folder is made or changed", sorted(str(p.relative_to(TMP / "CapCut")) for p in (TMP / "CapCut").rglob("*")) == listing)

    face = [0.4, 0.2, 0.2, 0.15]
    bad, grids = [], []
    for label, (vw, vh) in (("9:16", (1080, 1920)), ("16:9", (1920, 1080)), ("a turned 4K phone video", (2160, 3840))):
        for shape in ("sq", "tall", "circ"):
            for f in (face, None):
                crop, look = T.box_crop(f, vw, vh), {"shape": shape}
                rg, me = T.box_region(crop, look, vw, vh), T.me_box_default(shape)
                d, _ = capcut.build_talking(box_plan([shot("pip")], vw, vh, box=crop, me_look=look, box_mask=circ if shape == "circ" else rect), parts, None)
                got = masked(d)
                if len(got) != 2 or capcut.build_talking.box != "mask":
                    bad.append((label, shape, "copies", len(got)))
                    continue
                seg, (m,) = got[0]
                left, top, w, h = on_canvas(capcut, seg, rg, vw, vh)
                want = ((me["x"] - me["w"] / 2) * 1080, me["y"] * 1920 - me["w"] * 1080 * T.BOX_ASPECT[shape] / 2, me["w"] * 1080, me["w"] * 1080 * T.BOX_ASPECT[shape])
                c = m["config"]
                ok = (near((left, top, w, h), want, 1.0)
                      and near(c["width"], rg["w"], 1e-5) and near(c["height"], rg["h"], 1e-5)
                      and near(c["centerX"], (rg["x"] + rg["w"] / 2 - 0.5) * 2, 1e-5) and near(c["centerY"], (0.5 - rg["y"] - rg["h"] / 2) * 2, 1e-5)
                      and m["resource_type"] == ("circle" if shape == "circ" else "rectangle") and m["resource_id"] == ("8800" if shape == "circ" else "7700")
                      and m["path"] == capcut.native(str(circ_dir if shape == "circ" else rect_dir))
                      and (c["roundCorner"] == (0.0 if shape == "circ" else capcut.BOX_ROUND)) and (shape != "circ" or c["aspectRatio"] == 1.0)
                      and seg["volume"] == 0.0 and seg["enable_video_mask"] is True and 0.05 < seg["clip"]["scale"]["x"] < 6)
                if not ok:
                    bad.append((label, shape, f, (left, top, w, h), want, c))
                us = [v for t in d["tracks"] for s in t["segments"] for v in (s["target_timerange"]["start"], s["target_timerange"]["duration"])]
                grids.append(all(abs(u / 1e6 * 30 - round(u / 1e6 * 30)) < 1e-3 for u in us))
                talk = d["tracks"][0]["segments"]
                if [s["target_timerange"] for s, _m in got] != [s["target_timerange"] for s in talk[:2]] or got[1][0]["speed"] != 1.5:
                    bad.append((label, shape, "the copies' frames or speed"))
    check("the corner box in CapCut, for 9:16, 16:9 and a turned 4K video, each shape, with a face and with none: the masked small copy is scaled and moved so the part "
          "of the video the box shows lands exactly on the box (324 px wide, 54 px from the left, its bottom 1468.8 px down), the mask is CapCut's own Rectangle "
          "(rounded 0.12) or Circle on that part, the copy is muted, and there is one copy on each piece of the stretch at that piece's frames and speed", not bad, bad[:2])
    check("...every time in those projects is on a whole frame", all(grids) and len(grids) == 18)
    check("...the Circle's and the Rectangle's patterns were not changed by building, and the Circle's is what version 11 wrote",
          capcut.CIRCLE_MASK["id"] == "" and capcut.CIRCLE_MASK["config"] == {"aspectRatio": 1.0, "centerX": 0.0, "centerY": 0.0, "expansion": 0.0, "feather": 0.0, "height": 1.0,
                                                                              "invert": False, "rotation": 0.0, "roundCorner": 0.0, "width": 1.0}
          and capcut.CIRCLE_MASK["resource_type"] == "circle" and capcut.RECT_MASK["resource_type"] == "rectangle" and capcut.RECT_MASK["config"]["roundCorner"] == 0.0
          and capcut.RECT_MASK["config"] is not capcut.CIRCLE_MASK["config"] or capcut.RECT_MASK["config"] == capcut.CIRCLE_MASK["config"])
    # ONE place for every corner photo: two corner stretches that carry places of their own, and an older circle
    crop = T.box_crop(face, 1080, 1920)
    look = {"shape": "tall", "zoom": 1.2, "dx": 0.01, "dy": 0.0, "me": {"x": 0.7, "y": 0.5, "w": 0.4}}
    shots = [shot("pip", 0.0, 2.0, me={"x": 0.2, "y": 0.2, "w": 0.2}), shot("circle", 2.0, 1.333, me={"x": 0.9, "y": 0.9, "w": 0.5}), shot("pip", 3.333, 2.0)]
    d, _ = capcut.build_talking(box_plan(shots, box=crop, me_look=look, box_mask=rect, circle=T.circle_crop(face, 1080, 1920), circle_mask=circ), parts, None)
    got = masked(d)
    rg = T.box_region(crop, look, 1080, 1920)
    places = {(round(on_canvas(capcut, s, rg, 1080, 1920)[0], 1), round(on_canvas(capcut, s, rg, 1080, 1920)[1], 1), round(on_canvas(capcut, s, rg, 1080, 1920)[2], 1)) for s, _m in got}
    check("ONE box for every corner photo: three corner stretches (one an older circle, two carrying places of their own) all sit where THEIR box is (40% wide, its middle at 70%, 50%), "
          "in their shape (a Rectangle), and the older circle is not drawn a second time as a circle",
          len(got) == 3 and places == {(round(0.7 * 1080 - 216, 1), round(0.5 * 1920 - 270, 1), 432.0)} and all(m[0]["resource_type"] == "rectangle" for _s, m in got)
          and capcut.build_talking.circle is None, (len(got), places))
    d, _ = capcut.build_talking(box_plan([shot("pip")], box=crop, me_look={"shape": "sq"}, box_mask=None), parts, None)
    small = [s for s in d["tracks"][-1]["segments"]]
    me = T.me_box_default("sq")
    check("CapCut names no mask for their shape: the reel is still made, with the WHOLE small copy where the box is (its width, its place), no mask anywhere, and the builder says so",
          capcut.build_talking.box == "plain" and d["materials"]["common_mask"] == [] and len(small) == 2 and near(small[0]["clip"]["scale"]["x"], 0.3)
          and near(small[0]["clip"]["transform"], capcut.canvas_xy(me["x"] * 1080, me["y"] * 1920)) and small[0]["volume"] == 0.0, small[0]["clip"])
    d, _ = capcut.build_talking(box_plan([shot("pip")], 0, 0, box=crop, me_look={"shape": "sq"}, box_mask=rect), parts, None)
    check("a talking video whose size nobody could read: no mask is written on a guess (the whole small copy), never an error", capcut.build_talking.box == "plain" and d["materials"]["common_mask"] == [])
    d, _ = capcut.build_talking(box_plan([shot("pip")], box=crop, me_look={"shape": "sq", "zoom": 1e308, "dx": "x", "me": {"x": 1e308, "y": -5, "w": 0}}, box_mask=rect), parts, None)
    (seg, (m,)), = masked(d)[:1]
    check("a look changed by hand (a zoom of 1e308, the box at 1e308 and 0 wide): every number is held, the project is still written",
          abs(seg["clip"]["transform"]["x"]) < 5 and abs(seg["clip"]["transform"]["y"]) < 5 and 0 < seg["clip"]["scale"]["x"] < 6 and 0 < m["config"]["width"] <= 1, seg["clip"])


# ====================================================================================== the record
V21_SHOTS = [{"a": 6, "b": 8, "ns": [2], "spot": "pip", "me": {"x": 0.3, "y": 0.8, "w": 0.4}}, {"a": 13, "b": 15, "ns": [3], "spot": "full"}]


def record_part():
    print("\nthe record (talking_rec.py), on a pretend kit")
    STUDIO.mkdir(parents=True)
    (STUDIO / "studio.json").write_text(json.dumps({"posts": {"home": str(HOME)}}), encoding="utf-8")
    make_kit(SHOOT)
    import talking_rec as TR
    import talking_page as TP
    import arrange
    eng = TR._engine()
    check("the test's own Assistant folder is the scratch one", Path(arrange.HOME) == STUDIO, str(arrange.HOME))
    rec_file = KIT / ".kit" / "talking.json"
    box_file = STUDIO / "talking-box.json"
    faces_file = KIT / ".kit" / TR.FACES

    def rec():
        return json.loads(rec_file.read_text(encoding="utf-8"))

    def save(saved, base=None, page="pageaaaaaaaa", kit=KIT):
        return TR.save_from_page(kit, {"base": TR._rev(rec()) if base is None else base, "page": page, "saved": saved})

    (KIT / "Talking").mkdir()
    shutil.copyfile(str(CLIP), str(KIT / "Talking" / "talk.mp4"))
    key = TR._key_of(KIT / "Talking" / "talk.mp4")
    TR.put_words(KIT, "talk.mp4", key, WORDS, info={"dur": 3.0, "w": 1080, "h": 1920}, first_cut=True)

    # ---- a record as version 21 wrote it: corner photos with places of their own, a zoom and a speed of theirs, no
    # full_edit, and no face ever looked for (version 21 looked only for a circle)
    def as_v21():
        d = rec()
        d.pop("full_edit", None)
        d["shots"] = copy.deepcopy(V21_SHOTS)
        d["zooms"] = [{"a": 6, "b": 8, "kind": "punch"}]
        d["speeds"] = [{"a": 13, "b": 15, "speed": 1.5}]
        rec_file.write_text(json.dumps(d), encoding="utf-8")
        for p in (KIT / ".kit").glob("talking-faces*"):
            p.unlink()
        if box_file.exists():
            box_file.unlink()
    as_v21()
    FACES.write_text(json.dumps({"00000%d.jpg" % i: {"w": 320, "h": 180, "faces": [[0.6, 0.25, 0.3, 0.2]]} for i in (1, 2, 3)}), encoding="utf-8")
    st = TR.state_for_page(KIT)
    check("a record version 21 made reads: its corner stretch with the place of its own still on it, its zoom, its speed; the page is told no full edit is under way, "
          "the corner box as it starts, and which square of the video it shows",
          st.get("ok") and st["shots"][0]["spot"] == "pip" and st["shots"][0]["me"] == {"x": 0.3, "y": 0.8, "w": 0.4} and len(st["zooms"]) == 1
          and "full_edit" not in st["rec"] and st["rec"]["me_look"] == T.LOOK_DEFAULT and set(st["box"]) == {"x", "y", "s"}, (st.get("shots"), st.get("rec", {}).get("me_look")))
    no_face = eng.box_crop(None, 1080, 1920)
    if MAC:
        e = (json.loads(faces_file.read_text(encoding="utf-8")).get("videos") or {}).get("talk.mp4") if faces_file.is_file() else None
        want = eng.box_crop([0.6, 0.25, 0.3, 0.2], 320, 180)
        check("OURS: that first whole state looked for the face, once (version 21 never had, for a corner photo), so the page's box is framed where Make it in CapCut will frame it",
              isinstance(e, dict) and e.get("face") == [0.6, 0.25, 0.3, 0.2] and st["box"] == want and st["box"] != eng.box_crop(None, 320, 180), (e, st["box"]))
        import talking_make
        plan = talking_make.plan_for(KIT)
        check("...the plan for CapCut carries that very square, their look, and leaves CapCut's own mask to be found by the folder it writes to",
              plan["box"] == st["box"] and plan["me_look"] == T.LOOK_DEFAULT and plan["box_mask"] is None, plan.get("box"))
        stamp = faces_file.stat().st_mtime_ns
        TR.state_for_page(KIT)
        TR.state_for_page(KIT)
        check("...and never again for that video: more whole states write nothing there, and the stills' scratch folder is gone",
              faces_file.stat().st_mtime_ns == stamp and not list((STUDIO / "talking" / "work").glob("face-*")))
        d = rec()
        d["shots"] = [V21_SHOTS[1]]
        rec_file.write_text(json.dumps(d), encoding="utf-8")
        faces_file.unlink()
        TR.state_for_page(KIT)
        check("...a reel with no corner photo is not looked at (nothing is written for it)", not faces_file.exists())
        as_v21()
        TR.state_for_page(KIT)
    else:
        check("on a PC there is no face finder: the box shows the sensible middle and the state is given all the same", st["box"] == no_face, st["box"])
    before = rec_file.read_bytes()
    code, ans = save({"shots": [dict(x, v=None, pos=None, **{"from": 0}) for x in st["shots"]], "zooms": st["zooms"], "cut": st["rec"]["cut"]})
    check("the page sending back exactly what a version 21 record holds writes nothing: the record is byte for byte what it was", code == 200 and rec_file.read_bytes() == before, (code, ans.get("words")))

    # ---- me_look: their corner box, field by field
    print("\nthe corner box's look, saved from the page")
    rev0 = TR._rev(rec())
    look = {"shape": "tall", "zoom": 1.2, "dx": 0.01, "dy": 0, "me": {"x": 0.3, "y": 0.7, "w": 0.3}}
    code, ans = save({"me_look": look})
    kept = json.loads(box_file.read_text(encoding="utf-8")) if box_file.is_file() else None
    check("a look is kept beside the Assistant's settings (talking-box.json), for every talking reel: never in a reel's record, which is byte for byte what it was, its counter too",
          code == 200 and kept == {"shape": "tall", "zoom": 1.2, "dx": 0.01, "dy": 0.0, "me": {"x": 0.3, "y": 0.7, "w": 0.3}} and rec_file.read_bytes() == before
          and ans["rev"] == rev0 and ans["rec"]["me_look"] == kept, (code, kept))
    other = make_kit("2026-12-02 Other shoot")
    (other / "Talking").mkdir()
    shutil.copyfile(str(CLIP), str(other / "Talking" / "o.mp4"))
    TR.put_words(other, "o.mp4", TR._key_of(other / "Talking" / "o.mp4"), WORDS, info={"dur": 3.0, "w": 1080, "h": 1920})
    check("...another shoot's talking reel is given the very same box", TR.state_for_page(other)["rec"]["me_look"] == kept)
    stamp = box_file.stat().st_mtime_ns
    code, ans = save({"me_look": look})
    check("the same look again writes nothing", code == 200 and box_file.stat().st_mtime_ns == stamp)
    wrong = [{"shape": "hex"}, {"zoom": 1.2}, {"shape": "sq", "zoom": "big"}, {"shape": "sq", "zoom": True}, {"shape": "sq", "dx": float("nan")},
             {"shape": "sq", "more": 1}, {"shape": "sq", "me": {"x": 0.5}}, {"shape": "sq", "me": {"x": 0.5, "y": 0.5, "w": "wide"}}, True, "sq", [1]]
    got = [save({"me_look": w})[0] for w in wrong]
    check("a look of the wrong shape is refused whole (a shape that isn't one, no shape, a zoom in words, True for a number, not a number, a field that isn't its, "
          "a place with a part missing or in words, something that is no look), in plain words, and nothing is written",
          got == [400] * len(wrong) and box_file.stat().st_mtime_ns == stamp and rec_file.read_bytes() == before, got)
    code, ans = save({"me_look": {"shape": "circ", "zoom": 1e300, "dx": 9, "dy": -9, "me": {"x": 9, "y": -9, "w": 9}}})
    check("numbers far outside are held, not refused: the zoom to 1.8, the moves to half the video, the box's place to the screen",
          code == 200 and ans["rec"]["me_look"] == {"shape": "circ", "zoom": 1.8, "dx": 0.5, "dy": -0.5, "me": {"x": 1.0, "y": 0.0, "w": 1.0}}, ans.get("rec", {}).get("me_look"))
    was = box_file.read_bytes()
    TR.change(KIT, lambda r: r.__setitem__("captions", False) or True)          # the chat changed the reel meanwhile
    code, ans = save({"me_look": {"shape": "sq"}}, base=rev0)
    check("a page that has not seen the newest record is told so (409) and its look is NOT written: the counter rule holds for the box as for every field",
          code == 409 and ans.get("why") == "newer" and box_file.read_bytes() == was, (code, ans.get("why")))
    code, ans = save({"me_look": {"shape": "sq"}, "captions": True, "cap_size": 2})
    r = rec()
    check("a look beside other fields in one save: the fields go into the record (the counter moves on by one), the look beside the settings, and the record never holds a me_look",
          code == 200 and r["captions"] is True and r["cap_size"] == 2 and "me_look" not in r and r["rev"] == rev0 + 2
          and json.loads(box_file.read_text(encoding="utf-8"))["shape"] == "sq", (code, sorted(r)))
    code, ans = save({"me_look": None})
    check("Put it back (a look of None) starts it over: the kept file goes, every reel is given the look as it starts, the stretch's own place is still on the record",
          code == 200 and not box_file.exists() and ans["rec"]["me_look"] == T.LOOK_DEFAULT and rec()["shots"][0]["me"] == {"x": 0.3, "y": 0.8, "w": 0.4}, ans.get("rec", {}).get("me_look"))
    code, ans = save({"me_look": None})
    check("...and again is nothing to do, not an error", code == 200 and not box_file.exists())
    box_file.write_text("{not json", encoding="utf-8")
    check("a kept look that can't be read is the look as it starts, never an error", TR.box_look() == T.LOOK_DEFAULT and TR.state_for_page(KIT)["rec"]["me_look"] == T.LOOK_DEFAULT)
    box_file.unlink()

    # ---- the full edit
    print("\nEdit my video asks for the Assistant's full edit")
    check("a reel from before has no full edit under way: the page shows it as it always did", TR.full_edit_state(rec()) is None and "full_edit" not in TR.state_for_page(KIT)["rec"])
    empty = make_kit("2026-12-03 No video")
    r = run("editing", "No video", "--step", "cut")
    check("OURS: `editing` on a talking reel with no video stops in plain words and writes NOTHING (before: it wrote a record that said 'being edited', "
          "and that page showed Editing your video… for good with Edit my video switched off)",
          r.returncode == 2 and r.stdout.startswith("STOP: ") and "no video yet" in r.stdout and "Nothing was changed" in r.stdout
          and not (empty / ".kit" / "talking.json").exists() and "Traceback" not in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run("editing", SHORT, "--step", "asked")
    check("only the Assistant's three steps can be said from the chat (cut, place, done): 'asked' is the page's own", r.returncode == 2 and "full_edit" not in rec())
    rev = rec()["rev"]
    code, ans = TP.start_from_page({"kit": SHOOT, "video": key})
    r1 = rec()
    check("Edit my video on a video that is already a script: nothing is transcribed again, and the reel is marked 'asked' (the page shows the line to copy and keeps the edit hidden until the Assistant says done)",
          code == 200 and ans == {"ok": True, "already": True} and r1["full_edit"]["state"] == "asked" and r1["rev"] == rev + 1 and r1["cut"] == json.loads(before)["cut"]
          and r1["shots"] == V21_SHOTS, (code, ans, r1.get("full_edit")))
    st = TR.state_for_page(KIT)
    check("...the page is told (rec.full_edit), and none of the edit is lost while it waits: every cut, photo and zoom is still in the state",
          st["rec"]["full_edit"]["state"] == "asked" and len(st["shots"]) == 2 and len(st["zooms"]) == 1 and st["rec"]["cut"] == r1["cut"])
    code, ans = TP.start_from_page({"kit": SHOOT, "video": "nope"})
    code2, ans2 = TP.start_from_page({"kit": "No such shoot", "video": key})
    check("a start that is refused marks nothing", code != 200 and code2 != 200 and not (empty / ".kit" / "talking.json").exists())
    seen = []
    for step in ("cut", "place", "done", "done"):
        was_rev = rec()["rev"]
        r = run("editing", SHORT, "--step", step)
        seen.append((r.returncode, rec()["full_edit"]["state"], rec()["rev"] - was_rev, r.stdout.strip()))
    check("`editing --step cut|place|done` moves it on, one line each, the counter on by one so the page sees it within its 3-second look; done said twice writes nothing the second time",
          [x[:3] for x in seen] == [(0, "cut", 1), (0, "place", 1), (0, "done", 1), (0, "done", 0)]
          and seen[0][3] == "The page now shows that you're editing (cutting)." and seen[2][3] == "The page now shows the edit.", seen)
    r = run("status", SHORT)
    check("`status` says where the full edit stands", "The full edit: done and showing on the page." in r.stdout, r.stdout)
    r = run("editing", SHORT, "--step", "cut", "--reel", "No such reel")
    check("`editing --reel` with a reel that isn't one of the shoot's stops and changes nothing", r.returncode == 2 and r.stdout.startswith("STOP: ") and rec()["full_edit"]["state"] == "done", r.stdout)
    r = run("editing", SHORT, "--step", "sideways")
    check("a step that isn't one is refused by the command itself", r.returncode == 2 and rec()["full_edit"]["state"] == "done")
    code, ans = save({"full_edit": {"state": "done"}})
    check("a page can never say where the full edit stands (it is not a field a save takes)", code == 400 and rec()["full_edit"]["state"] == "done")

    # ---- the full edit's own saves: the cut and the place, and what they may never add
    print("\nthe full edit's cut and place")
    run("editing", SHORT, "--step", "cut")
    zs, sp = rec()["zooms"], rec()["speeds"]
    code, ans = save({"cut": [[0, 4]]})                # a cut of THEIRS, made on the page
    r = run("cut", SHORT, "--file", jfile({"cut": [[0, 5], [11, 11]], "why": ["the warm-up"]}))
    check("the Assistant's cut over a cut that is THEIRS stops and asks first, as ever, in the full edit too", code == 200 and r.returncode == 2 and rec()["cut"] == [[0, 4]], r.stdout)
    r = run("cut", SHORT, "--file", jfile({"cut": [[0, 6]], "why": ["the warm-up"], "zooms": [{"a": 7, "b": 8, "kind": "punch"}],
                                           "speeds": [{"a": 7, "b": 8, "speed": 2}]}), "--replace")
    d = rec()
    check("the Assistant's cut can carry no zoom, punch in or speed: a file that names some is cut and NOTHING of them is written (their own zoom and speed are exactly as they were)",
          r.returncode == 0 and d["cut"] == [[0, 6]] and d["zooms"] == zs and d["speeds"] == sp, (r.stdout, d.get("zooms"), d.get("speeds")))
    check("...and --replace kept what it replaced (the cuts before it are in the record's 'replaced', dated)",
          isinstance(d.get("replaced"), list) and d["replaced"] and d["replaced"][-1].get("cut") == [[0, 4]], [x.get("cut") for x in d.get("replaced") or []])
    r = run("place", SHORT, "--file", jfile({"shots": [{"a": 7, "b": 8, "ns": [4], "spot": "full"}]}))
    check("placing over photos that are THEIRS (the version 21 corner stretch) stops and asks first, as ever, in the full edit too", r.returncode == 2 and rec()["shots"] == V21_SHOTS, r.stdout)
    r = run("place", SHORT, "--file", jfile({"shots": [{"a": 7, "b": 8, "ns": [4], "spot": "pip", "me": {"x": 0.5, "y": 0.5, "w": 0.5}, "zoom": "punch"}],
                                            "zooms": [{"a": 7, "b": 8, "kind": "slow"}], "speeds": [{"a": 7, "b": 8, "speed": 2}]}), "--replace")
    d = rec()
    check("the Assistant's place can carry no zoom or speed either: whatever the file says, the record's zooms and speeds are theirs, unchanged",
          d["zooms"] == zs and d["speeds"] == sp and (r.returncode != 0 or [x["spot"] for x in d["shots"]] == ["pip"]), (r.returncode, r.stdout[:200], d.get("zooms")))
    if r.returncode == 0:
        check("...and --replace kept the photos it replaced", any(x.get("shots") and x["shots"][0].get("ns") == [2] for x in d.get("replaced") or []), [x.get("shots") for x in d.get("replaced") or []][-2:])
    run("editing", SHORT, "--step", "done")
    check("the scratch Assistant folder holds nothing of theirs but the one corner box file's place (none now) and the stills' empty scratch folder",
          not box_file.exists() and not [p for p in (STUDIO / "talking").rglob("*") if p.is_file()] if (STUDIO / "talking").is_dir() else True)
    return TR, TP, key


def job_part(TR, TP):
    print("\na brand-new video: the script is made while the card waits (the pretend transcriber, a Mac)")
    if not MAC:
        return skip("the job that makes a script (a Mac here; a PC's own job is tests/pc_talking_real.py)")
    kit = make_kit("2026-12-04 Job test")
    (kit / "Talking").mkdir()
    shutil.copyfile(str(CLIP), str(kit / "Talking" / "said.mp4"))
    words = [{"w": w, "start": round(0.1 + i * 0.3, 3), "end": round(0.1 + i * 0.3 + 0.2, 3), "conf": 0.9} for i, w in enumerate("Testing testing. Um this this is it.".split())]
    PRETEND.write_text(json.dumps({"words": words, "ondevice": True}), encoding="utf-8")
    k = TR._key_of(kit / "Talking" / "said.mp4")
    code, ans = TP.start_from_page({"kit": kit.name, "video": k})
    seen, rec, end = set(), {}, time.time() + 120
    while time.time() < end:
        TR.settle(kit)
        try:
            rec = json.loads((kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = {}
        seen.add((rec.get("status"), (rec.get("full_edit") or {}).get("state")))
        if rec.get("status") in ("ready", "problem") and not TR.job_running(kit):
            break
        time.sleep(0.2)
    check("Edit my video on a new video starts the job and marks the reel 'asked' at once; the job's own saves leave it 'asked' all the way to a ready script "
          "(so the page never shows a quick edit in between)", code == 200 and ans.get("ok") is True and rec.get("status") == "ready"
          and (rec.get("full_edit") or {}).get("state") == "asked" and all(s == "asked" for _st, s in seen), (code, ans, sorted(map(str, seen)), rec.get("problem")))
    r = run("status", "Job test")
    check("`status` says it was asked for on the page", "The full edit: asked for on the page" in r.stdout, r.stdout)
    r = run("editing", "Job test", "--step", "done")
    shutil.copyfile(str(CLIP), str(kit / "Talking" / "other.mp4"))
    with open(str(kit / "Talking" / "other.mp4"), "ab") as f:
        f.write(b"\0" * 16)
    code, ans = TP.start_from_page({"kit": kit.name, "video": TR._key_of(kit / "Talking" / "other.mp4")})
    while time.time() < end:
        TR.settle(kit)
        rec = json.loads((kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
        if rec.get("status") in ("ready", "problem") and not TR.job_running(kit):
            break
        time.sleep(0.2)
    code2, ans2 = TP.start_from_page({"kit": kit.name, "video": k})
    rec = json.loads((kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
    check("another video, then back to the first (its script comes back, nothing transcribed again): each press asks for the full edit afresh",
          code == 200 and ans2 == {"ok": True, "back": True} and rec.get("video") == "said.mp4" and rec["full_edit"]["state"] == "asked", (ans, ans2, rec.get("full_edit")))


# ====================================================================================== Make it in CapCut
def maker_part(TR):
    print("\nMake it in CapCut with a corner box (a pretend CapCut folder)")
    import capcut
    import talking_make
    store = TMP / "CapCut2" / "User Data" / "Projects" / "com.lveditor.draft"
    store.mkdir(parents=True)
    TR.save_place(KIT, {"shots": [{"a": 7, "b": 8, "ns": [2], "spot": "pip"}, {"a": 13, "b": 15, "ns": [3], "spot": "full"}]}, replace=True)
    status = TMP / "make-status.json"
    cmd = [sys.executable, str(REEL / "talking_make.py"), "make", "--kit", str(KIT), "--store", str(store), "--ignore-open", "--status", str(status)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=ENV)
    check("made with no Rectangle in that CapCut: ONE line, the made line and then, honestly, that the corner box came in as a small copy of the whole video and how to frame it there",
          r.returncode == 0 and r.stdout.strip().startswith('Made "Beach day talking reel" in CapCut.') and r.stdout.strip().endswith(talking_make.BOX_PLAIN)
          and len(r.stdout.strip().splitlines()) == 1, r.stdout + r.stderr)
    cache = TMP / "CapCut2" / "User Data" / "Cache" / "effect" / "9" / "abc"
    cache.mkdir(parents=True)
    mask_ini(store, {"Rectangle": {"effectID": "9", "name": "Rectangle", "path": str(cache), "resourceID": "7700"}})
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=ENV)
    st = json.loads(status.read_text(encoding="utf-8")) if status.is_file() else {}
    draft = json.loads((store / st["project"] / capcut.draft_file_name()).read_text(encoding="utf-8")) if st.get("project") else {}
    masks = draft.get("materials", {}).get("common_mask", [])
    check("made with CapCut's Rectangle there: the made line alone, a NEW project (talking reel 2), and the Rectangle masks are in it, one per small copy",
          r.returncode == 0 and talking_make.BOX_PLAIN not in r.stdout and st.get("project") == "Beach day talking reel 2" and len(masks) >= 1
          and all(m["resource_type"] == "rectangle" and m["resource_id"] == "7700" for m in masks) and len(masked(draft)) == len(masks), r.stdout + r.stderr)
    us = [v for t in draft.get("tracks", []) for s in t["segments"] for v in (s["target_timerange"]["start"], s["target_timerange"]["duration"])]
    check("...every time in the written project is on a whole frame", us and all(abs(u / 1e6 * 30 - round(u / 1e6 * 30)) < 1e-3 for u in us))
    check("no path of CapCut's or of theirs was printed", str(TMP) not in r.stdout)


# ====================================================================================== the library clip
def library_part():
    print("\na library clip on a talking single post's words, end to end (a pretend library)")
    if not Path("/usr/bin/sips").exists():
        return skip("the pretend library's photos are drawn with the Mac's own sips: nothing to run on this computer")
    work = TMP / "library"
    (work / "home").mkdir(parents=True)
    env = dict(ENV, STUDIO_HOME=str(work / "one" / "studio"), HOME=str(work / "home"), STUDIO_FIRST_DESIGN_FOR_TESTS="plain", PHOTO_WORDS_PRETEND="none", FACES_PRETEND="none")
    drive = HERE / "v41_talking_check.py"
    r = subprocess.run([sys.executable, str(drive), "--library-child", str(work)], capture_output=True, text=True, encoding="utf-8", env=env)
    try:
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        got = {}
    if not got:
        return check("the pretend library could be made", False, (r.stdout + r.stderr)[-600:])
    clip = got.get("clip") or {}
    check("the library clip comes into the talking single post as a link, and the page is answered its Footage video's key, its NAME and where the clip starts (never a path)",
          got.get("libadd_code") == 200 and set(clip) == {"key", "name", "from"} and clip["name"] == "IMG_1234.mp4" and clip["from"] == 1.0 and str(work) not in json.dumps(got.get("libadd")), got.get("libadd"))
    check("the save version 21's page sent (the clip as {key: nothing}) is refused, as it was: that was the fault", got.get("v21") == 400, got.get("v21"))
    check("the save v41's page sends ({key, name}) is taken, and the stretch holds that Footage video from 1.0 s",
          got.get("v41") == 200 and got.get("shot", {}).get("v", {}).get("name") == "IMG_1234.mp4" and got.get("shot", {}).get("from") == 1.0, (got.get("v41"), got.get("shot")))
    check("Make it in CapCut finds the file: the plan names the post's own Footage copy, and the project is made in the pretend folder",
          got.get("plan_video") == "IMG_1234.mp4" and got.get("make") == 0 and "Made " in got.get("make_out", ""), (got.get("plan_video"), got.get("make_out")))
    check("the library's own file was never moved or changed (the post holds a link to it)", got.get("shoot_file_same") is True)
    check("with the post's video gone, Make stops in plain words before anything is written: no error text, no path, no new project",
          got.get("gone") == 2 and got.get("gone_out", "").startswith("STOP: A video in your talking reel isn't in the Footage folder anymore.")
          and "Traceback" not in got.get("gone_out", "") and str(work) not in got.get("gone_out", "") and got.get("projects_after") == got.get("projects_before"), got.get("gone_out"))


def library_child(work):
    """In a process of its own (its own scratch Assistant folder): the pretend library, the post, the clip. Prints one JSON line."""
    work = Path(work)
    import hashlib
    import vault_core_check as core
    s = core.Run(work, 9963)
    s.env.update({k: os.environ[k] for k in ("STUDIO_HOME", "HOME", "STUDIO_FIRST_DESIGN_FOR_TESTS", "PHOTO_WORDS_PRETEND", "FACES_PRETEND", "STUDIO_NO_WINDOWS_FOR_TESTS",
                                           "STUDIO_IDEAS_POPUP_FOR_TESTS", "TALKING_NO_REAL", "TALKING_TRANSCRIBER", "ASSISTANT_TEST_TALKING_STORE")})
    out = {}
    real_stdout, sys.stdout = sys.stdout, sys.stderr
    try:
        s.fake(s.target, "Fake beach", 8)
        shoot = next(d for d in s.content.iterdir() if "Fake beach" in d.name)
        (shoot / "Footage").mkdir(exist_ok=True)
        shutil.copyfile(str(CLIP), str(shoot / "Footage" / "IMG_1234.mp4"))
        (shoot / ".kit" / "reel-page.json").write_text(json.dumps({"moments": [{"id": "m1-aaaaaa", "video": "Footage/IMG_1234.mp4", "start": 1.0, "end": 2.5,
                                                                             "label": "Laughing", "photo": None, "keep": True}], "moments_at": time.time()}), encoding="utf-8")
        s.cmd("vault.py", "ensure")
        s.cmd("vault.py", "relist")
        import single_posts as SP
        import talking_rec as TR
        import talking_page as TP
        import talking_make
        cid = "c:%s:m1-aaaaaa" % shoot.name
        kit = SP.standing_kit("talking")
        (kit / "Talking").mkdir(exist_ok=True)
        shutil.copyfile(str(CLIP), str(kit / "Talking" / "me.mp4"))
        talk = SP._start_talk(kit, "Talking reel", "me.mp4")
        d = SP.load_posts(kit)
        d["posts"].append({"id": "aa11bb22cc33dd44", "name": "Talking reel", "made": SP._now(), "kind": "talking", "photos": [], "videos": ["me.mp4"], "talk": talk})
        SP.save_posts(kit, d)
        TR.put_words(kit, "me.mp4", TR._key_of(kit / "Talking" / "me.mp4"), WORDS, info={"dur": 3.0, "w": 1080, "h": 1920})
        code, ans = TP.libadd_from_page({"kit": kit.name, "ids": [cid]})
        out["libadd_code"], out["libadd"] = code, ans
        clip = (ans.get("clips") or {}).get(cid) or {}
        out["clip"] = clip

        def save(v):
            return TR.save_from_page(kit, {"base": TR.state_for_page(kit)["rev"], "page": "pageaaaaaaaa",
                                           "saved": {"shots": [{"a": 6, "b": 8, "ns": [], "v": v, "from": clip.get("from", 0), "spot": "full", "pos": None, "me": None}]}})
        out["v21"] = save({})[0]                       # JSON drops a key whose value is undefined: {key: undefined} arrives as {}
        code, ans = save({"key": clip.get("key"), "name": clip.get("name")})
        out["v41"], out["shot"] = code, (ans.get("shots") or [None])[0]
        plan = talking_make.plan_for(kit)
        out["plan_video"] = Path(((plan["shots"] or [{}])[0].get("video") or {}).get("path", "")).name
        store = work / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
        store.mkdir(parents=True)
        cmd = [sys.executable, str(REEL / "talking_make.py"), "make", "--kit", str(kit), "--store", str(store), "--ignore-open"]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=s.env)
        out["make"], out["make_out"] = r.returncode, r.stdout
        src = shoot / "Footage" / "IMG_1234.mp4"
        out["shoot_file_same"] = hashlib.sha256(src.read_bytes()).hexdigest() == hashlib.sha256(CLIP.read_bytes()).hexdigest()
        out["projects_before"] = sorted(p.name for p in store.iterdir())
        os.unlink(str(kit / "Footage" / clip["name"]))
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=s.env)
        out["gone"], out["gone_out"] = r.returncode, r.stdout + r.stderr
        out["projects_after"] = sorted(p.name for p in store.iterdir())
        out["shoot_file_same"] = out["shoot_file_same"] and src.is_file()
    finally:
        sys.stdout = real_stdout
    print(json.dumps(out))
    return 0


# ====================================================================================== the words the Assistant reads
def words_part():
    print("\nthe instructions (parts/talking-reel.md and parts/pages/talking-reel.md)")
    part = (PARTS / "talking-reel.md").read_text(encoding="utf-8")
    tour = (PARTS / "pages" / "talking-reel.md").read_text(encoding="utf-8")
    helps = {}

    def help_of(cmd):
        if cmd not in helps:
            r = run(cmd, "--help")
            helps[cmd] = r.stdout if r.returncode == 0 else None
        return helps[cmd]
    named = sorted(set(re.findall(r"talking_rec\.py ([a-z-]+)", part + tour)))
    missing = [c for c in named if help_of(c) is None]
    check("every talking_rec.py command the two parts name exists (%s)" % ", ".join(named), not missing and "editing" in named, missing)
    flags = sorted({(c, f) for c, rest in re.findall(r"talking_rec\.py ([a-z-]+)((?: \"<[^>]+>\"| --[a-z-]+(?: [a-z|]+)?)*)", part + tour) for f in re.findall(r"--[a-z-]+", rest)})
    wrong = [(c, f) for c, f in flags if help_of(c) is None or f not in help_of(c)]
    check("...and every flag written beside one is that command's own (%d pairs)" % len(flags), not wrong and ("editing", "--step") in flags, wrong)
    check("`editing` takes exactly cut, place, done, and --reel, as the part says", all(w in (help_of("editing") or "") for w in ("{cut,place,done}", "--reel")) and "--step cut|place|done" in part)
    check("the line the page hands over is in the part word for word, with its two endings", '"Edit my talking reel for <shoot>"' in part and '". About the visuals: <their note>"' in part and '", just the cuts"' in part)
    import talking_page
    w = talking_page.page_words() if hasattr(talking_page, "page_words") else talking_page.WORDS
    check("...and they are the page's own lines", w["line_vis"] == "Edit my talking reel for {short}" and w["line_vis_note"] == "Edit my talking reel for {short}. About the visuals: {note}"
          and w["line_cuts"] == "Edit my talking reel for {short}, just the cuts")
    check("the rules still stand in the part: it never adds or rewrites a word, and never adds a zoom, a punch in or a speed (in the full edit too)",
          "never add" in part and "You never add a zoom, never change a speed" in part and "you never add a zoom, a punch in or a speed" in part
          and "never write one into the record" in part, None)
    check("OURS: the part says what to do with a full edit that was cut off (the page stays on Editing your video… until --step done), and that `editing` stops on a reel with no video",
          "A full edit that was cut off." in part and "`--step done`" in part and "no video yet stops and changes nothing" in part)
    box = part[part.index("## You in the corner box"):part.index("## You in a circle")]
    edit = part[part.index('- **"Edit my talking reel for <shoot>"**'):part.index('- **"Cut my talking reel and place the photos')]
    v41 = box + edit + tour
    found = re.findall(r"Nicole|Dustin|\bv4[01]\b|mock-up|\b(?:Nov|Dec|Oct|Jan) \d{1,2}\b", v41)
    check("what v41 added to the two parts carries no name, no date and no version number", not found, found)
    check("the tour says a click on a word stops there (it said 'plays from there'), and the page's own line says so too",
          "A click on a word goes to it and stops there" in tour and "plays from there" not in tour and "Click any word to go to it; the spacebar plays and pauses." in w["s2_say"])
    check("the part says honestly that nobody has seen the corner box open in CapCut, and what happens with no mask and with no face",
          "Nobody has seen one open in CapCut yet" in box and "With no mask to use" in box and "on a PC, or with no face found" in box)
    html = talking_page.page_html(SHOOT)
    check("the page carries the three v41 cards and the waiting step 2, every line of words written as text by the server",
          all(("id='%s'" % i) in html for i in ("ask2", "edWork", "edDone", "wait2", "editLine", "copyEdit")) and "Copy this into the chat, and the Assistant edits your video." in html)


# ====================================================================================== the page, in a hidden Chrome
PAGE_HELPERS = r"""
window.__box = function(){                           // the corner box as a person sees it, as parts of the phone
  var v = document.getElementById('vid'), s = document.getElementById('screen').getBoundingClientRect(), cp = v.style.clipPath || v.style.webkitClipPath || '';
  var r = v.getBoundingClientRect(), m = (function(cp){ if (cp.indexOf('inset(') !== 0) return null; var a = cp.slice(6).split(' round ')[0].split(')')[0].trim().split(' ').map(parseFloat), T = a[0], R = a.length > 1 ? a[1] : T, B = a.length > 2 ? a[2] : T, L = a.length > 3 ? a[3] : R; return [0, T, R, B, L]; })(cp), c = /^circle\(([-+0-9.e]+)px at ([-+0-9.e]+)px ([-+0-9.e]+)px\)/.exec(cp);
  if (m) return {kind: 'inset', l: (r.left + +m[4] - s.left) / s.width, t: (r.top + +m[1] - s.top) / s.height, w: (r.width - +m[4] - +m[2]) / s.width, h: (r.height - +m[1] - +m[3]) / s.height, pip: document.getElementById('screen').classList.contains('pip')};
  if (c) return {kind: 'circle', l: (r.left + +c[2] - +c[1] - s.left) / s.width, t: (r.top + +c[3] - +c[1] - s.top) / s.height, w: 2 * +c[1] / s.width, h: 2 * +c[1] / s.height, pip: true};
  return {kind: 'none', cp: cp};
};
window.__segs = function(){ return Array.from(document.querySelectorAll('#script .seg')).map(function(g){ return +g.getAttribute('data-a'); }).filter(function(a, i, l){ return l.indexOf(a) === i; }); };
window.__shown = function(id){ var e = document.getElementById(id); return !!e && !e.hidden && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().height > 0; };
window.__wide = function(){ return [document.documentElement.scrollWidth, window.innerWidth]; };
"""


def still_then_click(c, sel, seconds=15):
    """ours (v22 ci2): press `sel` once the page has stopped scrolling (still for half a second). The page glides by
    itself after some presses; a press aimed mid-glide lands on whatever slid under it. AIM_DELAY_FOR_TESTS (seconds)
    puts a slow computer's gap between aiming and pressing, to show the wait is what keeps the press on target."""
    end = time.time() + seconds
    y, still = c.js("window.scrollY"), time.time()
    while time.time() - still < 0.5 and time.time() < end:
        time.sleep(0.05)
        now = c.js("window.scrollY")
        if now != y:
            y, still = now, time.time()
    x, yy = c.point(sel)
    time.sleep(float(os.environ.get("AIM_DELAY_FOR_TESTS") or 0))
    c.click((x, yy))


def page_part(port):
    print("\nthe real page, in a hidden Chrome")
    import chrome_drive
    import talking_page_check as t          # the page tests' own pretend kit and page server, on this test's scratch folders
    import talking_page_preview as tpp
    if not chrome_drive.find_chrome():
        return skip("the page in a hidden Chrome: no Chrome on this computer")
    if any(q in chrome_drive.NEVER_PORTS or 8790 <= q <= 8799 for q in range(port, port + 10)):
        return check("the port is not one a person's own page server uses", False, port)
    s = t.Setup(TMP, port)
    s.make()
    box_file = STUDIO / "talking-box.json"
    kit_name, words = tpp.KIT, tpp.WORDS
    short = kit_name[11:]

    def rec():
        return s.rec(kit_name) or {}

    try:
        s.start()
        tpp.make(t, s)
        with chrome_drive.Chrome(work=str(TMP / "chrome"), size=(1280, 1100)) as c:
            c.init_script("window.__dialogs = 0; ['alert','confirm','prompt'].forEach(function(k){ window[k] = function(){ window.__dialogs++; return true; }; });")
            c.init_script(tpp.HELPERS)
            c.init_script(PAGE_HELPERS)
            c.clear_errors()
            t.open_page(c, s, kit_name)
            c.wait_for("document.getElementById('vid').readyState >= 1", 20)

            def save_js(body):
                c.js("Promise.resolve(window.Talk.save(%s)).then(function(){ return 1; })" % json.dumps(body))

            def paused():
                return c.js("document.getElementById('vid').paused")

            def now():
                return c.js("document.getElementById('vid').currentTime")

            check("a reel from before v41 opens as it always did: the script, the preview and the Make bar show, no card about the full edit",
                  c.js("window.Talk.ready() && window.Talk.edState() === null") and c.js("__shown('editStep') && !__shown('ask2') && !__shown('edWork') && !__shown('edDone') && !__shown('wait2')")
                  and c.js("getComputedStyle(document.getElementById('dock')).display") != "none")

            # ---- a click on a word stops there
            c.js("window.Talk.togglePlay()")
            c.wait_for("!document.getElementById('vid').paused", 10)
            c.click('#script span[data-i="8"]')
            c.wait_for("document.getElementById('vid').paused", 5)
            time.sleep(0.5)
            check("a click on a word while it plays pauses it and goes to just before that word, and it stays paused (only the spacebar or play plays)",
                  paused() and abs(now() - (words[8]["start"] - 0.05)) < 0.06, (paused(), now(), words[8]["start"]))
            c.click('#script span[data-i="14"]')
            time.sleep(0.4)
            check("a click on another word while paused goes there and still does not play", paused() and abs(now() - (words[14]["start"] - 0.05)) < 0.06, (paused(), now()))
            c.js("document.activeElement && document.activeElement.blur()")
            c.key("Space")
            c.wait_for("!document.getElementById('vid').paused", 5)
            c.key("Space")
            c.wait_for("document.getElementById('vid').paused", 5)
            check("the spacebar plays, and the spacebar again pauses", paused())

            # ---- a photo bar dragged while words are highlighted lands where it was dropped
            save_js({"shots": [{"a": 1, "b": 3, "ns": [1], "v": None, "from": 0, "spot": "full", "pos": None, "me": None}]})
            c.wait_for("__segs().length === 1 && __segs()[0] === 1", 10)
            a_, b_ = c.rect('#script span[data-i="13"]'), c.rect('#script span[data-i="15"]')
            c.drag((a_["x"] + 2, a_["cy"]), (b_["right"] - 2, b_["cy"]), steps=8)
            sel = c.js("String(window.getSelection()).trim()")
            was = c.js("window.Talk.rev")
            g, w9 = c.rect('#script .seg[data-a="1"]'), c.rect('#script span[data-i="9"]')
            c.drag((g["cx"], g["cy"]), (w9["cx"], w9["cy"]), steps=10, check=False)
            c.wait_for("window.Talk.rev !== %d" % was, 10, tell="document.getElementById('toast').textContent")
            time.sleep(0.3)
            sh = (rec().get("shots") or [{}])[0]
            check("a photo bar dragged to other words while words were still highlighted is saved there AND drawn there at once (it used to be drawn back where it was until the highlight went: it 'bounced back')",
                  bool(sel) and sh.get("a") not in (None, 1) and c.js("__segs()") == [sh.get("a")], (sel, sh.get("a"), c.js("__segs()")))
            check("...pressing the bar let go of the highlight, and nothing was cut or added by it", c.js("String(window.getSelection()).trim()") == "" and len(rec().get("shots") or []) == 1
                  and sh.get("ns") == [1] and sh.get("b") - sh.get("a") == 2, sh)

            # ---- the corner box
            a0 = sh["a"]
            save_js({"shots": [dict(sh, v=None, pos=None, me={"x": 0.8, "y": 0.2, "w": 0.2}, spot="pip", **{"from": 0})]})
            c.wait_for("window.Talk.SH.length === 1 && window.Talk.SH[0].spot === 'pip'", 10)
            c.js("window.__at(%r)" % (words[a0]["start"] + 0.02))
            c.wait_for("__box().kind === 'inset'", 10, tell="JSON.stringify(__box())")
            bx = c.js("__box()")
            sq = c.js("document.getElementById('screen').clientWidth / document.getElementById('screen').clientHeight")
            check("Full screen, you in the corner: a box 30% of the phone wide, square, 5% in from the left, its bottom 76.5% down (above Instagram's caption), whatever place the stretch itself carried",
                  bx["pip"] and near(bx["l"], 0.05, 0.006) and near(bx["w"], 0.30, 0.006) and near(bx["h"], 0.30 * sq, 0.006) and near(bx["t"] + bx["h"], 0.765, 0.006), bx)
            c.click('#script .seg[data-a="%d"]' % a0, check=False)
            c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
            chips = c.js("Array.from(document.querySelectorAll('#pmenu .pm-box [data-box]')).map(function(b){ return [b.getAttribute('data-box'), b.textContent, b.classList.contains('on')]; })")
            spots = c.js("Array.from(document.querySelectorAll('#pmenu > .pm-s .chip')).map(function(b){ return b.textContent; })")
            check("the photo's menu has ONE corner choice and, under it, Your corner box: Square (on), Rectangle, Circle; no separate circle choice",
                  chips == [["sq", "Square", True], ["tall", "Rectangle", False], ["circ", "Circle", False]] and "Full screen, you in the corner" in spots
                  and "Full screen, you in a circle" not in spots and c.js("document.querySelector('#pmenu .pm-bh').textContent") == "Your corner box", (chips, spots))
            rev = c.js("window.Talk.rev")
            c.click('#pmenu [data-box="tall"]')
            c.wait_for("__box().h > %r" % (bx["h"] * 1.15), 10, tell="JSON.stringify(__box())")
            b2 = c.js("__box()")
            kept = json.loads(box_file.read_text(encoding="utf-8")) if box_file.is_file() else None
            check("Rectangle: the box grows up from the same bottom (4:5), it is kept for every talking reel (not in this reel's record, whose counter did not move), and the menu stays open",
                  near(b2["h"], 0.30 * sq * 1.25, 0.008) and near(b2["t"] + b2["h"], 0.765, 0.008) and (kept or {}).get("shape") == "tall" and "me_look" not in rec()
                  and c.js("window.Talk.rev") == rev and c.js("document.getElementById('pmenu').classList.contains('open')"), (b2, kept))
            scr = c.rect("#screen")
            x0, y0 = scr["x"] + (b2["l"] + b2["w"] / 2) * scr["w"], scr["y"] + (b2["t"] + b2["h"] / 2) * scr["h"]
            c.drag((x0, y0), (x0 + 60, y0 - 40), steps=6, check=False)
            c.wait_for("(window.Talk.REC.me_look || {}).me", 10)
            b3 = c.js("__box()")
            kept = json.loads(box_file.read_text(encoding="utf-8"))
            check("dragging the box on the phone moves it (60 px right, 40 px up), for every corner photo: its place is kept with the look, the stretch's own place is as it was, and the press on the phone left the menu open",
                  near(b3["l"] - b2["l"], 60 / scr["w"], 0.01) and near(b3["t"] - b2["t"], -40 / scr["h"], 0.01) and isinstance(kept.get("me"), dict)
                  and rec()["shots"][0]["me"] == {"x": 0.8, "y": 0.2, "w": 0.2} and c.js("document.getElementById('pmenu').classList.contains('open')"), (b2, b3, kept))
            c.click('#pmenu [data-box="circ"]')
            c.wait_for("__box().kind === 'circle'", 10, tell="JSON.stringify(__box())")
            check("Circle: the same box, round", json.loads(box_file.read_text(encoding="utf-8")).get("shape") == "circ")
            c.js("Array.from(document.querySelectorAll('#pmenu .pm-link')).filter(function(b){ return b.textContent === 'Put it back'; })[0].click()")
            c.wait_for("__box().kind === 'inset' && Math.abs(__box().l - 0.05) < 0.01", 10, tell="JSON.stringify(__box())")
            check("Put it back: the look and the box's place start over (nothing is kept any more), and the menu closes",
                  not box_file.exists() and not c.js("document.getElementById('pmenu').classList.contains('open')"))
            save_js({"shots": [dict(rec()["shots"][0], v=None, pos=None, spot="circle", **{"from": 0})]})
            c.wait_for("window.Talk.SH[0].spot === 'circle'", 10)
            c.js("window.__at(%r)" % (words[a0]["start"] + 0.02))
            check("an older 'you in a circle' stretch is drawn as their one corner box, in the same place", c.js("__box().kind") == "inset" and near(c.js("__box().l"), 0.05, 0.006), c.js("__box()"))
            wide = {}
            for wpx in (1280, 800):
                c.desktop(size=(wpx, 1000))
                time.sleep(0.3)
                wide[wpx] = c.js("__wide()")
            c.phone()
            time.sleep(0.3)
            wide[390] = c.js("__wide()")
            c.desktop()
            check("no sideways scroll with the edit showing, 1280, 800 and 390 px wide", all(v[0] <= v[1] + 1 for v in wide.values()), wide)

            # ---- Edit my video asks for the full edit
            before = rec()
            c.js("document.getElementById('startBtn').scrollIntoView({block: 'center'})")
            check("Edit my video can be pressed on a video that is already a script", not c.js("document.getElementById('startBtn').disabled"))
            c.click("#startBtn")
            c.wait_for("window.Talk.edState() === 'asked' && __shown('ask2')", 15, tell="document.getElementById('status').textContent")
            line = c.text("#editLine")
            check("Edit my video: the dark card with the line to copy shows; the edit, the Make bar and the timeline are hidden and step 2 says to wait; nothing says 'working' (nobody has pasted anything yet)",
                  c.text("#ask2 .h") == "Copy this into the chat, and the Assistant edits your video." and line == "Edit my talking reel for %s, just the cuts" % short
                  and c.js("!__shown('editStep') && !__shown('capStep') && !__shown('tl') && __shown('wait2') && !__shown('edWork') && !__shown('edDone') && !__shown('ready')")
                  and c.js("getComputedStyle(document.getElementById('dock')).display") == "none" and "Your edited video shows up here when it's done." in c.text("#wait2"), (line, c.text("#wait2")))
            r1 = rec()
            check("...and nothing of their edit was touched by the press: the cuts and photos in the record are what they were",
                  r1.get("cut") == before.get("cut") and r1.get("shots") == before.get("shots") and r1["full_edit"]["state"] == "asked")
            # ours (v22 ci2): Edit my video glides the page to the card by itself (its own smooth scroll). On GitHub's slow
            # Mac the press below was aimed while that glide was still going and landed on the script under it, so
            # Cuts and visuals was never pressed. A person presses what they see: wait for the page to stop first.
            still_then_click(c, "#whoAsst")
            c.wait_for("document.getElementById('editLine').textContent === %s" % json.dumps("Edit my talking reel for %s" % short), 10, tell="document.getElementById('editLine').textContent")
            note = "open on <b>my</b> favorite & \"best\" photo"
            c.set_value("#visNote", note)
            c.wait_for("document.getElementById('editLine').textContent.indexOf('About the visuals') > 0", 5)
            check("Cuts and visuals, with a note: the line carries their note word for word, as text (a <b> in it is shown, never run), and the card says it follows the note",
                  c.text("#editLine") == "Edit my talking reel for %s. About the visuals: %s" % (short, note) and c.js("document.getElementById('editLine').children.length") == 0
                  and "following your note" in c.text("#askSay"), c.text("#editLine"))
            c.click("#copyEdit")
            time.sleep(0.4)
            copied = c.js("document.getElementById('copyEdit').classList.contains('done')")
            check("Copy says Copied only when it really copied, and then the line under it says what to do next",
                  (copied and c.text("#copyEdit") == "Copied" and c.js("__shown('askAfter')")) or (not copied and c.text("#copyEdit") == "Copy" and not c.js("__shown('askAfter')")), (copied, c.text("#copyEdit")))
            c.phone()
            time.sleep(0.3)
            w390 = c.js("__wide()")
            c.desktop()
            check("the card fits a 390 px wide page with no sideways scroll", w390[0] <= w390[1] + 1, w390)
            time.sleep(1.0)                              # the note's own quiet save (0.7 s after the last key)
            r = run("editing", short, "--step", "cut")
            t.poll(c, True)
            c.wait_for("window.Talk.edState() === 'cut' && __shown('edWork')", 10)
            check("the Assistant says it started (editing --step cut): the card turns to Editing your video…, the words are ticked and the cut is the step under way, and Edit my video is off while it edits",
                  r.returncode == 0 and c.js("!__shown('ask2') && __shown('wait2') && !__shown('editStep')") and c.js("document.getElementById('edWords').className") == "ok"
                  and c.js("document.getElementById('edCut').className") == "now" and c.js("document.getElementById('startBtn').disabled") is True, r.stdout)
            run("editing", short, "--step", "place")
            t.poll(c, True)
            c.wait_for("window.Talk.edState() === 'place'", 10)
            check("--step place: the cut is ticked and the placing is the step under way", c.js("document.getElementById('edCut').className") == "ok" and c.js("document.getElementById('edPlace').className") == "now")
            run("editing", short, "--step", "done")
            t.poll(c, True)
            c.wait_for("window.Talk.edState() === 'done' && window.Talk.ready()", 10)
            check("--step done: Your edit is ready below, the script, the preview, the timeline and the Make bar are back, and Edit my video can be pressed again",
                  c.js("__shown('edDone') && __shown('editStep') && __shown('tl') && !__shown('wait2') && !__shown('edWork') && !__shown('ask2')")
                  and c.text("#edDone .h") == "Your edit is ready below." and c.js("getComputedStyle(document.getElementById('dock')).display") != "none"
                  and c.js("document.getElementById('startBtn').disabled") is False)
            check("no page error, no dialog, and nothing asked of the internet, start to finish", not c.page_errors() and c.js("window.__dialogs") == 0 and not c.outside_requests(),
                  (c.page_errors()[:3], c.outside_requests()[:3]))
    except Exception as e:  # noqa: BLE001  (a step that could not be driven is a FAIL with what it was, never a crash that hides the rest)
        check("the page part ran to its end", False, "%s: %s" % (e.__class__.__name__, str(e)[:400]))
    finally:
        s.stop()
        chrome_drive.stop_all()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--chrome", action="store_true", help="also drive the real page in a hidden Chrome (run alone, under the guard)")
    ap.add_argument("--port", type=int, default=9760)
    ap.add_argument("--library-child", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.library_child:
        return library_child(a.library_child)
    try:
        engine_part()
        capcut_part()
        TR, TP, _key = record_part()
        maker_part(TR)
        job_part(TR, TP)
        library_part()
        words_part()
        if a.chrome:
            page_part(a.port)
        else:
            skip("the page in a hidden Chrome (asked for with --chrome)")
    finally:
        check("the real Assistant folder on this computer is exactly as it was", real_listing() == REAL_BEFORE)
        if not fails:
            shutil.rmtree(str(TMP), ignore_errors=True)
        else:
            print("kept: %s" % TMP, flush=True)
    print("\n%d passed, %d failed, %d skipped." % (passes, fails, skips))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
