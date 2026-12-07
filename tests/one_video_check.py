#!/usr/bin/env python3
"""Just one video (Nicole's v33, section 1): a reel from ONE video, with no folder to make and no post kit to name.

    /usr/bin/lockf -t 5400 <the lanes' chrome.lock> python3 tests/guard.py 3000 python3 tests/one_video_check.py [--port 9940] [--work <a folder to keep>] [--no-chrome]

What it holds, on the pretend Assistant tests/home_v28_check.py builds (two pretend kits drawn with sips, a scratch
STUDIO_HOME, a pretend Pictures, pretend videos, the file window answered by STUDIO_PICK_FILE_FOR_TESTS; nothing of
the real ~/.studio, no real kit, no /Volumes, no window on the screen):
  * one_video.py without the page: one picked video makes ONE single post (a real post kit folder in Your Content,
    named for the video, marked single in its record, the video COPIED and checked into the
    folder its page reads, the original untouched, the log written first, an empty numbered list); picked again it
    goes back to the same single post (nothing copied twice); asked for the other kind the same single post gets
    the video in that page's folder; a name that is taken takes a number and never asks; a video saved again comes
    in beside the first one and never over it; every stop (no such file, not a video, empty, one of the
    Assistant's own, no room, a copy that failed or did not match, a kit record that is not a single post's, a
    talking reel on a PC) leaves nothing copied and nothing a page opens; a run cut off is finished by the next;
  * every guard above was built to fail with its line taken out: each is checked from what is on the drive after;
  * a single post is not a shoot: no list of shoots has it, My vault leaves it out, the post kits screen leaves it
    out, the recap counts a reel made in it and never counts it as a shoot; the Create a reel box lists it;
  * its pages open with no photo: the reel page's B-roll and the talking page, by request and (with Chrome) in a
    hidden browser; an ordinary post kit with an empty list is still told it isn't ready;
  * the routes: /make-single takes only which kind, refuses another website, never sends or takes a path; a closed
    file window changes nothing;
  * in a HIDDEN Chrome: "Just one video" is in Create a reel only, under + A new shoot; it asks which kind; a clip
    lands on the reel page's B-roll with its video listed; a talking video lands on the talking page with its video
    listed; both are then under "Single posts" in the box.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote, urlsplit, parse_qs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402

TODAY = v28.TODAY
A, B = v28.A, v28.B
JSON = {"Content-Type": "application/json"}


def skip(line):
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def tree(folder):
    """Every file under a folder: {relative path: (hash, time)}."""
    return {p.relative_to(folder).as_posix(): (sha(p), p.stat().st_mtime_ns) for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def names(w):
    return sorted(p.name for p in w.content.iterdir() if not p.name.startswith("."))


def pretend_video(folder, name, size=200_000, seed=b"v"):
    """A file with a video's ending and bytes of its own (no page plays it; the copy and its checks don't care)."""
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    block = hashlib.sha256(seed + name.encode("utf-8")).digest()
    p.write_bytes((block * (size // len(block) + 1))[:size])
    os.utime(str(p), (1795000000, 1795000000))          # Nov 18, 2026: every pretend video the same day
    return p


def run(env, file, kind, *more):
    return subprocess.run([sys.executable, str(SCRIPTS / "one_video.py"), "make", str(file), "--as", kind] + list(more), env=env,
                          capture_output=True, text=True, timeout=300)


def rec_of(kit):
    return json.loads((kit / ".kit" / "kit.json").read_text(encoding="utf-8"))


def log_of(w):
    try:
        return json.loads((w.assistant / ".studio" / "one-videos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"runs": []}


def no_path(w, text):
    return str(w.work) not in text and "/private/" not in text and "/Users/" not in text


# ---------- without the page ----------

def check_same_names():
    import one_video
    import reel_page
    import talking_rec
    import this_computer
    case("the folders a single post's video goes into are the ones the two pages read (Talking, Footage)",
         one_video.FOLDER_FOR == {"talking": talking_rec.TALKING, "clip": reel_page.FOOTAGE}, one_video.FOLDER_FOR)
    case("the videos it takes are the videos the pages play, and the file window shows only those",
         tuple(one_video.VIDEO_EXTS) == tuple(reel_page.VIDEO_EXTS) and tuple("." + e for e in this_computer.VIDEO_PICKS) == tuple(reel_page.VIDEO_EXTS))
    case("a clip lands on the reel page's B-roll, a talking video on the talking page",
         one_video.go("My vid") == {"talking": "/talking.html?kit=My%20vid", "clip": "/reel.html?kit=My%20vid&kind=broll"}, one_video.go("My vid"))
    os.environ["STUDIO_PICK_FILE_FOR_TESTS"] = "/nowhere/x.mov"
    got = this_computer.pick_file("Pick")
    del os.environ["STUDIO_PICK_FILE_FOR_TESTS"]
    case("inside a test the file window is never shown: the test's own answer, or closed", got == ("/nowhere/x.mov", "") and this_computer.pick_file("Pick") == (None, "cancelled"), got)


def check_making(w):
    env = w.env
    vid = pretend_video(w.work / "Videos", "My announcement.mov")
    before = tree(vid.parent)
    n0 = names(w)
    r = run(env, vid, "talking")
    made = [n for n in names(w) if n not in n0]
    case("one video makes ONE single post, named for the video (no date, so its pages read \"My announcement talking reel\"), never asking for a name",
         r.returncode == 0 and len(made) == 1 and made[0] == "My announcement", (r.stdout[-300:], r.stderr[-300:], made))
    kit = w.content / made[0] if made else w.content / "none"
    case("... the video is in the folder the talking page reads, byte for byte the original",
         (kit / "Talking" / vid.name).is_file() and sha(kit / "Talking" / vid.name) == sha(vid))
    case("... the video they picked is exactly as it was (copied, never moved)", tree(vid.parent) == before)
    case("... nothing else was copied: no photo, nothing in Footage", not list((kit / "Photos").iterdir()) and not list((kit / "Footage").iterdir()))
    rec = rec_of(kit) if (kit / ".kit" / "kit.json").is_file() else {}
    case("... its record marks it a single post, with the video's name and a date", rec.get("single") is True and rec.get("name") == "My announcement"
         and rec.get("single_as") == "talking" and rec.get("date") == "2026-11-18" and rec.get("folder") == kit.name, rec)
    sheet = json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8")) if (kit / ".kit" / "sheet.json").is_file() else None
    case("... and a numbered list with no photo on it", isinstance(sheet, dict) and sheet.get("photos") == [], sheet)
    log = log_of(w)
    case("... the log says where the video went, with its hash, and that it is done", len(log["runs"]) == 1 and log["runs"][0]["status"] == "done"
         and log["runs"][0]["copies"][0].get("done") and log["runs"][0]["copies"][0].get("sha256") == sha(vid)
         and log["runs"][0]["copies"][0].get("folder") == "Talking", log["runs"][-1:])
    case("... the command names the page it lands on", "Its page: /talking.html?kit=" + quote(kit.name) in r.stdout, r.stdout[-200:])

    # twice
    t0 = tree(kit)
    r2 = run(env, vid, "talking")
    case("picked again: back to the same single post, no second one, nothing copied again",
         r2.returncode == 0 and names(w) == sorted(n0 + made) and "going back to it" in r2.stdout
         and {k: v for k, v in tree(kit).items() if not k.startswith(".kit/")} == {k: v for k, v in t0.items() if not k.startswith(".kit/")}
         and len(log_of(w)["runs"]) == 1, r2.stdout[-300:])
    # the other kind: the same single post, the video in that page's folder too
    r3 = run(env, vid, "clip")
    case("the same video as a clip: the same single post gets it in Footage too (the talking copy left as it was)",
         r3.returncode == 0 and names(w) == sorted(n0 + made) and sha(kit / "Footage" / vid.name) == sha(vid)
         and tree(kit)["Talking/" + vid.name] == t0["Talking/" + vid.name] and rec_of(kit).get("single_as") == "clip"
         and "/reel.html?kit=" + quote(kit.name) + "&kind=broll" in r3.stdout, r3.stdout[-300:])
    case("... still one run in the log, with both copies", len(log_of(w)["runs"]) == 1 and [c["as"] for c in log_of(w)["runs"][0]["copies"]] == ["talking", "clip"])

    # the video saved again under the same name: beside the first copy, never over it
    first = sha(kit / "Talking" / vid.name)
    vid.write_bytes(b"a newer cut " * 5000)
    r4 = run(env, vid, "talking")
    case("the video saved again and picked again: the first copy is never written over; the new one comes in beside it",
         r4.returncode == 0 and sha(kit / "Talking" / vid.name) == first and (kit / "Talking" / "My announcement (2).mov").is_file()
         and sha(kit / "Talking" / "My announcement (2).mov") == sha(vid) and names(w) == sorted(n0 + made), (r4.stdout[-300:], sorted(p.name for p in (kit / "Talking").iterdir())))

    # a file they put in the folder by hand under the name a new video would take
    other = pretend_video(w.work / "Videos", "Second.mp4")
    r5 = run(env, other, "clip")
    kit2 = next((w.content / n for n in names(w) if n not in n0 + made), None)
    case("another video: a single post of its own", r5.returncode == 0 and kit2 is not None and sha(kit2 / "Footage" / "Second.mp4") == sha(other), r5.stdout[-300:])
    if kit2:
        (kit2 / "Talking" / "Second.mp4").write_bytes(b"theirs, put here by hand")
        mine = sha(kit2 / "Talking" / "Second.mp4")
        r6 = run(env, other, "talking")
        case("a file they put there by hand under that name is never written over: the video comes in as \"Second (2).mp4\"",
             r6.returncode == 0 and sha(kit2 / "Talking" / "Second.mp4") == mine and sha(kit2 / "Talking" / "Second (2).mp4") == sha(other), r6.stdout[-300:])

    # a name that is taken: a number after it, never a question, nothing of the first touched
    twin = pretend_video(w.work / "Videos 2", "My announcement.mov", seed=b"twin")
    t1 = tree(kit)
    n1 = names(w)
    r7 = run(env, twin, "clip")
    new = [n for n in names(w) if n not in n1]
    case("another video of the same name, from another folder: a single post of its own with a number after the name, no question asked",
         r7.returncode == 0 and len(new) == 1 and new[0] == "My announcement 2" and sha(w.content / new[0] / "Footage" / twin.name) == sha(twin)
         and rec_of(w.content / new[0]).get("name") == "My announcement 2", (r7.stdout[-300:], new))
    case("... the first single post is exactly as it was", {k: v for k, v in tree(kit).items() if not k.startswith(".kit/kit.lock")} == {k: v for k, v in t1.items() if not k.startswith(".kit/kit.lock")})
    return kit


def check_stops(w):
    env = w.env
    n0 = names(w)
    runs0 = len(log_of(w)["runs"])

    def nothing():
        return names(w) == n0 and len(log_of(w)["runs"]) == runs0

    r = run(env, w.work / "Videos" / "not there.mov", "clip")
    case("a video that is not there: stops in plain words, nothing made", r.returncode == 1 and "I can't see that video right now" in r.stdout and nothing(), r.stdout[-200:])
    r = run(env, w.work / "Videos", "clip")
    case("a folder, not a file: stops, nothing made", r.returncode == 1 and nothing(), r.stdout[-200:])
    jpg = next(p for p in sorted((w.content / A / "Photos").iterdir()) if p.suffix.lower() == ".jpg")
    shutil.copy2(str(jpg), str(w.work / "Videos" / "photo.jpg"))
    r = run(env, w.work / "Videos" / "photo.jpg", "clip")
    case("a photo: stops (one photo for a single post is for later), nothing copied", r.returncode == 1 and "isn't a video I can use" in r.stdout and nothing(), r.stdout[-200:])
    (w.work / "Videos" / "empty.mov").write_bytes(b"")
    r = run(env, w.work / "Videos" / "empty.mov", "talking")
    case("an empty video file: stops, nothing made", r.returncode == 1 and "is empty" in r.stdout and nothing(), r.stdout[-200:])
    inside = pretend_video(w.content / A / "Footage", "from the shoot.mov")
    r = run(env, inside, "clip")
    case("a video already in one of their shoots: stops (it has a home), nothing copied", r.returncode == 1 and "already in your Assistant folder" in r.stdout and nothing(), r.stdout[-200:])
    inside.unlink()                                 # the test's own file, put there a moment ago
    (w.content / A / "Footage").rmdir()
    r = subprocess.run([sys.executable, str(SCRIPTS / "one_video.py"), "make", str(w.work / "Videos" / "Second.mp4"), "--as", "song"], env=env, capture_output=True, text=True)
    case("a kind that is not one of the two: refused by the command itself", r.returncode == 2 and nothing(), r.stderr[-200:])


def check_guards(w):
    """The guards that need the copy to go wrong: in this process, with the copy (or the drive's room) stood in for."""
    import one_video
    import posts
    import this_computer
    import arrange
    n0 = names(w)
    runs0 = len(log_of(w)["runs"])
    vid = pretend_video(w.work / "Videos", "Cut off.mov")

    # no room: nothing at all is written
    real_free = this_computer.free_bytes
    this_computer.free_bytes = lambda p: 500_000_000
    try:
        try:
            one_video.make(str(vid), "clip")
            said = ""
        except one_video.Trouble as t:
            said = str(t)
    finally:
        this_computer.free_bytes = real_free
    case("no room on the drive (the video and 1 GB to spare): stops before a byte, no folder, nothing in the log",
         "isn't room for this video" in said and names(w) == n0 and len(log_of(w)["runs"]) == runs0, said)

    # the copy fails part way: the log has the plan, no record makes it a post kit, the next run finishes it
    real_copy = posts.copy_checked

    seen = []

    def broken(src, dst, aside=None):
        seen.append(log_of(w))                      # the log as it is at the moment the first byte would be written
        raise OSError(28, "No space left on device")
    posts.copy_checked = broken
    try:
        try:
            one_video.make(str(vid), "clip")
            said = ""
        except one_video.Trouble as t:
            said = str(t)
    finally:
        posts.copy_checked = real_copy
    log = log_of(w)
    new = [n for n in names(w) if n not in n0]
    kit = w.content / new[0] if new else w.content / "none"
    case("the copy stopped part way: said in plain words, the video not moved", "stopped the copy part way" in said and vid.is_file(), said)
    case("... the log was written FIRST: before the first byte it already said what was to be copied where",
         len(seen) == 1 and len(seen[0]["runs"]) == runs0 + 1 and seen[0]["runs"][-1]["status"] == "copying"
         and seen[0]["runs"][-1]["copies"][0]["dst"] == "Cut off.mov" and seen[0]["runs"][-1]["copies"][0]["folder"] == "Footage", seen)
    case("... and afterwards it still says so, and that it is not done",
         len(log["runs"]) == runs0 + 1 and log["runs"][-1]["status"] == "copying" and log["runs"][-1]["copies"][0]["dst"] == "Cut off.mov"
         and not log["runs"][-1]["copies"][0].get("done"), log["runs"][-1:])
    case("... and the folder is no post kit yet (no record): no page opens it, no list has it",
         len(new) == 1 and not (kit / ".kit" / "kit.json").exists() and arrange.kit_by_name(kit.name) is None and one_video.singles() == SINGLES_BEFORE[0], new)
    got = one_video.make(str(vid), "clip")
    case("the same video picked again finishes it: the same folder, the video in and checked, the record written, one run in the log",
         got[0] == kit and sha(kit / "Footage" / "Cut off.mov") == sha(vid) and rec_of(kit).get("single") is True
         and len(log_of(w)["runs"]) == runs0 + 1 and log_of(w)["runs"][-1]["status"] == "done" and names(w) == sorted(n0 + new))

    # a copy that does not match its original is never left as the video
    vid2 = pretend_video(w.work / "Videos", "Bad copy.mov")
    posts.copy_checked = lambda src, dst, aside=None: None
    try:
        try:
            one_video.make(str(vid2), "talking")
            said = ""
        except one_video.Trouble as t:
            said = str(t)
    finally:
        posts.copy_checked = real_copy
    bad = [n for n in names(w) if n not in n0 + new]
    kitb = w.content / bad[0] if bad else w.content / "none"
    case("a copy that did not match: said so, nothing in the Talking folder, no record, the log says problems",
         "did not match your video" in said and len(bad) == 1 and not list((kitb / "Talking").iterdir()) and not (kitb / ".kit" / "kit.json").exists()
         and log_of(w)["runs"][-1]["status"] == "problems", (said, bad))

    # the real copy_checked is the backup's: a copy that reads back wrong is set aside, never left under the name
    vid3 = pretend_video(w.work / "Videos", "Reads back wrong.mov")
    real_into = posts.into_place

    def spoil(part, dst):
        ok = real_into(part, dst)
        with open(dst, "r+b") as f:                 # the test's own copy, spoiled the moment it is in place
            f.write(b"XXXX")
        return ok
    posts.into_place = spoil
    try:
        try:
            one_video.make(str(vid3), "clip")
            said = ""
        except one_video.Trouble as t:
            said = str(t)
    finally:
        posts.into_place = real_into
    spoiled = [n for n in names(w) if n not in n0 + new + bad]
    kits_ = w.content / spoiled[0] if spoiled else w.content / "none"
    left = sorted(p.name for p in (kits_ / "Footage").iterdir()) if (kits_ / "Footage").is_dir() else None
    case("a copy that reads back wrong (the read-back check): it is not left as the video, and no page opens the folder",
         "did not match your video" in said and left is not None and "Reads back wrong.mov" not in left and not (kits_ / ".kit" / "kit.json").exists(), (said, left))
    got = one_video.make(str(vid3), "clip")
    case("... picked again it comes in right", sha(got[0] / "Footage" / "Reads back wrong.mov") == sha(vid3) and got[0] == kits_)

    # the folder a video made before now holds a kit that is not a single post: nothing is written into it
    rec = rec_of(kit)
    kept = (kit / ".kit" / "kit.json").read_bytes()
    plain = dict(rec)
    plain.pop("single")
    (kit / ".kit" / "kit.json").write_text(json.dumps(plain), encoding="utf-8")
    t0 = tree(kit)
    try:
        one_video.make(str(vid), "talking")
        said = ""
    except one_video.Trouble as t:
        said = str(t)
    case("a folder whose record is not a single post's: nothing is copied into it and its record is left alone",
         "nothing was changed" in said and tree(kit) == t0 and not list((kit / "Talking").iterdir()), said)
    (kit / ".kit" / "kit.json").write_bytes(kept)

    # talking reels are on a PC too; a 32-bit one can't: said before anything is copied
    n1 = names(w)
    pc = w.work / "pretend-pc.json"
    why = {}
    for bits in (64, 32):
        pc.write_text(json.dumps({"windows": True, "bits": bits}), encoding="utf-8")
        os.environ["STUDIO_ADDONS_FOR_TESTS"] = str(pc)
        try:
            why[bits] = [one_video.refusal(w.assistant, w.work / "Videos" / "Second.mp4", k) for k in ("talking", "clip")]
        finally:
            os.environ.pop("STUDIO_ADDONS_FOR_TESTS")
    case("on a PC a talking video is taken like any other; on a 32-bit one it is refused in plain words before anything is copied, and a clip is not",
         why == {64: [None, None], 32: [this_computer.NO_TALKING_PC, None]} and names(w) == n1, why)

    # the job the page follows
    env = w.env
    vid4 = pretend_video(w.work / "Videos", "From the page.m4v")
    r = run(env, vid4, "clip", "--job")
    st = subprocess.run([sys.executable, str(SCRIPTS / "one_video.py"), "status"], env=env, capture_output=True, text=True, timeout=60).stdout
    try:
        shown = json.loads(st.strip().splitlines()[-1])
    except (ValueError, IndexError):
        shown = {}
    case("the page's job: done, the single post by its folder's name, which kind, the pages it lands on; never a path",
         r.returncode == 0 and shown.get("state") == "done" and "From the page" in shown.get("kit", "") and shown.get("as") == "clip"
         and shown.get("go", {}).get("clip", "").startswith("/reel.html?kit=") and no_path(w, st), st[-300:])
    r = run(env, w.work / "Videos" / "photo.jpg", "clip", "--job")
    st = subprocess.run([sys.executable, str(SCRIPTS / "one_video.py"), "status"], env=env, capture_output=True, text=True, timeout=60).stdout
    case("the page's job on a stop: stopped, with the plain words, never a path", r.returncode == 1 and '"state": "stopped"' in st and "isn't a video I can use" in st and no_path(w, st), st[-300:])


SINGLES_BEFORE = [None]


def check_not_a_shoot(w, kit):
    """A single post is not a shoot: where it shows and where it does not."""
    import one_video
    import posts
    import home_base
    import vault
    import wrapped
    import reel_page
    import arrange
    h = posts.home()
    plain = [k["folder"] for k in posts.kits(h)]
    asked = [k for k in posts.kits(h, single=True) if k.get("single")]
    case("no list of shoots has a single post (posts.kits), unless it is asked for by name; nor one whose making was cut off",
         kit.name not in plain and sorted(plain) == [A, B] and kit.name in [k["folder"] for k in asked]
         and any(n.startswith("Bad copy") for n in names(w)) and not any(k["folder"].startswith("Bad copy") for k in posts.kits(h, single=True)), plain)
    case("the post kits screen leaves it out", kit.name not in [k["folder"] for k in home_base.kits()], [k["folder"] for k in home_base.kits()])
    case("My vault leaves it out: a single post is never one of the vault's shoots", kit.name not in [m["folder"] for m in vault.members()]
         and sorted(m["folder"] for m in vault.members()) == [A, B], [m["folder"] for m in vault.members()])
    import design
    menu = [x["kit"] for x in design.shoots_for_page()]
    case("the designers' shoot menu leaves it out (no photos to lay out)", kit.name not in menu and sorted(menu) == [A, B], menu)
    got = one_video.singles()
    raw = json.dumps(got)
    case("the single posts list has it, newest first, with the page it goes back to, never a path",
         kit.name in [s["folder"] for s in got] and all(set(s) == {"folder", "name", "date", "as", "go"} for s in got) and no_path(w, raw), raw[:300])
    # the recap: a reel made in a single post counts as a reel made; the single post is never a shoot
    month = TODAY[:7]
    before = wrapped.data(month=month)
    v28.World.put(kit / ".kit" / "reel-page.json", {"v": 1, "made": [{"project": "My announcement reel", "when": v28.ts(TODAY + "T09:00:00")}]})
    after = wrapped.data(month=month)
    case("the recap counts a reel made in a single post", after["totals"]["reels"] == before["totals"]["reels"] + 1, (before["totals"]["reels"], after["totals"]["reels"]))
    case("... and never counts the single post as a shoot (not in its shoots, its shoot counts as they were)",
         kit.name not in [s["name"] for s in after["shoots"]] and after["totals"]["made_shoots"] == before["totals"]["made_shoots"]
         and after["totals"]["photo_shoots"] == before["totals"]["photo_shoots"] and after["totals"]["photos"] == before["totals"]["photos"],
         ([s["name"] for s in after["shoots"]], after["totals"]))
    (kit / ".kit" / "reel-page.json").rename(w.work / "put-away reel-page.json")       # the test's own record, put away
    # a link to a single post is never listed
    link = w.content / "A link to it"
    os.symlink(str(kit), str(link))
    case("a link to a single post is never listed", "A link to it" not in [s["folder"] for s in one_video.singles()])
    link.unlink()
    # the pages' own gate
    case("a single post's empty list counts as a list (its pages open with no photo)", reel_page.has_list(kit) and arrange.sheet_rows(kit) == [])
    plain_kit = w.work / "plain" / "Empty shoot"
    (plain_kit / ".kit").mkdir(parents=True)
    (plain_kit / ".kit" / "kit.json").write_text(json.dumps({"name": "Empty shoot"}), encoding="utf-8")
    (plain_kit / ".kit" / "sheet.json").write_text(json.dumps({"photos": []}), encoding="utf-8")
    case("an ordinary post kit with an empty list is still not ready", not reel_page.has_list(plain_kit))


def check_instructions():
    skill = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager"
    core = (skill / "SKILL.md").read_text(encoding="utf-8")
    photos_in = "\n".join((skill / "parts" / n).read_text(encoding="utf-8") for n in ("photos-in.md", "single-posts.md"))   # (Dec 3, round 2: single posts moved to single-posts.md)
    post_kit = (skill / "parts" / "single-posts.md").read_text(encoding="utf-8")   # (Dec 3: single posts have a part of their own)
    where = (skill / "parts" / "where-things-live.md").read_text(encoding="utf-8")
    row = next((ln for ln in core.splitlines() if ln.startswith("|") and "I just have one video" in ln), "")
    case("the core's table sends \"I just have one video\" and \"make a reel from this one video\" to the part that says how",
         "make a reel from this one video" in row and "parts/single-posts.md" in row and "one_video.py" in row, row[:200])
    case("photos-in.md says how: the command with --as talking or clip, ask only which kind, never a folder or a name of theirs, never a copy by hand",
         all(x in photos_in for x in ("Just one video", 'one_video.py make "<the video>" --as talking', "--as clip", "is it them talking to the camera, or a clip?",
                                      "never ask them to name anything", "never copy the video by hand", "Single posts", "one_video.py status", "one_video.py list")))
    # (Nicole's v35, Dec 1: Single posts replaces Just one video, and a single post can be photos too, so "one photo is
    # for later" is gone from the part; what is held here is what the part still says of the ones made before)
    case("... and that a single post is not a shoot, and that photos for one came with v35 (a PC takes a talking video too, since Dec 7)",
         all(x in photos_in for x in ("A single post is not a shoot", "not in My vault", "never as a shoot", "Photos for a single post")) and "On a PC a talking video is refused" not in photos_in)
    case("single-posts.md says what a single post is and what not to offer for one made before v35", "## A single post: one thing with no shoot" in post_kit and "don't offer a carousel, stories or a photo pick" in post_kit)
    case("where-things-live.md names its records", all(x in where for x in ("one-videos.json", "one-video-job.json", '"single": true', "single-post")))
    import home
    import one_video
    case("\"Just one video\" is one entry in the words list (hers), and every other line of it is among ours",
         home.WORDS.get("mk_one") == "Just one video" and all(k in home.OUR_WORDS for k in ("mk_one_small", "mk_one_ask", "mk_one_talk", "mk_one_clip", "mk_one_picking", "mk_singles")))
    said = " ".join(list(one_video.WORDS.values()) + [v for k, v in home.OUR_WORDS.items() if k.startswith("mk_one") or k.startswith("mk_single")])
    case("no line of it says Claude or \"your assistant\"", "Claude" not in said and "your assistant" not in said.lower().replace("your assistant folder", ""))


# ---------- the routes ----------

def check_routes(w, kit):
    code, d = w.get_json("/make-list")
    raw = json.dumps(d)
    case("/make-list carries the single posts beside the shoots, never among them, never a path",
         code == 200 and d["ok"] and kit.name in [s["folder"] for s in d.get("singles", [])] and kit.name not in [k["folder"] for k in d["kits"]]
         and no_path(w, raw), raw[:300])
    code, _ = w.get_json("/make-single-status", headers={"Sec-Fetch-Site": "cross-site"})
    case("/make-single-status: refused to another website", code == 403, code)
    code, _ = w.get_json("/make-single-status", host="evil.example")
    case("... and to any other Host", code == 403, code)
    n0 = names(w)
    code, raw = w.http("POST", "/make-single", raw=b'{"as":"clip"}', headers=dict(JSON, Origin="http://evil.example"))
    case("POST /make-single from another website: refused, no window, nothing made", code == 403 and names(w) == n0, code)
    for body in (b'{"as":"song"}', b'{}', b'{"as":"clip","file":"/etc/hosts"}', b'["clip"]', b'{"as":"clip","kit":"x"}'):
        code, raw = w.http("POST", "/make-single", raw=body, headers=JSON)
        case("POST /make-single with %s: refused (only which kind, never a file)" % body.decode(), code == 400 and names(w) == n0, (code, raw[:100]))
    code, raw = w.http("POST", "/make-single", raw=b'{"as":"clip"}', headers=JSON)
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        d = {}
    case("a closed file window: nothing changes", code == 200 and d.get("cancelled") is True and names(w) == n0, d)
    # its pages open with no photo
    q = quote(kit.name)
    code, raw = w.http("GET", "/reel.html?kit=%s&kind=broll" % q)
    page = raw.decode("utf-8", "replace")
    case("the reel page's B-roll opens for a single post with no photo", code == 200 and "isn't ready" not in page and "B-roll" in page and "<script" in page, page[:200])
    code, d = w.get_json("/reel-state?kit=" + q)
    case("... and its state is answered", code == 200 and d and d.get("ok") is not False, str(d)[:200])
    code, d = w.get_json("/reel-footage?kit=" + q)
    case("... its video is on the footage list (by name and key, never a path)", code == 200 and d and any("Cut off" in str(v.get("name")) for v in d.get("videos", []))
         and no_path(w, json.dumps(d)), str(d)[:300])
    code, raw = w.http("GET", "/talking.html?kit=" + q)
    page = raw.decode("utf-8", "replace")
    case("the talking page opens for a single post with no photo", code == 200 and "talkData" in page and "talking reel</title>" in page, page[:200])
    code, d = w.get_json("/talking-state?kit=" + q)
    case("... and its state is answered", code == 200 and d and d.get("ok") is True, str(d)[:200])
    code, raw = w.http("GET", "/talking.html?kit=" + quote(A))
    case("an ordinary shoot's talking page is as it was", code == 200 and "talkData" in raw.decode("utf-8", "replace"))
    code, raw = w.http("GET", "/content/%s/Post%%20kit.html" % q)
    case("the single post's own post kit page opens too", code == 200 and b"<html" in raw[:300].lower(), (code, raw[:120]))


def wait_job(w, want, secs=120):
    end = time.time() + secs
    d = {}
    while time.time() < end:
        _, d = w.get_json("/make-single-status")
        if d and d.get("state") in want:
            return d
        time.sleep(0.3)
    return d or {}


def check_route_makes(w, vid):
    n0 = names(w)
    before = tree(vid.parent)
    code, raw = w.http("POST", "/make-single", raw=b'{"as":"clip"}', headers=JSON)
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        d = {}
    case("POST /make-single with a video chosen in the window: the copy starts", code == 200 and d.get("state") == "working" and no_path(w, raw.decode("utf-8", "replace")), d)
    j = wait_job(w, ("done", "stopped"))
    new = [n for n in names(w) if n not in n0]
    case("... the job ends done with the single post and the page to land on; one single post, the video in and checked, the original untouched",
         j.get("state") == "done" and len(new) == 1 and j.get("kit") == new[0] and j.get("as") == "clip" and j["go"]["clip"] == "/reel.html?kit=%s&kind=broll" % quote(new[0])
         and sha(w.content / new[0] / "Footage" / vid.name) == sha(vid) and tree(vid.parent) == before, (j, new))
    (w.content / new[0]).rename(w.work / ("put-away " + new[0])) if new else None      # the test's own, so the browser makes it fresh


# ---------- in a hidden Chrome ----------

def ready(c):
    c.wait_for("!!document.getElementById('tiles') && !!document.getElementById('mk')", 20)


def open_box(c, make):
    c.click("#tiles .tl[data-make=%s]" % make)
    c.wait_for("!document.getElementById('mk').hidden", 15)
    time.sleep(0.6)


def one_state(c):
    return c.js("(() => { const o = document.getElementById('mkOne'), a = document.getElementById('mkOneAsk'), n = document.getElementById('mkNote'); return {"
                "one: !o.hidden && o.getBoundingClientRect().height > 0, oneText: o.innerText.replace(/\\s+/g, ' ').trim(), "
                "afterNew: o.previousElementSibling && o.previousElementSibling.id, ask: !a.hidden && a.getBoundingClientRect().height > 0, "
                "sub: document.getElementById('mkS').textContent, kinds: [...a.querySelectorAll('.mkr b')].map(b => b.textContent), "
                "list: document.getElementById('mkL').getBoundingClientRect().height > 0, top: document.getElementById('mkTop').getBoundingClientRect().height > 0, note: n.hidden ? '' : n.textContent, "
                "singlesLab: (document.getElementById('mkSingles') || {}).textContent || '', "
                "singles: [...document.querySelectorAll('#mkL a[data-single]')].map(r => ({b: r.querySelector('b').textContent, small: r.querySelector('small').textContent, href: r.getAttribute('href')})), "
                "path: location.pathname}; })()")


def check_browser(c, w, clip, names0):
    c.open(w.url("/home"))
    ready(c)
    tiles = c.js("[...document.querySelectorAll('#tiles .tl')].map(t => t.dataset.make)")
    for make in [m for m in tiles if m and m != "reel"]:
        open_box(c, make)
        s = one_state(c)
        case("Create a %s: no Just one video there" % make, not s["one"] and not s["ask"] and not s["singles"], s)
        c.click("#mkX")
    open_box(c, "reel")
    s = one_state(c)
    case("Create a reel: \"Just one video\" (her words) right under + A new shoot, with what it does said under it",
         s["one"] and s["oneText"].startswith("▶ Just one video") and "anywhere on your computer" in s["oneText"] and s["afterNew"] == "mkNew" and not s["ask"], s)
    c.click("#mkOne")
    c.wait_for("!document.getElementById('mkOneAsk').hidden", 10)
    s = one_state(c)
    case("a press asks what kind of video it is: Talking to camera, or a clip; the list of shoots steps aside",
         s["ask"] and s["sub"] == "What kind of video is it?" and s["kinds"] == ["Talking to camera", "A clip, no talking"] and not s["list"] and not s["top"] and s["path"] == "/home", s)
    c.click("#mkOB")
    s = one_state(c)
    case("Back to your shoots puts the list back, nothing made", not s["ask"] and s["list"] and s["top"] and names(w) == names0, s)
    before = tree(clip.parent)
    c.click("#mkOne")
    c.wait_for("!document.getElementById('mkOneAsk').hidden", 10)
    c.click("#mkOC")
    c.wait_for("location.pathname === '/reel.html'", 120)
    u = urlsplit(c.js("location.href"))
    made = [n for n in names(w) if n not in names0]
    case("A clip: the single post is made with no chat and no name asked, and the page lands on the reel page's B-roll for it",
         len(made) == 1 and parse_qs(u.query) == {"kit": [made[0]], "kind": ["broll"]}, (c.js("location.href"), made))
    case("... the video they picked is exactly as it was", tree(clip.parent) == before)
    kit = w.content / made[0] if made else w.content / "none"
    case("... its copy is in the single post's Footage folder, byte for byte", (kit / "Footage" / clip.name).is_file() and sha(kit / "Footage" / clip.name) == sha(clip))
    try:
        c.wait_for("document.body.innerText.includes('1 video added')", 60)
        shown = True
    except chrome_drive.Timeout:
        shown = False
    body = c.js("document.body.innerText")
    case("... the B-roll page really opens (not \"isn't ready\") and has the video to make clips from",
         shown and "isn't ready" not in body and "Quick clip B-roll" in body and "1 video added" in body, body[:300])
    return made[0] if made else None


def check_browser_talking(c, w, talk, names0, clip_kit):
    c.open(w.url("/home"))
    ready(c)
    open_box(c, "reel")
    s = one_state(c)
    case("back on home, Create a reel lists it under \"Single posts\", going straight back to its page",
         s["singlesLab"] == "Single posts" and [x["href"] for x in s["singles"]] == ["/reel.html?kit=%s&kind=broll" % quote(clip_kit or "")]
         and "A clip" in s["singles"][0]["small"], s)
    c.click("#mkOne")
    c.wait_for("!document.getElementById('mkOneAsk').hidden", 10)
    before = tree(talk.parent)
    c.click("#mkOT")
    c.wait_for("location.pathname === '/talking.html'", 120)
    u = urlsplit(c.js("location.href"))
    made = [n for n in names(w) if n not in names0 and n != clip_kit]
    case("Talking to camera: its own single post, and the page lands on the talking reel page for it",
         len(made) == 1 and parse_qs(u.query) == {"kit": [made[0]]}, (c.js("location.href"), made))
    kit = w.content / made[0] if made else w.content / "none"
    case("... the video is in its Talking folder, byte for byte, the original untouched",
         (kit / "Talking" / talk.name).is_file() and sha(kit / "Talking" / talk.name) == sha(talk) and tree(talk.parent) == before)
    try:
        c.wait_for("document.body.innerText.includes(%s)" % json.dumps(talk.name), 60)
        shown = True
    except chrome_drive.Timeout:
        shown = False
    body = c.js("document.body.innerText")
    case("... the talking page really opens with no photo in the single post, and offers the video", shown and "isn't ready" not in body, body[:300])
    c.open(w.url("/home"))
    ready(c)
    open_box(c, "reel")
    s = one_state(c)
    case("both single posts are under Single posts, the newest first, each named for its video",
         len(s["singles"]) == 2 and s["singles"][0]["href"] == "/talking.html?kit=" + quote(made[0] if made else "") and "Talking to camera" in s["singles"][0]["small"], s)
    rows = c.js("[...document.querySelectorAll('#mkL a.mkr:not([data-single])')].map(r => r.dataset.kit)")
    case("... and neither is among Your shoots", sorted(rows) == [A, B], rows)


def check_browser_cancel(c, w):
    n0 = names(w)
    c.open(w.url("/home"))
    ready(c)
    open_box(c, "reel")
    c.click("#mkOne")
    c.wait_for("!document.getElementById('mkOneAsk').hidden", 10)
    c.click("#mkOC")
    c.wait_for("!document.getElementById('mkOC').disabled", 20)
    s = one_state(c)
    case("a closed file window: the box stays as it was, no line of trouble, nothing made", s["ask"] and s["note"] == "" and s["path"] == "/home" and names(w) == n0, s)


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9940)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    if os.name == "nt" or not shutil.which("sips"):
        skip("the pretend kits are drawn with the Mac's own sips: nothing here runs on this computer")
        return 0
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="one-video-check-", dir="/private/tmp")).resolve()
    work = base / time.strftime("run-%H%M%S")
    w = v28.World(work, a.port)
    # Since Nicole's v35 the home page's "+ A new shoot" and "Just one video" open the one box that adds photos like
    # Lightroom (new_kit_box.py; tests/new_kit_box_check.py holds it). What this test holds is the folder window and
    # the one-video window they opened before, whose routes are still served and still the chat's: this switch (only
    # a test sets it) has the page server draw the Create box as version 11 did, so they keep their checks.
    w.env["STUDIO_HOME_BOX_FOR_TESTS"] = "v34"
    extra = dict(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none",
                 STUDIO_FOLDERS_FOR_TESTS=str(work / "folders"), STUDIO_TRASH_FOR_TESTS=str(work / "trash"))
    w.env.update(extra)
    w.env.pop("STUDIO_PICK_FILE_FOR_TESTS", None)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=TODAY, ASSISTANT_TEST_OPEN="front", FACES_PRETEND=str(w.pretend), **extra)
    os.environ.pop("STUDIO_PICK_FILE_FOR_TESTS", None)
    try:
        w.build()
        for k in (A, B):
            w.previews(k)
        sys.path.insert(0, str(SCRIPTS))
        import one_video
        case("the test's own scratch home, never the real one", Path(one_video.HOME) == w.home and ".studio" not in str(one_video.HOME))
        group("the same names as the pages", check_same_names)
        kit = group("one video, without the page", check_making, w)
        group("the stops, each with nothing made", check_stops, w)
        SINGLES_BEFORE[0] = one_video.singles()
        group("the guards", check_guards, w)
        cut = next((w.content / n for n in names(w) if n.startswith("Cut off")), kit)
        group("a single post is not a shoot", check_not_a_shoot, w, kit)
        group("the instructions and the words", check_instructions)
        w.start()
        group("the routes", check_routes, w, cut)
        w.stop()
        # the single posts made above are put away, so the browser starts from an Assistant with none
        for n in names(w):
            if n not in (A, B):
                (w.content / n).rename(w.work / ("put-away " + n))
        route_vid = pretend_video(w.work / "Videos 3", "Route clip.mov")
        w.start(STUDIO_PICK_FILE_FOR_TESTS=str(route_vid))
        group("the route makes one", check_route_makes, w, route_vid)
        w.stop()
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the box in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            # two real little videos, made with the Mac's own video tools (tests/reel_footage_check.py's)
            try:
                import reel_footage_check as rf
                clips = rf.make_clips(w.work / "Real videos" / "made")
                clip = clips["clip.mov"].rename(w.work / "Real videos" / "Quick clip.mov")
                (w.work / "Real videos 2").mkdir()
                talk = clips["sideways.mov"].rename(w.work / "Real videos 2" / "My talk.mov")
            except Exception as e:  # noqa: BLE001
                clip = talk = None
                skip("the box in a browser: the pretend videos couldn't be made on this Mac (%s)" % e.__class__.__name__)
            if clip:
                names0 = names(w)
                with chrome_drive.Chrome(work=str(work), size=(1440, 900)) as c:
                    w.start()
                    group("a closed file window, in the page", check_browser_cancel, c, w)
                    w.stop()
                    w.start(STUDIO_PICK_FILE_FOR_TESTS=str(clip))
                    clip_kit = group("Just one video in the page: a clip", check_browser, c, w, clip, names0)
                    w.stop()
                    w.start(STUDIO_PICK_FILE_FOR_TESTS=str(talk))
                    group("Just one video in the page: talking to camera", check_browser_talking, c, w, talk, names0, clip_kit)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
