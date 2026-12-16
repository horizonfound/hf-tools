#!/usr/bin/env python3
"""Nicole's v41, the + New post kit box and the post kit page: you can see the photos you add.

    python3 tests/guard.py 3000 python3 tests/v41_box_check.py [--port 9871] [--work <a folder to keep>] [--chrome]

On the pretend Assistant tests/home_v28_check.py builds (two pretend post kits drawn with sips, a scratch STUDIO_HOME, a
pretend folder of finished photos; the computer's own windows answered by STUDIO_PICK_FILES_FOR_TESTS and
STUDIO_PICK_FOLDER_FOR_TESTS; nothing of the real ~/.studio, no /Volumes, no window on the screen):
  * her words: the button is "Add photos and videos" everywhere a line names it, the box says what is coming in
    (photos, videos, or both), and the lines that say what was added reach the page's script;
  * the small pictures the box shows: made once, 320 px, in the tray's own folder under the Assistant's home (never
    beside the photo), an iPhone HEIC too, none for a file that has gone (and no scratch left behind), none for a
    video; a box holds at most TRAY_MOST files and says so; an old tray is cleared with its pictures;
  * the routes, by request: a chosen folder comes back as ids, names and kinds (never a path) with how many of the
    choice were in the box already (OURS: "Those were already in." is only said when some were); a small picture is a
    JPEG for this page only; Make my post kit copies exactly what was chosen (byte for byte, originals untouched, the
    log first with each hash); adding the same folder again copies nothing; photo numbers never move when more come in;
  * the post kit page: up to four of the shoot's photos beside its name, by the pickers' own addresses (never a path),
    only photos whose small copy is made (a kit with none shows no fan), not on the standing Single posts kit; drawing
    the page writes nothing into the kit's records;
  * with --chrome, in a HIDDEN Chrome: Add photos and videos / Choose a folder say what came in ("Added 5 more. You
    have 36 in now.", "Added 1 more…", "Those were already in…"), outline the new ones for a moment, scroll down to
    them, and "Scroll to see all 36" shows when they don't fit; a choice that was only left out says why and never
    "already in" (OURS); the box says "Bringing your photos and videos in." when both are coming; after "Yes, add my
    videos" the post kit opens at #ideas; the fan beside the kit's name never lies over the header's buttons or the
    first card, at 1280, 1000 and 800 px wide (OURS).

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac.
"""
import argparse
import hashlib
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

# ours (kit points): this file's checks are of the COPYING road: how every post kit was made before post kits
# pointed at their photos, and how + Add photos on such a kit, a single post, a dragged file and the library's
# links still work. A NEW post kit now points (tests/kit_points_box_check.py holds that road), so the kits here
# are made the older way, by the one switch only a test sets.
os.environ["STUDIO_BOX_COPIES_FOR_TESTS"] = "1"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
PARTS = SCRIPTS.parent / "parts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402
import new_kit_box_check as nb  # noqa: E402

A, B = nb.A, nb.B


def skip(line):
    print("SKIP  " + line, flush=True)


def big_folder(w):
    """A pretend export folder of 30 different finished photos, an iPhone HEIC and an empty file named .jpg."""
    big = w.work / "Exports" / "Big day_12-01-26"
    big.mkdir(parents=True, exist_ok=True)
    j = sorted(p for p in (w.content / A / "Photos").iterdir() if p.suffix.lower() == ".jpg")
    for i in range(30):
        nb.other_bytes(j[i % len(j)], big / ("big %02d.jpg" % i), b"big%d" % i)
    r = subprocess.run(["sips", "-s", "format", "heic", str(j[0]), "--out", str(big / "phone.heic")], capture_output=True, text=True, timeout=120)
    heic = r.returncode == 0 and (big / "phone.heic").is_file() and (big / "phone.heic").stat().st_size > 0
    if not heic:
        try:
            (big / "phone.heic").unlink()
        except OSError:
            pass
    (w.work / "Exports" / "empty.jpg").write_bytes(b"")
    return big, heic


def more(big, src, n, tag):
    """n more different photos into the pretend folder (as if they exported a few more)."""
    out = []
    for i in range(n):
        p = big / ("later %s %d.jpg" % (tag, i))
        nb.other_bytes(src, p, ("later-%s-%d" % (tag, i)).encode())
        out.append(p)
    return out


# ---------------------------------------------------------------- her words

def check_words(w):
    sys.path.insert(0, str(SCRIPTS))
    import new_kit_box
    import new_kit_box_js
    W, O = new_kit_box.WORDS, new_kit_box.OUR_WORDS
    case("v41: the button says Add photos and videos; Choose a folder is unchanged", W["choose_photos"] == "Add photos and videos" and W["choose_folder"] == "Choose a folder")
    said = list(W.values()) + list(O.values())
    case("... and no line a photographer reads still names the old button", not [s for s in said if "Choose photos" in s], [s for s in said if "Choose photos" in s])
    case("... the lines that send them to it name it the same way", all("Add photos and videos" in O[k] for k in ("no_window", "drop_big", "drop_room", "drop_failed", "drop_cant")) and "Add photos and videos" in W["drop_choose"])
    case("v41: the box says what is coming in: photos, videos, or both", W["bringing"] == "Bringing your photos in. You can keep working."
         and W["bringing_v"] == "Bringing your videos in. You can keep working." and W["bringing_pv"] == "Bringing your photos and videos in. You can keep working.")
    case("v41: what was added is said (several, one, none new), and how to see them all", O["added_n"] == "Added {n} more. You have {of} in now."
         and O["added_one"] == "Added 1 more. You have {of} in now." and O["added_none"] == "Those were already in. You have {of} in now." and O["scroll_more"] == "Scroll to see all {of}")
    js = new_kit_box_js.script()
    case("... every one of those lines reaches the page's script, and the script uses them", all(json.dumps(O[k])[1:-1] in js for k in ("added_n", "added_one", "added_none", "scroll_more"))
         and all(k in js for k in ("W.added_none", "W.added_one", "W.added_n", "W.scroll_more", "W.bringing_v", "W.bringing_pv")))
    case("OURS: the page says \"already in\" only when the server counted some (d.already)", "d.already === 0 ? ''" in js)
    case("v41: after Yes, add my videos the post kit opens at its ideas question", "+ '#ideas'" in js and "asked = ia.stage === 'copied' || ia.stage === 'look'" in js)
    tours = {n: (PARTS / n).read_text(encoding="utf-8") for n in ("new-kit-box.md", "on-a-pc/photos-in.md", "pages/post-kit.md", "pages/photos-in.md")}
    case("the Assistant's notes name the button as the box does (never Choose photos)", all("Choose photos" not in t for t in tours.values())
         and all("Add photos and videos" in tours[n] for n in ("on-a-pc/photos-in.md", "pages/post-kit.md", "pages/photos-in.md")), [n for n, t in tours.items() if "Choose photos" in t])
    case("... and say what the box and the post kit page now show (what was added; the shoot's photos beside its name)",
         "Added 12 more. You have 65 in now." in tours["pages/photos-in.md"] and "Scroll to see all" in tours["pages/photos-in.md"] and "beside the post kit's name" in tours["pages/post-kit.md"])
    case("... with no date, name or history in them", not [n for n, t in tours.items() if re.search(r"\bv41\b|Nicole|Dustin|\((Oct|Nov|Dec)[a-z]* \d", t)])


# ---------------------------------------------------------------- the small pictures and the tray, without the page

TRAYPY = r"""
import os, time
from pathlib import Path
out = {}
B.TRAY_MOST = 6
t = B.tray_new("kit")
note = B.add_paths(t, args["files"])
B.tray_save(t)
out["most"] = [len(t["items"]), note]
ids = {i["name"]: i["id"] for i in t["items"]}
d = B.tray_dir(t["id"])
out["in_home"] = str(d).startswith(str(B.HOME) + os.sep) and d.parent == B.BOX
jpg = B.thumb_bytes(t["id"], ids[args["jpg"]])
out["jpg"] = [bool(jpg) and jpg[:2] == b"\xff\xd8", len(jpg or b"")]
import pictures
try:
    out["edge"] = max(pictures.size_of(d / "thumbs" / (ids[args["jpg"]] + ".jpg")) or (0, 0))
except Exception as e:
    out["edge"] = "?" + e.__class__.__name__
if args.get("heic"):
    h = B.thumb_bytes(t["id"], ids[args["heic"]])
    out["heic"] = bool(h) and h[:2] == b"\xff\xd8"
again = B.thumb_bytes(t["id"], ids[args["jpg"]])
out["once"] = again == jpg
out["video"] = B.thumb_bytes(t["id"], ids[args["video"]])
os.unlink(args["gone_path"])
out["gone"] = B.thumb_bytes(t["id"], ids[args["gone"]])
out["thumbs"] = sorted(os.listdir(d / "thumbs"))
out["beside"] = sorted(n for n in os.listdir(Path(args["jpg_path"]).parent) if n.startswith(".") or n.endswith(".jpg.jpg"))
out["bad_ids"] = [B.thumb_bytes("../../x", ids[args["jpg"]]), B.thumb_bytes(t["id"], "../" + ids[args["jpg"]]), B.thumb_bytes(t["id"], "0000000000")]
out["page"] = json.dumps(B.tray_for_page(t))
out["already"] = [B._already_in(t, args["files"][:3]), B._already_in(t, [args["never"]]), B._already_in(t, [])]
dd = B._json(d / "tray.json"); dd["touched"] = time.time() - 3 * 86400
B._write_whole(d / "tray.json", dd)
B.tray_new("kit")
out["swept"] = not d.exists()
out["originals"] = all(os.path.isfile(p) for p in args["files"] if p != args["gone_path"])
print(json.dumps(out))
"""


def check_tray(w, src, big, heic):
    gone = w.work / "Exports" / "about to go.jpg"
    nb.other_bytes(src / "fashion 1.jpg", gone, b"gone")
    files = [str(src / "fashion 1.jpg"), str(gone), str(src / "clip one.mov")] + ([str(big / "phone.heic")] if heic else []) + [str(big / ("big %02d.jpg" % i)) for i in range(8)]
    code, out, said = nb.py(w, TRAYPY, {"files": files, "jpg": "fashion 1.jpg", "jpg_path": files[0], "gone": gone.name, "gone_path": str(gone), "video": "clip one.mov",
                                        "heic": "phone.heic" if heic else None, "never": str(big / "big 29.jpg")})
    if not out:
        return case("the tray and its small pictures", False, said[-600:])
    case("a box holds only so many files (TRAY_MOST), and says the rest can be added afterwards", out["most"][0] == 6 and "more than one box holds (6)" in out["most"][1], out["most"])
    case("the tray is the Assistant's own scratch on this computer: <home>/box/<tray>", out["in_home"])
    case("a chosen photo's small picture is a JPEG, 320 px on its long edge", out["jpg"][0] and 0 < out["jpg"][1] < 200000 and out["edge"] == 320, (out["jpg"], out["edge"]))
    if heic:
        case("... an iPhone HEIC gets one too", out["heic"] is True, out.get("heic"))
    else:
        skip("an iPhone HEIC's small picture: this Mac's sips made no HEIC to try")
    case("... made once (asked again, the same bytes), none for a video", out["once"] and out["video"] is None)
    case("a file that has gone since it was chosen: no picture, and no scratch file left in the tray", out["gone"] is None and not [n for n in out["thumbs"] if n.startswith(".")], out["thumbs"])
    case("... the pictures live only in the tray's thumbs folder, named by the item's id; nothing is written beside the photo",
         all(re.fullmatch(r"[0-9a-f]{10}\.jpg", n) for n in out["thumbs"]) and len(out["thumbs"]) == (2 if heic else 1) and out["beside"] == [], (out["thumbs"], out["beside"]))
    case("... never for an id or a tray that is not exactly ours", out["bad_ids"] == [None, None, None])
    case("what the page is told of a tray: ids, names and kinds, never where a file is", str(w.work) not in out["page"] and "Exports" not in out["page"] and '"src"' not in out["page"])
    case("OURS: how many of a choice the box holds already is counted (a number, for the page's line)", out["already"] == [3, 0, 0], out["already"])
    case("a tray nobody touched for days is cleared, its small pictures with it; the chosen photos are untouched", out["swept"] and out["originals"])


# ---------------------------------------------------------------- the routes, and the copy

def wait_job(w, tid, seconds=120):
    end = time.time() + seconds
    st = {}
    while time.time() < end:
        _c, st = w.get_json("/box-status?tray=" + tid)
        if st and st.get("state") in ("done", "stopped", "taken"):
            return st
        time.sleep(0.2)
    return st or {}


def check_routes(w, src, big, heic):
    n0 = 30 + (1 if heic else 0)
    before = nb.hashes(big)
    content0 = nb.names(w.content)
    code, d = nb.post(w, "/box-open", {"mode": "kit"})
    tid = (d or {}).get("tray")
    code, d = nb.post(w, "/box-choose", {"tray": tid, "what": "folder"})
    items = (d or {}).get("items") or []
    case("Choose a folder: every finished photo comes in, as ids, names and kinds (never a path)", code == 200 and d and d["ok"] and len(items) == n0
         and str(w.work) not in json.dumps(d) and all(set(i) == {"id", "name", "kind", "ready", "dropped", "size"} for i in items), (code, len(items)))
    case("OURS: ... and the answer says none of them was in the box before", d and d.get("already") == 0, (d or {}).get("already"))
    code, d2 = nb.post(w, "/box-choose", {"tray": tid, "what": "folder"})
    case("the same folder again: nothing is in twice, and every one counts as already in", code == 200 and d2["ok"] and len(d2["items"]) == n0 and d2.get("already") == n0
         and [i["id"] for i in d2["items"]] == [i["id"] for i in items], (len(d2.get("items") or []), d2.get("already")))
    code, d3 = nb.post(w, "/box-choose", {"tray": tid, "what": "photos"})
    case("OURS: a choice that is only left out (an empty file) adds nothing, says why, and counts 0 already in",
         code == 200 and d3["ok"] and len(d3["items"]) == n0 and d3.get("already") == 0 and "left out: not a finished photo or a video (empty.jpg)" in d3["note"], d3.get("note"))
    new = more(big, src / "fashion 3.jpg", 2, "a")
    code, d4 = nb.post(w, "/box-choose", {"tray": tid, "what": "folder"})
    case("two more exported into the folder, chosen again: the two come in at the end, the rest keep their ids", code == 200 and len(d4["items"]) == n0 + 2 and d4.get("already") == n0
         and [i["id"] for i in d4["items"]][:n0] == [i["id"] for i in items] and sorted(i["name"] for i in d4["items"][n0:]) == sorted(p.name for p in new), len(d4.get("items") or []))
    photo = d4["items"][0]
    c1, raw = w.http("GET", "/box-thumb?tray=%s&id=%s" % (tid, photo["id"]))
    case("GET /box-thumb: the small picture, for this page only", c1 == 200 and raw[:2] == b"\xff\xd8"
         and w.http("GET", "/box-thumb?tray=%s&id=%s" % (tid, photo["id"]), headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
         and w.http("GET", "/box-thumb?tray=%s&id=%s" % (tid, photo["id"]), host="evil.example")[0] == 403, c1)
    case("... /box-choose from another website is refused", nb.post(w, "/box-choose", {"tray": tid, "what": "folder"}, headers={"Origin": "http://evil.example"})[0] == 403
         and nb.post(w, "/box-choose", {"tray": tid, "what": "folder"}, headers={"Sec-Fetch-Site": "cross-site"})[0] == 403)
    ticked = [i["id"] for i in d4["items"]]
    code, m = nb.post(w, "/box-make", {"tray": tid, "ticked": ticked, "name": "V41 shoot"})
    st = wait_job(w, tid)
    made = [n for n in nb.names(w.content) if n not in content0]
    kit = w.content / made[0] if made else None
    case("Make my post kit: one post kit, named as typed", code == 200 and st.get("state") == "done" and len(made) == 1 and "V41 shoot" in made[0] and str(w.work) not in json.dumps(st), (code, m, st, made))
    if kit is None:
        return None
    want = nb.hashes(big)
    case("... every photo copied into its Photos folder byte for byte, under its own name; nothing else came along", nb.hashes(kit / "Photos") == want and nb.names(kit / "Footage") == [],
         sorted(set(want) ^ set(nb.hashes(kit / "Photos"))))
    case("... and the originals are exactly as they were", {k: v for k, v in want.items() if k in before} == before and (w.work / "Exports" / "empty.jpg").stat().st_size == 0)
    run = next((r for r in nb.log(w)["runs"] if r.get("id") == tid), None)
    case("... the log holds the run: its plan, each copy's hash, finished", bool(run) and run.get("status") == "done" and len(run["moves"]) == n0 + 2
         and all(re.fullmatch(r"[0-9a-f]{64}", mv.get("sha256") or "") and mv.get("done") for mv in run["moves"]), run and run.get("status"))
    nums = nb.sheet(kit)
    case("... and the kit is numbered, every photo once", sorted(nums.values()) == list(range(1, n0 + 3)), sorted(nums.values()))
    # the same folder added again, then with three more: nothing twice, the numbers given never move
    c2, o2, said2 = nb.make(w, mode="add", kit=kit.name, folder=str(big))
    case("the same folder added to that post kit again copies nothing", c2 == 0 and nb.hashes(kit / "Photos") == want and nb.sheet(kit) == nums, (o2 or {}).get("job") or said2[-300:])
    new3 = more(big, src / "fashion 4.jpg", 3, "b")
    c3, o3, said3 = nb.make(w, mode="add", kit=kit.name, folder=str(big))
    nums3 = nb.sheet(kit)
    case("three more added: only the three are copied, and every photo keeps the number it had", c3 == 0 and len(nb.names(kit / "Photos")) == n0 + 5
         and all(nums3.get(k) == v for k, v in nums.items()) and sorted(nums3[p.name] for p in new3) == [n0 + 3, n0 + 4, n0 + 5], (c3, said3[-300:]))
    return kit


# ---------------------------------------------------------------- the post kit page

def kit_files(kit):
    out = {}
    for n in ("kit.json", "sheet.json"):
        try:
            out[n] = hashlib.sha256((kit / ".kit" / n).read_bytes()).hexdigest()
        except OSError:
            out[n] = None
    return out


def fan_of(page):
    m = re.search(r"<div class='kcol' aria-hidden='true'>(.*?)</div>", page, re.S)
    return re.findall(r"<img src='([^']*)' alt=''>", m.group(1)) if m else None


def check_kit_page(w):
    sys.path.insert(0, str(SCRIPTS))
    import kit as kit_mod
    a, b = w.content / A, w.content / B
    before = {k.name: kit_files(k) for k in (a, b)}
    code, raw = w.http("GET", "/content/%s/Post%%20kit.html" % quote(A))
    page = raw.decode("utf-8", "replace")
    srcs = fan_of(page)
    case("v41: a post kit's page shows four of the shoot's photos beside its name", code == 200 and srcs is not None and len(srcs) == kit_mod.HEAD_PHOTOS == 4, srcs)
    srcs = srcs or []
    nums = [int(re.search(r"[?&]n=(\d+)", s.replace("&amp;", "&")).group(1)) for s in srcs]
    case("... spread through the shoot from its first photo to its last, each once, in order", nums == sorted(set(nums)) and nums[:1] == [1] and nums[-1:] == [8], nums)
    case("... by the pickers' own addresses (the kit's folder name and a number), never a path or a file name",
         all(s.replace("&amp;", "&").startswith("/kit-photo?kit=%s&n=" % quote(A)) and "size=s" in s for s in srcs) and str(w.work) not in page and "beach-0" not in "".join(srcs), srcs[:1])
    got = [w.http("GET", s.replace("&amp;", "&")) for s in srcs]
    case("... every one is a small JPEG the page can show", bool(got) and all(c == 200 and r[:2] == b"\xff\xd8" for c, r in got), [c for c, _ in got])
    case("... the prints are for looking only (hidden from a screen reader, never taking a press)", "aria-hidden='true'" in page and "pointer-events:none" in kit_mod.HEAD_CSS)
    case("OURS: beside the fan, the name, the buttons and the lines under them keep clear of it; in a narrow window it sits in its own place",
         "header.head:has(.kcol)>:not(.kcol):not(.lede){max-width:calc(100% - 320px)}" in kit_mod.HEAD_CSS and "@media (max-width:820px){.kcol{top:auto;right:auto}}" in kit_mod.HEAD_CSS
         and "header.head:has(.kcol)>:not(.kcol)" in page)
    # a post kit whose small copies are not made yet (a copy of kit B's folder with none, read where it stands)
    bare = w.work / "no copies yet" / B
    shutil.copytree(str(b), str(bare), ignore=shutil.ignore_patterns("previews"))
    rec_b = json.loads((bare / ".kit" / "kit.json").read_text(encoding="utf-8"))
    none_yet = kit_mod.head_photos(bare, rec_b)
    one = sorted((a / ".kit" / "previews").glob("0001-520-*.jpg"))
    case("a post kit whose small copies are not made yet shows no fan (never a blank print)", none_yet == [] and not (bare / ".kit" / "previews").exists(), none_yet)
    case("... and reading for the fan makes no small copy and writes nothing", not (bare / ".kit" / "previews").exists() and kit_files(bare) == kit_files(b) and bool(one))
    code_b, raw_b = w.http("GET", "/content/%s/Post%%20kit.html" % quote(B))
    case("the other post kit's page opens too", code_b == 200 and b"<h1>" in raw_b, code_b)
    case("drawing the page writes nothing into either kit's record or its numbered list", {k.name: kit_files(k) for k in (a, b)} == before)
    # the standing Single posts kit never has the fan
    c1, o1, said1 = nb.make(w, mode="single", kind="carousel", files=[str(p) for p in sorted((w.work / "Exports" / "Fashion shoot_11-21-26").glob("fashion [12].jpg"))])
    code_s, raw_s = w.http("GET", "/content/Single%20posts/Post%20kit.html")
    case("the standing Single posts kit has no fan", c1 == 0 and code_s == 200 and b"kcol" not in raw_s, (c1, code_s, said1[-200:]))
    rows = [{"n": i, "file": "x%d.jpg" % i} for i in range(1, 2001)]
    # head_photos on a shoot of 2,000: it looks at eight rows, never all of them
    import arrange
    seen = []
    real = (arrange.sheet_rows, arrange.page_photos)
    try:
        arrange.sheet_rows = lambda _k: rows
        arrange.page_photos = lambda k, r, some: (seen.append(len(some)) or ([{"n": x["n"], "v": "", "missing": False, "have": True} for x in some], len(some)))
        urls = kit_mod.head_photos(a, {})
    finally:
        arrange.sheet_rows, arrange.page_photos = real
    ns = [int(re.search(r"&n=(\d+)", u).group(1)) for u in urls]
    case("a shoot of 2,000 photos: the fan looks at eight of them, and shows four from start to end", seen == [8] and len(ns) == 4 and ns[0] == 1 and ns[-1] == 2000 and ns == sorted(ns), (seen, ns))


# ---------------------------------------------------------------- in a hidden Chrome

BOX = ("(() => { const g = id => document.getElementById(id); const th = g('nkbThumbs'); return {note: g('nkbNote').textContent, n: g('nkbN').textContent,"
       "tiles: document.querySelectorAll('.nkb-th').length, fresh: [...document.querySelectorAll('.nkb-th.nkb-new')].map(t => t.title),"
       "more: g('nkbScrollMore').hidden ? null : g('nkbScrollMore').textContent, top: Math.round(th.scrollTop), end: Math.round(th.scrollHeight - th.clientHeight),"
       "files: g('nkbPickFiles').textContent, folder: g('nkbPickFolder').textContent}; })()")


def open_box(c, w, mode="kit", kit=None):
    c.js("open_new_kit_box(%s); 1" % json.dumps({"mode": mode, "kit": kit} if kit else {"mode": mode}))
    c.wait_for("!!document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on') && !document.getElementById('nkbPickFolder').disabled", 15)


def settled(c):
    """The strip has finished scrolling (the box scrolls smoothly down to what is new)."""
    last = [None]

    def same():
        now = c.js("Math.round(document.getElementById('nkbThumbs').scrollTop)")
        ok = now == last[0]
        last[0] = now
        return ok
    chrome_drive.wait_until(same, 6, every=0.25, what="the strip to stop scrolling")


# ours (v22 ci): the box's outline timers (2.5 s) are kept for the test to end by hand: __runOut(true) ends every
# one but the newest (the earlier choices'), __runOut(false) ends them all. Other timers run as they are.
OUTLINE_HOOK = ("(() => { const st = window.setTimeout, ct = window.clearTimeout; window.__out = new Map(); let k = 0;"
                "window.setTimeout = function (f, ms, ...a) { if (ms === 2500 && typeof f === 'function' && String(f).indexOf('nkb-new') > -1) {"
                " const id = 'out' + (++k); window.__out.set(id, f); return id; } return st.call(window, f, ms, ...a); };"
                "window.clearTimeout = function (id) { if (typeof id === 'string' && window.__out.has(id)) { window.__out.delete(id); return; } return ct.call(window, id); };"
                "window.__runOut = keepNewest => { const ids = [...window.__out.keys()]; const run = keepNewest ? ids.slice(0, -1) : ids;"
                " run.forEach(id => { const f = window.__out.get(id); window.__out.delete(id); f(); }); return run.length; }; return 1; })()")


def check_box_browser(c, w, src, big, heic):
    n0 = len([p for p in big.iterdir() if p.suffix.lower() in (".jpg", ".heic")])
    c.open(w.url("/make-posts"))
    c.wait_for("typeof open_new_kit_box === 'function'", 20)
    open_box(c, w)
    s = c.js(BOX)
    case("the box's two buttons: Add photos and videos, Choose a folder", s["files"] == "Add photos and videos" and s["folder"] == "Choose a folder", s)
    # ours (v22 ci3): the box stays in the window the moment it grows, in the same turn, before the screen is drawn again
    # (GitHub's slow Mac met Make my post kit below the window: a watcher moved the box up only at the next frame)
    g = c.js("(() => { const b = document.querySelector('.nkb-box'), p = document.getElementById('nkbPop'), top0 = Math.round(b.getBoundingClientRect().top);"
             " const pad = parseFloat(getComputedStyle(p).paddingBottom) || 0, tall = document.createElement('div'); tall.style.height = (innerHeight * .6) + 'px';"
             " b.querySelector('#nkbNote').after(tall); const r = b.getBoundingClientRect(), go = document.getElementById('nkbGo').getBoundingClientRect();"
             " const out = {top0, top: Math.round(r.top), bottom: Math.round(r.bottom), win: innerHeight - pad}; tall.remove();"
             " out.back = Math.round(b.getBoundingClientRect().top); return out; })()")
    case("OURS: grown past the window, the box is in it at once (it rises only as far as it must), and back where it was when it shrinks",
         g["bottom"] <= g["win"] + 0.5 and g["top"] < g["top0"] and g["back"] == g["top0"], g)
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length === %d" % n0, 30)
    s = c.js(BOX)
    case("the first choice: everything comes in, with no \"Added\" line (nothing was in before)", s["n"] == "%d of %d selected" % (n0, n0) and "Added" not in s["note"] and "already" not in s["note"], s["note"])
    case("... more than fit in the strip: \"Scroll to see all %d\" under it, and the strip stays at its top" % n0, s["more"] == "Scroll to see all %d" % n0 and s["top"] == 0 and s["end"] > 0, s)
    c.wait_for("(() => { const t = document.querySelector('.nkb-th:not(.v)'); return !!t && t.style.backgroundImage.includes('/box-thumb'); })()", 10)
    case("... each photo shows as a small picture the Assistant made (never the file's own address)", c.js("[...document.querySelectorAll('.nkb-th')].every(t => !/file:|Exports/.test(t.outerHTML))"))
    new = more(big, src / "fashion 3.jpg", 5, "c")
    c.js(OUTLINE_HOOK)          # ours (v22 ci): the outline's 2.5 s timers wait for the test, so a slow computer cannot race them
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length === %d" % (n0 + 5), 30)
    s = c.js(BOX)
    case("v41: five more chosen: \"Added 5 more. You have %d in now.\"" % (n0 + 5), s["note"].startswith("Added 5 more. You have %d in now." % (n0 + 5)), s["note"])
    case("... the five new ones are outlined, and only those", sorted(s["fresh"]) == sorted(p.name for p in new), s["fresh"])
    case("OURS: ... and the strip is already at its end, with nothing left to glide (a slow computer stalled the glide part way)",
         s["end"] > 0 and s["top"] >= s["end"] - 2, s)
    settled(c)
    s = c.js(BOX)
    case("... and the strip has scrolled down to them (they are at the end)", s["end"] > 0 and s["top"] >= s["end"] - 2 and s["more"] == "Scroll to see all %d" % (n0 + 5), s)
    # ours (v22 ci): a second choice made before the first one's outline has gone. The first choice's timer must
    # not take the outline off the photos the second one brought (GitHub's slow Mac met this: the five new ones
    # came back outlined by nothing, since the first pick's timer fired just after they were drawn).
    one = more(big, src / "fashion 5.jpg", 1, "d")
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length === %d" % (n0 + 6), 30)
    s = c.js(BOX)
    case("v41: one more: \"Added 1 more. You have %d in now.\"" % (n0 + 6), s["note"].startswith("Added 1 more. You have %d in now." % (n0 + 6)) and len(s["fresh"]) == 1, s["note"])
    c.js("window.__runOut(true)")            # the earlier choice's moment ends now
    s = c.js(BOX)
    case("OURS: the earlier choice's moment ending leaves the new choice's photo outlined", s["fresh"] == [one[0].name], s["fresh"])
    c.js("window.__runOut(false)")
    c.wait_for("document.querySelectorAll('.nkb-th.nkb-new').length === 0", 6)
    case("... the outline goes after a moment; every tick stays as it was", c.js("document.querySelectorAll('.nkb-th.on').length") == n0 + 6)
    c.click("#nkbPickFolder")
    c.wait_for("document.getElementById('nkbNote').textContent.indexOf('already in') > -1", 30)
    s = c.js(BOX)
    case("v41: the same folder again: \"Those were already in. You have %d in now.\", nothing outlined" % (n0 + 6),
         s["note"].startswith("Those were already in. You have %d in now." % (n0 + 6)) and s["tiles"] == n0 + 6 and not s["fresh"], s["note"])
    c.click("#nkbPickFiles")
    c.wait_for("document.getElementById('nkbNote').textContent.indexOf('left out') > -1", 30)
    s = c.js(BOX)
    case("OURS: a choice that was only left out (an empty file) says why, and never that it was already in",
         "already in" not in s["note"] and s["note"] == "1 left out: not a finished photo or a video (empty.jpg)." and s["tiles"] == n0 + 6, s["note"])
    case("... and no page error on the way", not c.page_errors(), c.page_errors())
    # what is coming in: photos and videos. Timers are held so the box's own follow-up cannot leave the page first.
    c.hold_timers()
    c.open(w.url("/content/%s/Post%%20kit.html" % quote(A)))
    c.wait_for("typeof open_new_kit_box === 'function' && !!document.getElementById('kitAdd')", 20)
    (big / "walk.mov").write_bytes(os.urandom(40000))
    open_box(c, w, "add", A)
    c.js("document.getElementById('nkbPickFolder').click(); 1")
    c.wait_for("document.querySelectorAll('.nkb-th').length === %d" % (n0 + 7), 30)
    c.js("document.getElementById('nkbGo').click(); 1")
    c.wait_for("document.getElementById('nkbMkNote').textContent.length > 0", 20)
    note = c.js("document.getElementById('nkbMkNote').textContent")
    case("v41: photos and a video coming in: \"Bringing your photos and videos in. You can keep working.\"", note == "Bringing your photos and videos in. You can keep working.", note)

    def landed():
        try:
            c.run_timers()
        except Exception:  # noqa: BLE001  (the page reloads itself when the copy is done)
            pass
        return (w.content / A / "Footage" / "walk.mov").is_file() and (w.content / A / "Photos" / "big 00.jpg").is_file()
    chrome_drive.wait_until(landed, 90, every=0.3, what="the video in the kit's Footage folder")
    c.free_timers()
    case("... and they came in: the video in Footage, the photos in Photos", (w.content / A / "Footage" / "walk.mov").read_bytes() == (big / "walk.mov").read_bytes()
         and (w.content / A / "Photos" / "big 00.jpg").is_file())


def check_videos_then_ideas(c, w, src):
    """A new post kit of photos only; "Yes, add my videos"; a video added; the post kit opens at #ideas."""
    c.init_script("window.__href0 = location.href;")
    c.open(w.url("/make-posts"))
    c.wait_for("typeof open_new_kit_box === 'function'", 20)
    content0 = nb.names(w.content)
    open_box(c, w)
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length > 0", 30)
    c.js("[...document.querySelectorAll('.nkb-th.v')].forEach(t => t.click()); 1")          # photos only: the videos question is asked
    c.js("(() => { const n = document.getElementById('nkbNm'); n.value = 'Ideas after videos'; n.dispatchEvent(new Event('input', {bubbles: true})); })()")
    c.click("#nkbGo")
    c.wait_for("!!document.getElementById('nkbBtsYes')", 30)
    case("a new post kit with no videos is asked about behind the scenes videos", "behind the scenes videos" in c.js("document.getElementById('nkbBts').textContent"))
    c.js("document.getElementById('nkbBtsYes').click(); 1")
    c.wait_for("document.getElementById('nkbT').textContent.indexOf('Add to') === 0 && !document.getElementById('nkbPickFiles').disabled", 90)
    made = [n for n in nb.names(w.content) if n not in content0]
    case("Yes, add my videos: once the photos are in, the box opens again to add to that post kit", len(made) == 1 and "Ideas after videos" in made[0], made)
    c.click("#nkbPickFiles")                                                                 # the test's "window" answers with one video
    c.wait_for("document.querySelectorAll('.nkb-th.v').length === 1", 30)
    c.click("#nkbGo")
    c.wait_for("location.pathname.indexOf('/content/') === 0 && document.readyState === 'complete'", 90)
    href0 = c.js("window.__href0")
    case("v41: with the ideas not asked for yet, the post kit opens at its ideas question (#ideas)", href0.endswith("#ideas") and quote(made[0]) in href0 if made else False, href0)
    kit = w.content / made[0]
    case("... and the video is in its Footage folder", nb.names(kit / "Footage") == ["after.mov"], nb.names(kit / "Footage") if (kit / "Footage").is_dir() else None)


FAN = ("(() => { const k = document.querySelector('.kcol'); if (!k) return null; const r = k.getBoundingClientRect();"
       "const over = e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0 && b.left < r.right - 1 && b.right > r.left + 1 && b.top < r.bottom - 1 && b.bottom > r.top + 1; };"
       "const txt = e => { const g = document.createRange(); g.selectNodeContents(e); return [...g.getClientRects()].some(b => b.width > 0 && b.left < r.right - 1 && b.right > r.left + 1 && b.top < r.bottom - 1 && b.bottom > r.top + 1); };"
       "const h = document.querySelector('header.head'), hb = h.getBoundingClientRect(), p = document.getElementById('pieces').getBoundingClientRect();"
       "return {w: innerWidth, imgs: [...k.querySelectorAll('img')].filter(i => i.naturalWidth > 0).length, fan: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)],"
       "covered: [...h.querySelectorAll('button, a')].filter(over).map(e => e.textContent.trim().slice(0, 30)),"
       "words: [...h.querySelectorAll('h1, p')].filter(e => !e.closest('.kcol') && txt(e)).map(e => e.textContent.trim().slice(0, 30)),"
       "inHead: r.top >= hb.top - 1 && r.bottom <= hb.bottom + 1, clearOfCards: r.bottom <= p.top + 1}; })()")


def check_fan_browser(c, w):
    out = {}
    for wd in (1280, 1000, 800):
        c.cdp("Emulation.setDeviceMetricsOverride", {"width": wd, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        c.open(w.url("/content/%s/Post%%20kit.html" % quote(B)))
        c.wait_for("!!document.querySelector('header.head') && !!document.getElementById('pieces')", 20)
        c.wait_for("!!document.querySelector('.kcol') && [...document.querySelectorAll('.kcol img')].every(i => i.complete)", 20)
        time.sleep(0.8)                 # the prints float in over about half a second
        out[wd] = c.js(FAN)
    c.cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    ok = all(out[x] for x in out)
    case("the fan shows on a post kit with a long name, four photos, at 1280, 1000 and 800 px wide", ok and all(out[x]["imgs"] == 4 and out[x]["w"] == x for x in out), out)
    if not ok:
        return
    for wd in (1280, 1000):
        case("OURS: at %d px wide no button of the header is under the prints, and no line of its words either" % wd, not out[wd]["covered"] and not out[wd]["words"] and out[wd]["inHead"], out[wd])
    case("OURS: at 800 px wide the fan sits inside the header, under its lines, and never over the first card", out[800]["inHead"] and out[800]["clearOfCards"] and not out[800]["covered"] and not out[800]["words"], out[800])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9871)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="also the box and the post kit page in a hidden Chrome")
    a = ap.parse_args()
    if sys.platform != "darwin":
        skip("v41's box and post kit page: this test's pretend kits are drawn with the Mac's own sips")
        return 0
    keep = bool(a.work)
    base = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-v41box-", dir="/private/tmp"))
    work = base / "w"
    if work.exists():
        shutil.rmtree(str(work))
    work.mkdir(parents=True, exist_ok=True)
    w = v28.World(work, a.port)
    w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain", STUDIO_IDEAS_POPUP_FOR_TESTS="off")
    for k in ("STUDIO_PICK_FILES_FOR_TESTS", "STUDIO_PICK_FOLDER_FOR_TESTS"):
        w.env.pop(k, None)
        os.environ.pop(k, None)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_IDEAS_POPUP_FOR_TESTS="off")
    try:
        w.build()
        w.previews(A)                   # kit A has its small copies; kit B has none yet
        sys.path.insert(0, str(SCRIPTS))
        import new_kit_box
        case("the test's own scratch home, never the real one", Path(new_kit_box.HOME) == w.home and str(Path.home() / ".studio") != str(new_kit_box.HOME))
        src = nb.exports(w)
        big, heic = big_folder(w)
        group("her words, and the Assistant's notes", check_words, w)
        group("the small pictures and the tray", check_tray, w, src, big, heic)
        w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(big), STUDIO_PICK_FILES_FOR_TESTS=json.dumps([str(w.work / "Exports" / "empty.jpg")]))
        group("the routes and the copy", check_routes, w, src, big, heic)
        group("the post kit page", check_kit_page, w)
        if not a.chrome:
            skip("the box and the post kit page in a browser: not asked for (--chrome)")
        elif not chrome_drive.find_chrome():
            skip("the box and the post kit page in a browser: no Chrome on this computer")
        else:
            w.previews(B)
            with chrome_drive.Chrome(work=str(work), size=(1280, 1000)) as c:
                group("the fan beside the post kit's name, in a browser", check_fan_browser, c, w)
                group("the box says what came in, in a browser", check_box_browser, c, w, src, big, heic)
            # its own server: the test's "window" answers Add photos and videos with one video here
            w.stop()
            vids = w.work / "Exports" / "videos"
            vids.mkdir(parents=True, exist_ok=True)
            (vids / "after.mov").write_bytes(os.urandom(30000))
            w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(src), STUDIO_PICK_FILES_FOR_TESTS=json.dumps([str(vids / "after.mov")]))
            with chrome_drive.Chrome(work=str(work / "second"), size=(1280, 1000)) as c:
                group("Yes, add my videos, then the ideas question", check_videos_then_ideas, c, w, src)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return v28.summary()


if __name__ == "__main__":
    sys.exit(main())
